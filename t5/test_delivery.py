"""Real PostgreSQL transactions and signed service calls. Disposable cluster only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from hashlib import sha256
from pathlib import Path
import os
from threading import Barrier
import time
from uuid import uuid4, UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
import psycopg
from psycopg import errors
from provision import provision

import delivery as api
from delivery import invoke

if __name__!="__main__":
    raise RuntimeError("Use the isolated delivery-check build target")

print("T5 migration round trip PASS")
api.ROOT=Path("/tmp")
admin=psycopg.connect(host="127.0.0.1",dbname="synthetic",user="postgres",
    password=Path("/run/secrets/pg_password").read_text(),autocommit=True)
provision(admin,api.ROOT)
provision(admin,api.ROOT)
keys={}
for service in ("worker","workflow","operator"):
    keys[service]=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    (api.ROOT/(service+".pub")).write_bytes(keys[service].public_key().public_bytes(
        serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
client=TestClient(api.app,base_url="https://delivery")
worker,dispatcher,workflow,operator=[uuid4() for _ in range(4)]
data=sha256(b"synthetic").digest()


def scalar(statement,*params):
    return admin.execute(statement,params).fetchone()[0]


@contextmanager
def denied(*classes):
    try:
        yield
    except classes:
        return
    raise AssertionError("unexpected grant")


def race(count,fn):
    barrier=Barrier(count)
    def run(i):
        barrier.wait(timeout=20)
        return fn(i)
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run,range(count)))


def http(t,service,sub,operation,path,body=None,status=200,key=None,**extra):
    now=int(time.time())
    claims=dict(iss="trustops-"+service,sub=str(sub),org=str(t),operation=operation,
                iat=now,exp=now+60,aud=api.AUDIENCE)
    claims.update(extra)
    signed=jwt.encode(claims,keys[service],algorithm="RS256")
    headers={"Authorization":"Bearer "+signed,"Idempotency-Key":str(key or uuid4())}
    r=client.request("GET" if body is None else "POST","/internal/v1/"+path,headers=headers,json=body)
    assert r.status_code in (status if isinstance(status,tuple) else (status,)),(path,status,r.status_code,r.text)
    assert r.headers["x-request-id"]
    if status==204:
        return
    return r.json()


def ctx(q,user,t=None):
    for field,value in dict(issuer="synthetic",subject=user,verified_email=user+"@example.com",display_name=user).items():
        q("select set_config(%s,%s,true)",("trust."+field,value))
    if t:
        q("select set_config('trust.org',%s,true)",(str(t),))


owners={}
for label in ("a","b"):
    with admin.transaction():
        ctx(admin.execute,label)
        admin.execute("select trust.identify()")
        t,mid,_=admin.execute("""select * from trust.mutate('create',gen_random_uuid(),gen_random_uuid(),
           org_name=>%s,org_slug=>%s,zone=>'UTC')""",(label,label)).fetchone()
        owners[t]=(label,mid)
A,B=owners


def reserve(t,prior=None):
    label,mid=owners[t]
    sid=uuid4()
    with admin.transaction():
        ctx(admin.execute,label,t)
        doc,v,_=admin.execute("""select * from evidence.reserve(%s,%s,gen_random_uuid(),%s,%s,%s,
         'Evidence','Policy','confidential','lab','private.pdf','application/pdf',9,%s,%s)""",
         (t,sid,prior[1] if prior else None,prior[3] if prior else None,mid,data,date.today())).fetchone()
    return t,doc,sid,v,prior[3] if prior else None


def confirm(row,abort=False):
    with psycopg.connect(admin.info.dsn,password=Path("/run/secrets/pg_password").read_text()) as c:
        ctx(c.execute,owners[row[0]][0],row[0])
        assert c.execute("""select evidence.confirm(%s,%s,%s,%s,%s,%s,'generation-1',9,%s,gen_random_uuid())""",
                         (*row,row[-1] is not None,data)).fetchone()[0]=="confirmed"
        if abort:
            raise RuntimeError
    return row


def dispatch(t):
    return invoke("dispatch",t,"dispatch",dispatcher,workflow)


def accept(t,d,status=(200,201),**overrides):
    e=d["envelope"]
    binding=dict(claim=d["claim"],version_id=e["resource_id"],document_id=e["document_id"],event_id=e["event_id"])
    binding.update(overrides)
    return http(t,"workflow",workflow,"accept","jobs/document-processing",
        dict(event_id=e["event_id"],workflow="WF-01",workflow_version="1",execution_id=str(uuid4())),
        status,api.acceptance_key(UUID(e["event_id"])),**binding)


def claim(t,key=None,status=200):
    return http(t,"worker",worker,"claim","jobs/claim",dict(job_type="document-processing"),status,key)


def report(t,lease,payload,key=None,status=200,who=worker,job=None):
    binding={k:lease[k] for k in api.Binding.model_fields}
    scope={k:str(lease[k]) for k in ("lease_id","version_id","attempt","fence")}
    op="fail" if "code" in payload else "complete"
    jid=job or lease["job_id"]
    return http(t,"worker",who,op,"jobs/"+jid+"/"+op,binding|payload,status,key,job_id=jid,**scope)


def dispatch_error(t,d,fault="NETWORK",wait=None):
    return invoke("dispatch",t,"dispatch_error",UUID(d["envelope"]["event_id"]),UUID(d["claim"]),
                  dispatcher,fault,wait)


def ready(table,target):
    admin.execute(f"update delivery.{table} set available_at=clock_timestamp() where id=%s",(target,))


def retry(t,kind,target,revision,status=202,key=None):
    reason="dependency_restored"
    return http(t,"operator",operator,"retry."+kind,kind+"/"+target+"/retry",
        dict(reason=reason,expected_revision=revision),status,key,amr=["mfa"],
        target=target,revision=str(revision),remediation=reason)


def view(t,kind):
    return http(t,"operator",operator,"view."+kind,kind,amr=["mfa"])["items"]


r=reserve(A)
with denied(RuntimeError):
    confirm(r,True)
assert scalar("select count(*) from delivery.outbox")==0
race(20,lambda _:confirm(r))
assert scalar("select count(*) from delivery.outbox")==1
d=dispatch(A)
assert d and dispatch(A) is None
assert "generation" not in str(d) and "private.pdf" not in str(d)
accept(B,d,404)
accept(A,d,404,version_id=str(uuid4()))
accept(A,d,404,claim=str(uuid4()))
with admin.transaction(force_rollback=True):
    # Simulate a ledger-suppressed object before a delayed callback arrives.
    admin.execute("alter table evidence.version_state disable trigger valid_transition")
    admin.execute("update evidence.version_state set retention='deleted' where id=%s",(r[3],))
    admin.execute("alter table evidence.version_state enable trigger valid_transition")
    with denied(errors.InsufficientPrivilege),admin.transaction():
        admin.execute("select set_config('trust.org',%s,true)",(str(A),))
        admin.execute("select delivery.accept(%s,%s,%s,%s,%s,%s,gen_random_uuid(),gen_random_uuid())",
                      (A,workflow,d["envelope"]["event_id"],d["claim"],r[3],r[1]))
print("R5 wrong tenant, unknown version, wrong claim and deleted binding denied PASS")
assert scalar("select count(*) from delivery.jobs")==0
jobs=race(20,lambda _:accept(A,d)["job_id"])
assert len(set(jobs))==1
jid=jobs[0]
assert scalar("select count(*) from delivery.workflow_runs")==1
assert dispatch_error(A,d)=="accepted"
http(A,"workflow",workflow,"status","jobs/"+jid,event_id=d["envelope"]["event_id"],job_id=jid)
http(A,"workflow",workflow,"status","jobs/"+jid,status=404,event_id=str(uuid4()),job_id=jid)
print("Confirmation rollback, 20 parallel confirmations and deliveries, binding and lost response PASS")

claim(A,status=503)
assert scalar("select count(*) from delivery.attempts")==0
api.app.state.grant=lambda who,row: "synthetic-grant"
api.app.state.approved_tools=("scan","1","parse","1")
key=uuid4()
first=claim(A,key)
assert claim(A,key)==first and first["attempt"]==1 and first["fence"]==1
claim(A,status=204)
fail=dict(stage="scan",code="SCANNER_UNAVAILABLE")
report(A,first,fail,who=uuid4(),status=404)
report(B,first,fail,status=403)
report(B,first|{'organization_id':str(B)},fail,status=404)
report(A,first,fail,job=str(uuid4()),status=404)
report(A,first|{"fence":2},fail,status=404)
report(A,first|{"generation":"bad"},fail,status=404)
admin.execute("update delivery.jobs set deadline=clock_timestamp()-interval '1 second' where id=%s",(jid,))
report(A,first,fail,status=409)
assert invoke("reaper",A,"sweep")==1
assert invoke("reaper",A,"sweep")==0
claim(A,key,409)
ready("jobs",jid)
second=claim(A)
assert second["attempt"]==2 and second["fence"]==2
report(A,first,fail,status=409)
measurement=dict(sha256=data.hex(),size_bytes=9)
good=dict(scan=dict(**measurement,engine="scan",engine_version="1",signature_version="1",verdict="clean"),
          extraction=dict(**measurement,parser="parse",parser_version="1",page_count=1),
          pages=[dict(page_number=1,text="synthetic page")])
ck=uuid4()
result=report(A,second,good,ck)
saved=result
assert result["status"]=="succeeded" and result==report(A,second,good,ck)
report(A,second,good|{"pages":[dict(page_number=1,text="changed")]},ck,409)
report(A,second,fail,status=409)
assert scalar("select count(*) from evidence.chunks")==1
assert scalar("select count(*) from delivery.journal where action='succeeded'")==1
print("Lease binding, expiry, reclaim, monotonic fence and exactly-once publication PASS")
# Four attempts per independent budget. Move due dates only in isolated fixtures.
r2=confirm(reserve(A))
for i,delay in enumerate([5,15,45,0],1):
    d=dispatch(A)
    eid=d["envelope"]["event_id"]
    if i==1:
        assert scalar("select deadline-clock_timestamp() between interval '25 seconds' and interval '30 seconds' from delivery.outbox where id=%s",eid)
        admin.execute("update delivery.outbox set deadline=clock_timestamp()-interval '1 second' where id=%s",(eid,))
        accept(A,d,404)
        assert invoke("reaper",A,"sweep")==1
    else:
        assert dispatch_error(A,d,"RATE_LIMIT",20 if i==2 else None)==("dead_letter" if i==4 else "retry_wait")
    if delay:
        left=scalar("select extract(epoch from available_at-clock_timestamp()) from delivery.outbox where id=%s",eid)
        assert (20 if i==2 else delay)-2 < left <= (20 if i==2 else delay+3)
        assert dispatch(A) is None
        ready("outbox",eid)
assert dispatch(A) is None
row=next(x for x in view(A,"outbox") if x["id"]==eid)
assert row["replayable"] and row["cycle_used"]==4
retry(A,"outbox",eid,row["revision"])
d=dispatch(A)
job=accept(A,d)["job_id"]
for i,delay in enumerate([5,15,45,0],1):
    lease=claim(A)
    assert lease["attempt"]==i
    result=report(A,lease,fail)
    assert result["status"]==("failed" if i==4 else "retry_wait")
    if delay:
        assert delay-2<scalar("select extract(epoch from available_at-clock_timestamp()) from delivery.jobs where id=%s",job)<=delay+3
        claim(A,status=204)
        ready("jobs",job)
row=next(x for x in view(A,"jobs") if x["id"]==job)
assert row["replayable"] and row["cycle_used"]==4
assert view(B,"jobs")==[]
assert all(word not in str(row) for word in ("grant","filename","digest","generation","lease","synthetic page"))
http(A,"operator",operator,"view.jobs","jobs",status=403)
http(A,"operator",operator,"view.jobs","jobs",status=401,amr=["mfa"],exp=int(time.time())-1)
http(A,"operator",operator,"view.jobs","jobs",status=401,amr=["mfa"],aud="wrong")
http(A,"operator",operator,"view.outbox","jobs",status=403,amr=["mfa"])
retry(B,"jobs",job,row["revision"],404)
retry(A,"jobs",job,row["revision"]-1,409)
res=race(2,lambda _:retry(A,"jobs",job,row["revision"],(202,409)))
assert len([x for x in res if "id" in x])==1
fifth=claim(A)
assert fifth["attempt"]==5 and fifth["fence"]==5
assert report(A,fifth,good)["status"]=="succeeded"
assert scalar("select count(*) from delivery.attempts where job_id=%s",job)==5
print("WF-16 separate budgets, jitter, Retry-After, signed operator scope and replay race PASS")

confirm(reserve(B))
bad=dispatch(B)
assert dispatch_error(B,bad,"PERMISSION")=="dead_letter"
entry=view(B,"outbox")[0]
assert not entry["replayable"]
retry(B,"outbox",entry["id"],entry["revision"],409)
confirm(reserve(B))
delayed=dispatch(B)
assert dispatch_error(B,delayed,"RATE_LIMIT",121)=="dead_letter"
assert dispatch(B) is None
paused=next(x for x in view(B,"outbox") if x["paused"])
retry(B,"outbox",paused["id"],paused["revision"])
resumed=dispatch(B)
assert resumed["envelope"]["event_id"]==paused["id"]
assert scalar("select used from delivery.outbox where id=%s",paused["id"])==2
dispatch_error(B,resumed,"PERMISSION")
confirm(reserve(B))
danger=accept(B,dispatch(B))["job_id"]
assert report(B,claim(B),dict(stage="scan",code="MALWARE"))["status"]=="quarantined"
retry(B,"jobs",danger,view(B,"jobs")[0]["revision"],409)
claim(B,status=204)
print("Permission denial, operator pause and terminal malware quarantine PASS")

old=confirm(reserve(A))
old_dispatch=dispatch(A)
new=confirm(reserve(A,old))
accept(A,old_dispatch,404)
job=accept(A,dispatch(A))["job_id"]
stale=claim(A)
newer=confirm(reserve(A,new))
assert scalar("select state from delivery.jobs where id=%s",job)=="cancelled"
report(A,stale,good,status=404)
assert not scalar("select count(*) from evidence.chunks where version_id=%s",new[3])
for _ in range(2):
    confirm(reserve(A))
for _ in range(3):
    accept(A,dispatch(A))
claimed=race(3,lambda _:invoke("worker",A,"claim",worker,uuid4()))
assert len([x for x in claimed if x])==2
assert scalar("select count(*) from delivery.jobs where state='running' and org=%s",A)==2
print("Supersession before and after acceptance, stale result and two-slot concurrency PASS")

with denied(errors.ForeignKeyViolation):
    admin.execute("update delivery.jobs set version_id=%s where id=%s",(r[3],danger))
for role in api.ROLES:
    for table in ("outbox","jobs","attempts","workflow_runs","journal"):
        with denied(errors.InsufficientPrivilege),api.connect(role) as db:
            db.execute(f"select * from delivery.{table}")
assert scalar("""select count(*) from pg_class where relnamespace='delivery'::regnamespace
 and relkind='r' and relrowsecurity and relforcerowsecurity""")==5
assert scalar("""select count(*) from pg_proc where pronamespace='delivery'::regnamespace and prosecdef
 and (pg_get_userbyid(proowner)<>'trust_delivery' or proconfig<>array['search_path=pg_catalog, pg_temp']
 or exists(select from aclexplode(proacl) where grantee=0))""")==0
print("Tenant-aware foreign keys, forced RLS, no raw runtime reads and definer checks PASS")

# Exercise the bounded dispatcher transport without contacting a workflow host.
import asyncio
import httpx
import wf16
import ops


async def transport():
    received=[]
    def receiver(req):
        assert req.url.scheme=="https"
        decoded=jwt.decode(req.headers["authorization"][7:],keys["workflow"].public_key(),
                           algorithms=["RS256"],audience=str(workflow),issuer="trustops-dispatcher")
        assert decoded["operation"]=="deliver.WF-01"
        import json
        message=json.loads(req.content)
        assert set(message)=={"event_id","event_type","occurred_at","organization_id","resource_type",
                              "resource_id","document_id","correlation_id","workflow","workflow_version"}
        assert message["event_id"]==decoded["event_id"]
        assert scalar("select state from delivery.outbox where id=%s",message["event_id"])=="dispatching"
        received.append(message)
        return httpx.Response(403)
    async with httpx.AsyncClient(transport=httpx.MockTransport(receiver)) as client:
        assert await wf16.dispatch_once(client,"https://workflow.invalid/dispatch",A,dispatcher,workflow,keys["workflow"])
    assert scalar("select code from delivery.outbox where id=%s",received[0]["event_id"])=="PERMISSION"
    for status,body,expected in [(200,b"",None),(200,b"x"*4097,"BAD_ENVELOPE"),
                                 (429,b"","RATE_LIMIT"),(503,b"","UPSTREAM_5XX")]:
        def handler(_):
            return httpx.Response(status,content=body,headers={"retry-after":"32"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            code,delay=await wf16.send(client,"https://workflow.invalid/dispatch",{},received[0])
            assert code==expected
            if status!=200:
                assert delay==32


confirm(reserve(A))
asyncio.run(transport())
alerts=view(A,"alerts")
assert any(r["code"]=="PERMISSION" for r in alerts)
assert all("generation" not in str(r) and "lease_id" not in str(r) and "private.pdf" not in str(r) for r in alerts)
ops.display(alerts)
assert client.post("/internal/v1/jobs/claim",content=b"x"*2049).status_code==413
assert client.post("/internal/v1/jobs/claim",content=b'{"a":1,"a":2}',headers={"content-type":"application/json"}).status_code==400
assert client.post("/internal/v1/jobs/claim",json={},headers={"content-encoding":"gzip"}).status_code==415
print("Dispatcher commit boundary, signed envelope, response cap, WF-16 alert view and request limits PASS")
confirm(reserve(A,r))
assert report(A,second,good,ck)==saved
assert scalar("select count(*) from delivery.journal where job_id=%s and action='succeeded'",jobs[0])==1
print("Paused cycle preserves budget and superseded completion replays receipt only PASS")

if os.getenv("T5_REALTIME")=="1":
    # Leave a dispatcher and a worker silent. Measure with a monotonic clock
    # without adjusting either deadline or using a fixture time source.
    confirm(reserve(B))
    accept(B,dispatch(B))
    real=claim(B)
    started=time.monotonic()
    confirm(reserve(B))
    abandoned=dispatch(B)["envelope"]["event_id"]
    dispatch_start=time.monotonic()
    first_seen=None
    while time.monotonic()-started<125:
        invoke("reaper",B,"sweep")
        if first_seen is None and scalar("select state from delivery.outbox where id=%s",abandoned)=="retry_wait":
            first_seen=time.monotonic()-dispatch_start
        if scalar("select state from delivery.jobs where id=%s",real["job_id"])=="retry_wait":
            break
        time.sleep(2)
    elapsed=time.monotonic()-started
    assert first_seen and 29<=first_seen<=35 and 119<=elapsed<=125
    assert scalar("select code from delivery.jobs where id=%s",real["job_id"])=="LEASE_EXPIRED"
    print(f"Wall-clock dispatch recovery {first_seen:.2f}s and lease recovery {elapsed:.2f}s PASS")
