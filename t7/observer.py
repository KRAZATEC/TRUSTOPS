"""Optional WF-02 status projection. Never owns the retry schedule."""
import os
from pathlib import Path
import time
from uuid import UUID
import httpx
import jwt
from runner import decode,encode

def observe(client,delivery,webhook,identity,tenant,event,job,key,secret):
    if not delivery.startswith("https://") or not webhook.startswith("https://") or len(secret)<32:
        raise ValueError
    now=int(time.time())
    token=jwt.encode(dict(sub=str(identity),org=str(tenant),iss="trustops-workflow",aud="trustops-delivery",
        operation="status",event_id=str(event),job_id=str(job),iat=now,exp=now+30),key,algorithm="RS256")
    with client.stream("GET",delivery+"/internal/v1/jobs/"+str(UUID(str(job))),
            headers={"Authorization":"Bearer "+token,"Accept-Encoding":"identity"},follow_redirects=False,timeout=5) as r:
        r.raise_for_status()
        if r.headers.get("content-encoding","identity")!="identity":
            raise ValueError
        raw=bytearray()
        for block in r.iter_bytes():
            if len(raw)+len(block)>4096:
                raise ValueError
            raw.extend(block)
    row=decode(raw)
    if set(row)!={"job_id","status","attempt","code","correlation_id"} or row["job_id"]!=str(job):
        raise ValueError
    with client.stream("POST",webhook,content=encode(row),timeout=5,follow_redirects=False,
            headers={"X-WF02-Key":secret,"Content-Type":"application/json"}) as r:
        r.raise_for_status()

if __name__=="__main__":
    root=Path("/run/workflow")
    with httpx.Client(verify=os.getenv("WF02_CA") or True,trust_env=False) as client:
        observe(client,os.environ["DELIVERY_URL"],os.environ["WF02_WEBHOOK"],UUID(os.environ["WORKFLOW_ID"]),
            UUID(os.environ["WORKFLOW_ORG"]),UUID(os.environ["EVENT_ID"]),UUID(os.environ["JOB_ID"]),
            (root/"workflow.pem").read_bytes(),(root/"status_key").read_text().strip())
