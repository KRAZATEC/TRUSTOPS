"""One tenant per supervisor instance. Worker has no database or S3 credentials."""
from datetime import datetime,timezone
import os
from pathlib import Path
import time
from urllib.parse import urlsplit,parse_qs
from uuid import UUID,uuid4

import httpx
import jwt

from runner import encode,decode
from scanner import scan
from supervisor import process

BINDING=("lease_id","organization_id","version_id","attempt","fence","generation")
VERSION="7.4.2"


class Worker:
    def __init__(self,identity,tenant,key,endpoint,storage,api,reader):
        self.identity=str(UUID(str(identity)))
        self.tenant=str(UUID(str(tenant)))
        self.key=key
        self.endpoint=endpoint.rstrip("/")
        self.storage=storage.rstrip("/")
        if not all(x.startswith("https://") and urlsplit(x).hostname for x in (self.endpoint,self.storage)):
            raise ValueError
        self.api=api
        self.reader=reader

    def post(self,operation,body,lease=None):
        now=int(time.time())
        claims=dict(iss="trustops-worker",aud="trustops-delivery",org=self.tenant,sub=self.identity,
                    operation=operation,iat=now,exp=now+60)
        path="claim"
        if lease:
            claims.update({k:str(lease[k]) for k in ("job_id","lease_id","version_id","attempt","fence")})
            path=str(UUID(lease["job_id"]))+"/"+operation
        headers={"Authorization":"Bearer "+jwt.encode(claims,self.key,algorithm="RS256"),
                 "Content-Type":"application/json","Accept-Encoding":"identity","Idempotency-Key":str(uuid4())}
        data=encode(body)
        if len(data)>{"claim":2048,"complete":16<<20,"fail":8192}[operation]:
            return 413,None
        # Only retry ambiguous transport loss, preserving the same command and key.
        for attempt in range(2):
            try:
                with self.api.stream("POST",self.endpoint+"/internal/v1/jobs/"+path,headers=headers,content=data,
                                     timeout=20 if operation=="complete" else 5,follow_redirects=False) as r:
                    if r.status_code==204 or r.status_code>=400:
                        return r.status_code,None
                    if r.status_code!=200 or r.headers.get("content-encoding","identity")!="identity":
                        raise ValueError
                    buf=bytearray()
                    for block in r.iter_bytes():
                        if len(buf)+len(block)>(8192 if operation=="claim" else 4096):
                            raise ValueError
                        buf.extend(block)
                    return 200,decode(buf)
            except httpx.TransportError:
                if attempt:
                    raise

    def read(self,lease):
        grant=lease["read_grant"]
        parsed=urlsplit(grant)
        if (parsed.scheme!="https" or "https://"+parsed.netloc!=self.storage or
                parse_qs(parsed.query).get("versionId")!=[lease["generation"]]):
            raise ValueError
        with self.reader.stream("GET",grant,headers={"Accept-Encoding":"identity"},
                                follow_redirects=False,timeout=10) as r:
            if r.status_code!=200:
                raise OSError
            if (r.headers.get("x-amz-version-id")!=lease["generation"] or
                    r.headers.get("content-length")!=str(lease["size_bytes"]) or
                    r.headers.get("content-encoding","identity")!="identity"):
                raise ValueError
            data=bytearray()
            for block in r.iter_bytes(chunk_size=65536):
                if len(data)+len(block)>min(10<<20,lease["size_bytes"]):
                    raise ValueError
                data.extend(block)
            return data,r.headers["x-amz-version-id"]

    def once(self,scanner=scan):
        code,lease=self.post("claim",{"job_type":"document-processing"})
        if code==204:
            return None
        if code!=200 or lease["organization_id"]!=self.tenant:
            raise ValueError
        if datetime.fromisoformat(lease["deadline"])<=datetime.now(timezone.utc):
            raise ValueError
        binding={k:lease[k] for k in BINDING}
        try:
            data,generation=self.read(lease)
        except (httpx.HTTPError,OSError):
            result=dict(stage="read",code="STORAGE_UNAVAILABLE")
        except ValueError:
            result=dict(stage="read",code="DIGEST_MISMATCH")
        else:
            result=process(lease,data,generation,scanner,VERSION)
        op="fail" if "code" in result else "complete"
        status,receipt=self.post(op,binding|result,lease)
        if op=="complete" and status in (413,422):
            result.pop("pages")
            result.update(stage="publish",code="RESULT_LIMIT" if status==413 else "INVALID_RESULT")
            status,receipt=self.post("fail",binding|result,lease)
        if status!=200 or receipt["job_id"]!=lease["job_id"]:
            raise ValueError
        return receipt


if __name__=="__main__":
    import ssl
    context=ssl.create_default_context(cafile=os.getenv("WORKER_CA"))
    with httpx.Client(verify=context,trust_env=False) as api,httpx.Client(verify=context,trust_env=False) as reader:
        worker=Worker(os.environ["WORKER_ID"],os.environ["WORKER_ORG"],
            Path("/run/worker/worker.pem").read_bytes(),os.environ["DELIVERY_URL"],
            os.environ["READ_ORIGIN"],api,reader)
        while True:
            try:
                if worker.once():
                    continue
            except (OSError,httpx.HTTPError,ValueError,KeyError,TypeError):
                print("Worker unavailable or result declined",flush=True)
            time.sleep(4)
