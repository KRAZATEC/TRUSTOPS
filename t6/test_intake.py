"""T6 synthetic end-to-end checks. Only run on an empty disposable cluster."""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import subprocess
from threading import Barrier, Lock, Thread
import time
from urllib.parse import urlsplit,parse_qs
from uuid import uuid4,UUID

from botocore.response import StreamingBody
from botocore.exceptions import FlexibleChecksumError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import httpx
import jwt
import psycopg
import uvicorn

import api
import auth
import delivery
import provision
import storage
import wf01
import wf16

print("T6 migration round trip PASS")
root=Path("/run/secrets")
admin=psycopg.connect(host="127.0.0.1",dbname="synthetic",user="postgres",
                     password=(root/"pg_password").read_text(),autocommit=True)
delivery.ROOT=wf01.ROOT=Path("/tmp")
provision.provision(admin,delivery.ROOT)
dispatcher,workflow=uuid4(),uuid4()
os.environ.update(DISPATCHER_ID=str(dispatcher),WORKFLOW_ID=str(workflow),
    WF01_WEBHOOK="https://workflow.invalid/incoming",DELIVERY_URL="https://backend.invalid",
    INTAKE_ENDPOINT="https://localhost:9000",INTAKE_QUALIFIED="yes",INTAKE_BUCKET="synthetic-intake",
    INTAKE_CA=str(root/"cert"),INTAKE_PROFILE="synthetic")
