"""Run after T6 creates the accepted replacement, in its disposable cluster only."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from unittest.mock import patch
from uuid import uuid4
from urllib.parse import urlsplit,parse_qs
import httpx
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
import extraction_api
from fixtures import pdf
from observer import observe
from scanner import scan
from worker import Worker

def exercise(ctx):
    db,backend,org=ctx["db"],ctx["backend"],ctx["A"]
    identity=uuid4()
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    Path("/tmp/worker.pub").write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    extraction_api.configure(ctx["provider"],ctx["store"].bucket,identity,org)
    reader=httpx.Client(verify="/run/secrets/cert",trust_env=False)
    def make(who=identity,t=org):
        return Worker(who,t,key,"https://backend.invalid","https://localhost:9000",backend,reader)
    worker=make()
    for other in (make(uuid4()),make(t=ctx["B"])):
        assert other.post("claim",{"job_type":"document-processing"})[0]==403
    assert db("select count(*) from delivery.attempts")==0
    def check(source):
        return scan(source,"/tmp/clamd.sock")
    def read(lease):
        url=lease["read_grant"]
        assert not {"bucket","object_key"}&set(lease)
        query=parse_qs(urlsplit(url).query)
        assert query["versionId"]==[lease["generation"]] and int(query["X-Amz-Expires"][0])<=60
        assert reader.get(url.replace(lease["generation"],str(uuid4()))).status_code in (400,403,404)
        assert reader.get(url.replace(urlsplit(url).path.split("/")[-1],str(uuid4()))).status_code in (400,403,404)
        return Worker.read(worker,lease)
    def status(receipt):
        job=receipt["job_id"]
        event=db("select event_id from delivery.jobs where id=%s",job)
        def handle(req):
            if req.url.host=="backend.invalid":
                response=backend.get(req.url.path,headers=dict(req.headers))
                return httpx.Response(response.status_code,content=response.content)
            assert "authorization" not in req.headers and req.headers["x-wf02-key"]=="x"*32
            result=json.loads(subprocess.check_output(["node","observe.cjs"],input=req.content))
            assert result["status"]==receipt["status"]
            assert (result["route"]=="WF-16")==(receipt["status"] in ("failed","quarantined"))
            return httpx.Response(200)
        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            observe(client,"https://backend.invalid","https://status.invalid",ctx["workflow"],
                org,event,job,Path("/tmp/workflow.pem").read_bytes(),"x"*32)
    with patch.object(worker,"read",read):
        receipt=worker.once(check)
    assert receipt["status"]=="succeeded",receipt
    status(receipt)
    assert db("select count(*) from evidence.chunks")==2
    assert db("select count(*) from evidence.observations where stage in ('scan','parse')")==2
    assert db("select tool_version from evidence.observations where stage='parse'")=="7.4.2"
    print("T7 signed lease, private GET, ClamAV, isolated parser, atomic publication, WF-02 PASS")
    def upload(raw):
        ticket=ctx["reserve"](size_bytes=len(raw),sha256=sha256(raw).hexdigest())
        assert reader.put(ticket["put_url"],headers=ticket["required_headers"],content=raw).status_code==200
        ctx["confirm"](ticket)
        with patch.object(ctx["wf01"].httpx,"AsyncClient",ctx["wf_client"]):
            assert asyncio.run(ctx["dispatch"]())
        return ticket["version_id"]
    for raw,outcome,code in [(pdf([None]),"succeeded","NO_TEXT"),
                              (pdf(extra="/OpenAction []"),"quarantined","ACTIVE_CONTENT"),
                              (pdf()[:-32],"failed","INVALID_PDF")]:
        v=upload(raw)
        receipt=worker.once(check)
        assert receipt["status"]==outcome,(code,receipt)
        status(receipt)
        assert db("select code from evidence.version_state where id=%s",v)==code
        assert db("select scan from evidence.version_state where id=%s",v)=="clean"
        assert db("select count(*) from evidence.observations where stage='scan' and version_id=%s",v)==1
        for table in ("pages","chunks"):
            assert not db("select count(*) from evidence."+table+" where version_id=%s",v)
    assert worker.once(check) is None
    print("T7 NO_TEXT, active-content quarantine, failed observations and zero partial publication PASS")
    reader.close()
