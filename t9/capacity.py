"""Two live tenant queues, private local test transports and real clamd."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
from threading import Barrier,Lock
from time import monotonic,sleep
from uuid import UUID,uuid4
import httpx
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient
import extraction_api
from fixtures import pdf
from scanner import scan
from worker import Worker


def qualify(ctx):
    source=pdf(["A"*20000]*100,size=10<<20)
    digest=sha256(source).hexdigest()
    print("T9 V7 fixture",digest,len(source))
    workers={}
    output=Lock()
    for label,user in [("A","shared"),("B","Bcontributor")]:
        tenant=ctx[label]
        # Load a separate backend application and binding for each tenant.
        spec=spec_from_file_location("tenant"+label,"delivery.py")
        api=module_from_spec(spec)
        spec.loader.exec_module(api)
        api.ROOT=Path("/tmp")/label
        api.ROOT.mkdir()
        (api.ROOT/"worker").write_bytes(Path("/tmp/worker").read_bytes())
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        (api.ROOT/"worker.pub").write_bytes(key.public_key().public_bytes(
            serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
        who=uuid4()
        extraction_api.app=api.app
        extraction_api.configure(ctx["provider"],ctx["store"].bucket,who,tenant)
        assert api.app.state.worker_scope==(who,tenant) and api.app.state.grant
        reader=httpx.Client(verify="/run/secrets/cert",trust_env=False)
        workers[label]=(tenant,user,Worker(who,tenant,key,"https://backend.invalid","https://localhost:9000",
            TestClient(api.app,base_url="https://backend.invalid"),reader))
    def enqueue(label):
        tenant,user,w=workers[label]
        while ctx["db"]("select count(*) from evidence.upload_sessions where org=%s and reserved_at>clock_timestamp()-interval '60 seconds'",tenant)>=10:
            sleep(1)
        ticket=ctx["reserve"](user,tenant,size_bytes=len(source),sha256=digest)
        assert w.reader.put(ticket["put_url"],headers=ticket["required_headers"],content=source,timeout=20).status_code==200
        ctx["confirm"](ticket,user,tenant)
        invoke=ctx["delivery"].invoke
        flow=ctx["workflow"]
        d=invoke("dispatch",tenant,"dispatch",ctx["dispatcher"],flow)
        eid=UUID(d["envelope"]["event_id"])
        invoke("dispatch",tenant,"accept",flow,eid,UUID(d["claim"]),UUID(ticket["version_id"]),
            UUID(ticket["document_id"]),uuid4(),ctx["delivery"].acceptance_key(eid))
    def attempt(i):
        label="AB"[i%2]
        w=workers[label][2]
        times={}
        class Meter(Worker):
            def post(self,op,*args):
                stamp=monotonic()
                result=super().post(op,*args)
                times[op]=monotonic()-stamp
                return result
            def read(self,lease):
                stamp=monotonic()
                data=super().read(lease)
                times["get"]=monotonic()-stamp
                return data
        def scanner(stream):
            stamp=monotonic()
            result=scan(stream,"/tmp/clamd.sock")
            times["scan"]=monotonic()-stamp
            return result
        client=Meter(w.identity,w.tenant,w.key,w.endpoint,w.storage,w.api,w.reader)
        gate.wait(timeout=10)
        start=monotonic()
        sleep((i+1)*.037)
        result=client.once(scanner)
        elapsed=monotonic()-start
        times["jitter_checks_parse"]=elapsed-sum(times.values())
        times["total"]=elapsed
        with output:
            print("T9 V7",label,width,i,{k:round(v,3) for k,v in times.items()},result and result["status"])
        assert result and result["status"]=="succeeded" and elapsed<=105
        assert ctx["db"]("""select count(*) from evidence.chunks c join delivery.jobs j
           on j.version_id=c.version_id where j.id=%s""",result["job_id"])==1000
        return label,times
    for width in (1,2):
        samples={"A":[],"B":[]}
        with ThreadPoolExecutor(2*width) as pool:
            for n in range(0,20,width):
                gate=Barrier(width*2)
                for i in range(width*2):
                    enqueue("AB"[i%2])
                for label,times in pool.map(attempt,range(n*2,(n+width)*2)):
                    samples[label].append(times)
        for label,rows in samples.items():
            assert len(rows)==20
            for stage in rows[0]:
                values=sorted(row[stage] for row in rows)
                print("T9 V7",label,width,stage,"p95",round(values[18],3),"max",round(values[-1],3))
    assert ctx["db"]("select count(*) from delivery.attempts where outcome='succeeded' and ended_at<deadline")==80
    print("T9 V7 80 durable attempts PASS")