for name in ("workflow","dispatcher"):
    private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    (wf01.ROOT/(name+".pub")).write_bytes(private.public_key().public_bytes(
        serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    (wf01.ROOT/(name+".pem")).write_bytes(private.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
(wf01.ROOT/"webhook_key").write_text(secrets.token_hex(32))
(root/"intake_access").write_text("synthetic-test")
(root/"intake_secret").write_text(secrets.token_hex(32))
store=storage.Store.configured()
provider=store.client
live=os.getenv("MINIO_LIVE")=="1"
objects={}
if live:
    env=os.environ|{"MINIO_ROOT_USER":(root/"intake_access").read_text(),
       "MINIO_ROOT_PASSWORD":(root/"intake_secret").read_text(),"MINIO_BROWSER":"off",
       "MINIO_API_CORS_ALLOW_ORIGIN":auth.ORIGIN,"MINIO_UPDATE":"off"}
    certs=Path("/tmp/tls")
    certs.mkdir()
    (certs/"public.crt").write_bytes((root/"cert").read_bytes())
    (certs/"private.key").write_bytes((root/"key").read_bytes())
    data_dir="/scratch/storage" if os.getenv("T9_STORAGE")=="1" or os.getenv("T9_CAPACITY")=="1" else "/tmp/storage"
    process=subprocess.Popen(["/minio","server",data_dir,"--certs-dir",str(certs)],
        env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(60):
        if process.poll() is not None:
            raise RuntimeError("MinIO exited during startup, status "+str(process.returncode))
        try:
            provider.list_buckets()
            break
        except Exception:
            time.sleep(.5)
    provider.create_bucket(Bucket=store.bucket)
    provider.put_bucket_versioning(Bucket=store.bucket,VersioningConfiguration={"Status":"Enabled"})
else:
    class Memory:
        generate_presigned_url=provider.generate_presigned_url

        def get_bucket_versioning(self,**kw):
            return {"Status":"Enabled"}

        def list_object_versions(self,**kw):
            key=kw["Prefix"]
            return {"Versions":[dict(Key=key,IsLatest=True,VersionId="g1")]} if key in objects else {}

        def head_object(self,**kw):
            data=objects[kw["Key"]]
            return dict(VersionId=kw["VersionId"],ContentLength=len(data),
                        ChecksumSHA256=base64.b64encode(sha256(data).digest()).decode())

        def get_object(self,**kw):
            data=objects[kw["Key"]]
            return self.head_object(**kw)|{"Body":StreamingBody(BytesIO(data),len(data))}
    store.client=Memory()
storage.Store.configured=classmethod(lambda cls:store)


def db(sql,*args):
    return admin.execute(sql,args).fetchone()[0]


def identity(user):
    return dict(issuer="synthetic",subject=user,display_name=user,verified_email=user+"@example.com")


clients={}
members={}
orgs={}
for label in "BA":
    for role in ["owner","security_admin","reviewer","contributor","viewer"]:
        user="shared" if (label,role) in [("A","contributor"),("B","viewer")] else label+role
        if user not in clients:
            with api.database(identity(user),login=True):
                pass
            c=TestClient(api.app,base_url=auth.ORIGIN)
            sid=auth.random()
            auth.sessions[sid]=dict(identity=identity(user),csrf=auth.random(),until=time.time()+1800,end=time.time()+28800)
            c.cookies.set(auth.COOKIE,sid)
            c.headers.update({"origin":auth.ORIGIN,"x-csrf-token":auth.sessions[sid]["csrf"]})
            clients[user]=c
        if role=="owner":
            with api.database(identity(user)) as conn:
                result=conn.execute("""select * from trust.mutate('create',gen_random_uuid(),gen_random_uuid(),
                    org_name=>%s,org_slug=>%s,zone=>'UTC')""",(label,label.lower())).fetchone()
                t=orgs[label]=result["organization_id"]
        else:
            token=secrets.token_bytes(32)
            with api.database(identity(label+"owner")) as conn:
                conn.execute("select set_config('trust.org',%s,true)",(str(t),))
                conn.execute("""select trust.mutate('invite',gen_random_uuid(),gen_random_uuid(),%s,
                    new_role=>%s,address=>%s,token_digest=>%s)""",(t,role,user+"@example.com",token))
            with api.database(identity(user)) as conn:
                result=conn.execute("""select * from trust.mutate('accept',gen_random_uuid(),gen_random_uuid(),
                                       token_digest=>%s)""",(token,)).fetchone()
        members[t,user]=str(result["result_id"])
A,B=orgs["A"],orgs["B"]
def transport_pdf():
    data=bytearray(b"%PDF-1.7\n")
    offsets=[]
    records=["<< /Type /Catalog /Pages 2 0 R >>","<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>"]
    for n in (6,7):
        records.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
                       f"<< /Font << /F1 5 0 R >> >> /Contents {n} 0 R >>")
    records.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for page in (1,2):
        stream=f"BT /F1 14 Tf 72 720 Td (Synthetic policy page {page}) Tj ET\n"
        records.append(f"<< /Length {len(stream)} >>\nstream\n{stream}endstream")
    for n,record in enumerate(records,1):
        offsets.append(len(data))
        data.extend(f"{n} 0 obj\n{record}\nendobj\n".encode())
    start=len(data)
    data.extend(b"xref\n0 8\n0000000000 65535 f \n")
    for offset in offsets:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    return bytes(data)


pdf=transport_pdf()
file=dict(filename="policy.pdf",content_type="application/pdf",effective_on=str(date.today()),
          size_bytes=len(pdf),sha256=sha256(pdf).hexdigest())


def post(user,t,path,body,status,key=None):
    h={"X-Organization-ID":str(t),"Idempotency-Key":str(key or uuid4())}
    res=clients[user].post("/api/v1/documents/"+path,json=body,headers=h)
    assert res.status_code==status,(path,res.status_code,status,res.headers.get("x-request-id"))
    if status>=400:
        assert res.json()["error"]["request_id"]==res.headers["x-request-id"]
    return res.json()


def reserve(user="shared",t=A,status=201,key=None,**change):
    body=file|dict(title="Policy",category="Security",owner_id=members[t,user],sensitivity="confidential")|change
    return post(user,t,"upload-sessions",body,status,key)


def replacement(ticket,user="Aowner",status=201):
    return post(user,A,ticket["document_id"]+"/versions",file|dict(expected_current_version_id=ticket["version_id"]),status)


def put(ticket):
    url=ticket["put_url"]
    query=parse_qs(urlsplit(url).query)
    assert int(query["X-Amz-Expires"][0])<=900
    assert all(h.lower() in query["X-Amz-SignedHeaders"][0].split(";") for h in ticket["required_headers"])
    if live:
        def send():
            return httpx.put(url,headers=ticket["required_headers"],content=pdf,verify=str(root/"cert"),trust_env=False).status_code
        assert send()==200 and send() in (409,412)
    else:
        objects[urlsplit(url).path.split("/")[-1]]=pdf


def confirm(ticket,user="shared",t=A,status=202,key=None,**extra):
    return post(user,t,ticket["document_id"]+"/confirm-upload",
                {k:ticket[k] for k in ("session_id","version_id")}|extra,status,key)


def parallel(fn):
    gate=Barrier(20)
    def run(_):
        gate.wait(timeout=20)
        return fn()
    with ThreadPoolExecutor(20) as executor:
        return list(executor.map(run,range(20)))


if os.getenv("T9_STORAGE")=="1":
    from drill import scoped_reader
    try:
        for user,t in (("shared",A),("Bcontributor",B)):
            ticket=reserve(user,t)
            put(ticket)
            confirm(ticket,user,t)
        assert scoped_reader(globals()),"Provider cannot enforce version-only signer scope"
    finally:
        process.terminate()
        process.wait(timeout=15)
    raise SystemExit

if os.getenv("T9_CAPACITY")=="1":
    import runpy
    try:
        runpy.run_path("scancheck.py",init_globals={"context":globals()})
    finally:
        process.terminate()
        process.wait(timeout=15)
    raise SystemExit

if os.getenv("T8_CHECK")=="1":
    from test_review import exercise
    try:
        exercise(globals())
        if os.getenv("T9_DRILL")=="1":
            from drill import rehearse
            rehearse(globals())
    finally:
        for suffix in ("access","secret"):
            (root/("download_"+suffix)).unlink(missing_ok=True)
        if live:
            process.terminate()
            process.wait(timeout=15)
    raise SystemExit

k=uuid4()
first=reserve(key=k)
assert reserve(key=k)["session_id"]==first["session_id"]
reserve(key=k,title="changed",status=409)
reserve("Aviewer",status=403)
reserve("shared",B,status=403)
reserve(sensitivity="restricted",status=403)
reserve(size_bytes=10485761,status=422)
reserve(content_type="text/plain",status=422)
confirm(first,status=409)
if live:
    with httpx.Client(verify=str(root/"cert"),trust_env=False) as client:
        url=first["put_url"]
        headers=first["required_headers"]
        assert client.put(url,headers=headers,content=b"x"*len(pdf)).status_code in (400,403)
        assert client.put(url,headers={k:v for k,v in headers.items() if k!="If-None-Match"},
                          content=pdf).status_code in (400,403)
        assert client.get(url.split("?")[0]).status_code==403
    confirm(first,status=409)
    print("MinIO checksum rejection, signed conditional header and anonymous read denial PASS")
put(first)
confirm(first,user="Aowner",status=404)
confirm(first,t=B,status=403)
for key in ["generation","bucket","url","key","VersionId"]:
    confirm(first,status=400,**{key:"forged"})
confirm(first,status=404,version_id=str(uuid4()))
confirm(first,status=413,generation="x"*5000)
assert db("select count(*) from delivery.outbox")==0
admin.execute("""create function public.abort_test() returns trigger language plpgsql as $$
 begin raise exception 'rollback test'; end $$;
 create trigger abort_test after insert on delivery.outbox for each row execute function public.abort_test()""")
confirm(first,status=503)
assert db("select count(*) from evidence.versions")==db("select count(*) from delivery.outbox")==0
admin.execute("drop trigger abort_test on delivery.outbox")
key=uuid4()
receipts=parallel(lambda:confirm(first,key=key))
receipt=receipts[0]
assert all(x==receipt for x in receipts)
assert receipt["evidence_id"]==first["version_id"]==receipt["version_id"]
for table in ("delivery.outbox","evidence.items","evidence.versions","intake.confirmations"):
    assert db("select count(*) from "+table)==1
print("Role gates, forged fields, storage pinning, rollback and 20 confirmations PASS")
# Exercise T5 dispatch -> authenticated WF-01 -> actual workflow code -> T5 API.
from unittest.mock import patch
flow=TestClient(wf01.app,base_url="https://ingress.invalid")
backend=TestClient(delivery.app,base_url="https://backend.invalid")
(wf01.ROOT/"callback_key").write_text(secrets.token_hex(32))
assert flow.post("/internal/v1/jobs/document-processing",json={}).status_code==403
signed={}
handoffs=[]
real_client=httpx.AsyncClient
# Reuse a workflow runtime per scenario. Only the pipe exchange is serialized.
# Each concurrent caller still authenticates, executes the node and calls the backend.
node_pipe=Lock()
def workflow_runtime():
    return subprocess.Popen(["node","handoff.cjs"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)

async def downstream(req):
    if req.url.host=="workflow.invalid":
        assert req.headers["x-wf01-key"]==(wf01.ROOT/"webhook_key").read_text()
        assert "authorization" not in req.headers
        assert b"private.pdf" not in req.content and b"generation" not in req.content
        with node_pipe:
            if runtime.stdin.closed:
                # T7 dispatches additional fixtures after the R2 runtime exits.
                reply=subprocess.check_output(["node","handoff.cjs"],input=req.content+b"\n")
            else:
                runtime.stdin.write(req.content+b"\n")
                runtime.stdin.flush()
                reply=runtime.stdout.readline()
            assert reply,"Workflow runtime exited"
        route=json.loads(Path("WF-01.json").read_text())["nodes"][-1]["parameters"]
        assert route["method"]=="POST" and route["genericAuthType"]=="httpHeaderAuth"
        response=flow.post(urlsplit(route["url"]).path,json=json.loads(reply),
            headers={"X-WF01-Callback":(wf01.ROOT/"callback_key").read_text()})
        if len(handoffs)==1 and response.status_code==200:
            raise httpx.ReadTimeout("lost workflow reply",request=req)
        return httpx.Response(response.status_code,json=response.json())
    assert req.url.host=="backend.invalid"
    response=backend.post(req.url.path,headers=dict(req.headers),content=req.content)
    handoffs.append(response.status_code)
    return httpx.Response(response.status_code,json=response.json())


async def ingress(req):
    signed.update(headers=dict(req.headers),content=req.content)
    response=flow.post(req.url.path,headers=dict(req.headers),content=req.content)
    return httpx.Response(response.status_code,json=response.json())


def wf_client(**kwargs):
    return real_client(transport=httpx.MockTransport(downstream))


async def dispatch():
    async with real_client(transport=httpx.MockTransport(ingress)) as client:
        return await wf16.dispatch_once(client,"https://ingress.invalid/internal/v1/wf-01",A,
                dispatcher,workflow,(wf01.ROOT/"dispatcher.pem").read_bytes())


with workflow_runtime() as runtime, patch.object(wf01.httpx,"AsyncClient",wf_client):
    assert asyncio.run(dispatch())
    assert handoffs==[201],handoffs
    assert not wf01.active
    assert db("select state from delivery.outbox")=="accepted"
    assert not asyncio.run(dispatch())
    def duplicate():
        res=flow.post("/internal/v1/wf-01",**signed)
        assert res.status_code==200,res.status_code
        return res.json()["job_id"]
    tampered=json.loads(signed["content"])
    tampered["organization_id"]=str(B)
    assert flow.post("/internal/v1/wf-01",headers=signed["headers"],json=tampered).status_code==403
    # First response discarded, repeat the signed delivery with identical scope.
    assert len(set(parallel(duplicate)))==1
assert handoffs.count(201)==1 and handoffs.count(200)==20
assert db("select count(*) from delivery.jobs")==db("select count(*) from delivery.workflow_runs")==1
assert db("select state from delivery.outbox where id=%s",receipt["event_id"])=="accepted"
print("R1 signed WF-01 handoff, 20 duplicate deliveries, single durable job and lost response PASS")

replacement(first,"shared",403)
replacement(first,"Areviewer",403)
replacement(first,"Aviewer",403)
second=replacement(first)
third=replacement(first,"Asecurity_admin")
put(second)
put(third)
ack=dict(expected_current_version_id=first["version_id"],acknowledge_immediate_invalidation=True)
confirm(second,"Aowner",status=409)
confirm(second,"Aowner",status=409,**(ack|{"acknowledge_immediate_invalidation":False}))
assert db("select current_version::text from evidence.documents where id=%s",first["document_id"])==first["version_id"]
confirm(second,"Aowner",**ack)
confirm(third,"Asecurity_admin",status=409,**ack)
assert db("select state from evidence.upload_sessions where id=%s",third["session_id"])=="stale"
assert db("select count(*) from evidence.versions where acknowledged and warning_revision=1")==1
assert db("select state from delivery.jobs")=="cancelled"
assert confirm(first,key=key)==receipt
assert len(clients["shared"].get("/api/v1/documents",headers={"x-organization-id":str(A)}).json()["items"])==1
print("V1 replacement role matrix, acknowledgement, stale pointer and supersession PASS")

# Inject metadata and streamed-byte defects after a successful transport.
from contextlib import contextmanager
@contextmanager
def defect(name):
    client=store.client
    listing,head,read=client.list_object_versions,client.head_object,client.get_object
    def versions(**args):
        info=listing(**args)
        if name=="ambiguous":
            info["Versions"]*=2
        if name=="delete":
            info["DeleteMarkers"]=[{}]
        if name=="missing":
            info["Versions"][0].pop("VersionId")
        if name=="null":
            info["Versions"][0]["VersionId"]="null"
        return info
    def metadata(**args):
        info=head(**args)
        if name=="checksum":
            info.pop("ChecksumSHA256",None)
        if name=="size":
            info["ContentLength"]+=1
        return info
    def stream(**args):
        info=read(**args)
        if name=="sdk_checksum":
            def corrupt(**kwargs):
                raise FlexibleChecksumError(error_msg="synthetic mismatch")
            info["Body"].iter_chunks=corrupt
        if name=="empty_generation":
            info["VersionId"]=""
        if name=="swapped":
            info["VersionId"]="wrong-generation"
        if name=="altered":
            info["Body"].close()
            info["Body"]=StreamingBody(BytesIO(b"x"*len(pdf)),len(pdf))
        return info
    with patch.object(client,"list_object_versions",versions),patch.object(client,"head_object",metadata),patch.object(client,"get_object",stream):
        yield


for fault in ("missing","null","ambiguous","delete","checksum","size","swapped","altered",
              "sdk_checksum","empty_generation"):
    ticket=reserve("Bowner",B)
    put(ticket)
    with defect(fault):
        confirm(ticket,"Bowner",B,422)
    assert db("select state from evidence.upload_sessions where id=%s",ticket["session_id"])=="quarantined"
assert db("select count(*) from delivery.outbox where org=%s",B)==0
assert db("select count(*) from evidence.versions where org=%s",B)==0
print("V2 missing/null, duplicate generations, delete marker, checksum, size and swapped bytes PASS")
gated=reserve("Areviewer")
put(gated)
with patch.object(store.client,"get_bucket_versioning",return_value={"Status":"Suspended"}):
    confirm(gated,"Areviewer",status=503)
    reserve("Aowner",status=503)
    assert confirm(first,key=key)==receipt
assert db("select state from evidence.upload_sessions where id=%s",gated["session_id"])=="reserved"
admin.execute("update trust.memberships set state='removed' where id=%s",(members[A,"Areviewer"],))
confirm(gated,"Areviewer",status=404)
assert db("select count(*) from evidence.versions")==2
print("Versioning gate, receipt replay without storage and revoked uploader PASS")

# R2 exercise the genuine dispatch deadline, then deliver the new assignment.
abandoned=delivery.invoke("dispatch",A,"dispatch",dispatcher,workflow)
assert abandoned["envelope"]["resource_id"]==second["version_id"]
start=time.monotonic()
if os.environ.get("T6_REALTIME")!="1":
    admin.execute("update delivery.outbox set deadline=clock_timestamp()-interval '1 second' where state='dispatching'")
while not delivery.invoke("reaper",A,"sweep"):
    assert time.monotonic()-start<35
    time.sleep(1)
elapsed=time.monotonic()-start
assert elapsed<=35
if os.environ.get("T6_REALTIME")=="1":
    assert elapsed>=29
    print(f"R2 real dispatcher recovery {elapsed:.2f}s PASS")
admin.execute("update delivery.outbox set available_at=clock_timestamp() where state='retry_wait'")
with workflow_runtime() as runtime, patch.object(wf01.httpx,"AsyncClient",wf_client):
    assert asyncio.run(dispatch())
assert db("select count(*) from delivery.jobs where state='queued'")==1
print("R2 redispatch and single acceptance after timeout PASS")

if os.getenv("T7_CHECK")=="1":
    import runpy
    runpy.run_path("scancheck.py",init_globals={"context":globals()})

if os.getenv("T6_BROWSER")=="1":
    if not live:
        import ssl
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        class SyntheticUpload(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def reply(self,status):
                self.send_response(status)
                self.send_header("Access-Control-Allow-Origin",auth.ORIGIN)
                self.send_header("Access-Control-Allow-Methods","PUT")
                self.send_header("Access-Control-Allow-Headers","if-none-match,content-type,x-amz-checksum-sha256")
                self.end_headers()

            def do_OPTIONS(self):
                self.reply(204)

            def do_PUT(self):
                name=urlsplit(self.path).path.split("/")[-1]
                assert self.headers["If-None-Match"]=="*" and name not in objects
                assert self.headers["Content-Type"]=="application/pdf"
                data=self.rfile.read(int(self.headers["Content-Length"]))
                assert self.headers["x-amz-checksum-sha256"]==base64.b64encode(sha256(data).digest()).decode()
                objects[name]=data
                self.reply(200)

        listener=ThreadingHTTPServer(("127.0.0.1",9000),SyntheticUpload)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(root/"cert",root/"key")
        listener.socket=tls.wrap_socket(listener.socket,server_side=True)
        Thread(target=listener.serve_forever,daemon=True).start()
    server=uvicorn.Server(uvicorn.Config(api.app,host="127.0.0.1",port=8443,access_log=False,
        ssl_certfile=str(root/"cert"),ssl_keyfile=str(root/"key")))
    Thread(target=server.run,daemon=True).start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(.1)
    subprocess.run(["node","browser-intake.cjs"],input=json.dumps(dict(sid=clients["Aowner"].cookies[auth.COOKIE],
        url=auth.ORIGIN,pdf=base64.b64encode(pdf).decode())),text=True,check=True,timeout=120)
    server.should_exit=True
if live:
    process.terminate()
    process.wait(timeout=15)
