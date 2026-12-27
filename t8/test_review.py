"""Disposable two-tenant review acceptance. Run only in the review-check stage."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
from hashlib import sha256
import json
import subprocess
import threading
import time
from urllib.parse import parse_qs,urlsplit
from uuid import UUID,uuid4

import httpx
import uvicorn
import api
import auth
import delivery
from fixtures import pdf
from supervisor import process
from runner import measure


def exercise(ctx):
    A,B,admin,db=ctx["A"],ctx["B"],ctx["admin"],ctx["db"]
    clients,provider,post=ctx["clients"],ctx["provider"],ctx["post"]
    root=ctx["root"]
    for suffix in ("access","secret"):
        (root/("download_"+suffix)).write_bytes((root/("intake_"+suffix)).read_bytes())
    assert db("""select count(*) from pg_class where relnamespace='review'::regnamespace
        and relkind='r' and relrowsecurity and relforcerowsecurity
        and not has_table_privilege('trust_api',oid,'SELECT,INSERT,UPDATE,DELETE')
        and not has_table_privilege('trust_evidence',oid,'UPDATE,DELETE')""")==2
    reader=httpx.Client(verify="/run/secrets/cert",trust_env=False)
    worker=uuid4()
    sources={}
    workflow=ctx["workflow"]
    def get(user,t,path,status=200):
        r=clients[user].get("/api/v1/"+path,headers={"x-organization-id":str(t)})
        assert r.status_code==status,(user,path,r.status_code,status)
        return r.json()

    def ticket(user,t,name,prior=None,sensitivity="confidential",lines=None,**extra):
        raw=pdf(lines if lines is not None else [name+" ONE",name+" TWO"])
        file=ctx["file"]|dict(size_bytes=len(raw),sha256=sha256(raw).hexdigest())|extra
        if prior:
            row=post(user,t,prior["document_id"]+"/versions",file|dict(expected_current_version_id=prior["version_id"]),201)
        else:
            row=ctx["reserve"](user,t,title=name,sensitivity=sensitivity,**file)
        assert reader.put(row["put_url"],headers=row["required_headers"],content=raw).status_code==200
        sources[row["version_id"]]=raw
        return row

    def confirm(user,t,row,prior=None):
        body={k:row[k] for k in ("session_id","version_id")}
        if prior:
            body.update(expected_current_version_id=prior["version_id"],acknowledge_immediate_invalidation=True)
        return clients[user].post("/api/v1/documents/"+row["document_id"]+"/confirm-upload",json=body,
            headers={"x-organization-id":str(t),"idempotency-key":str(uuid4())}).status_code

    def publish(t,row):
        raw=sources[row["version_id"]]
        d=delivery.invoke("dispatch",t,"dispatch",ctx["dispatcher"],workflow)
        e=d["envelope"]
        eid=UUID(e["event_id"])
        vid=UUID(row["version_id"])
        assert str(vid)==e["resource_id"]
        delivery.invoke("dispatch",t,"accept",workflow,eid,UUID(d["claim"]),vid,UUID(row["document_id"]),
            uuid4(),delivery.acceptance_key(eid))
        lease=delivery.invoke("worker",t,"claim_bound",worker,uuid4())
        assert lease["version_id"]==str(vid)
        fetched=provider.get_object(Bucket=lease["bucket"],Key=lease["object_key"],VersionId=lease["generation"])
        def clean(f):
            return dict(measure(f),engine="controlled",engine_version="1",signature_version="fixture",verdict="clean")
        payload=process(lease,fetched["Body"].read(),fetched["VersionId"],clean,"7.4.2")
        assert "pages" in payload,payload.get("code")
        result=delivery.invoke("worker",t,"finish",UUID(lease["job_id"]),worker,UUID(lease["lease_id"]),vid,
            lease["attempt"],lease["fence"],lease["generation"],uuid4(),delivery.Jsonb(payload))
        assert result["status"]=="succeeded"
        return row

    def upload(user,t,name,prior=None,**opts):
        row=ticket(user,t,name,prior,**opts)
        assert confirm(user,t,row,prior)==202
        return publish(t,row)

    def path(row):
        return row["document_id"]+"/versions/"+row["version_id"]

    def detail(user,t,row,status=200,suffix=""):
        return get(user,t,"documents/"+path(row)+suffix,status)

    def decide(user,t,row,outcome="approved",status=201,key=None,**overrides):
        body=dict(version_id=row["version_id"],item_id=row["version_id"],expected_revision=3,
                  reason="Internal review canary",outcome=outcome)|overrides
        return post(user,t,row["document_id"]+"/review",body,status,key)

    def download(user,t,row,status=200,key=None):
        grant=post(user,t,path(row)+"/download",{},status,key)
        if status==200:
            query=parse_qs(urlsplit(grant["get_url"]).query)
            assert int(query["X-Amz-Expires"][0])<=60
            assert query["versionId"]==[db("select generation from evidence.versions where id=%s",row["version_id"])]
            res=reader.get(grant["get_url"])
            assert res.status_code==200 and res.content==sources[row["version_id"]]
            assert res.headers["content-disposition"].startswith("attachment")
        return grant

    a=upload("shared",A,"Atlas v1")
    key=uuid4()
    receipt=decide("Areviewer",A,a,key=key)
    assert receipt==decide("Areviewer",A,a,key=key)
    decide("Areviewer",A,a,key=key,status=409,reason="different")
    before=detail("Areviewer",A,a)
    assert date.fromisoformat(before["review_due"])==datetime.fromisoformat(before["confirmed_at"]).date()+timedelta(days=90)
    assert [c["text"] for c in before["chunks"]]==["Atlas v1 ONE","Atlas v1 TWO"]
    first_key=uuid4()
    download("shared",A,a,key=first_key)
    b=upload("Bcontributor",B,"Beacon v1")
    decide("Breviewer",B,b)
    a2=upload("Aowner",A,"Atlas v2",a)
    decide("Areviewer",A,a2,"rejected")
    assert receipt==decide("Areviewer",A,a,key=key)
    for row in (a,a2):
        download("Areviewer",A,row,403)
        assert "chunks" not in detail("Areviewer",A,row)
    old=detail("Areviewer",A,a)
    download("shared",A,a,403,first_key)
    bucket,key_name,generation=admin.execute("select bucket,object_key::text,generation from evidence.versions where id=%s",
        (a["version_id"],)).fetchone()
    assert provider.get_object(Bucket=bucket,Key=key_name,VersionId=generation)["Body"].read()==sources[a["version_id"]]
    assert old["review"]=="approved" and old["superseded_by"]==a2["version_id"]
    assert old["provenance"]==before["provenance"]
    assert db("select array_agg(encode(digest,'hex') order by page_number) from evidence.pages where version_id=%s",
              a["version_id"])==[p["sha256"] for p in before["pages"]]
    history=get("Aviewer",A,"documents/"+a["document_id"])
    assert len(history["items"])==2 and history["current"]["review"]=="rejected"
    assert history["current"]["predecessor"]==a["version_id"]
    replay=uuid4()
    assert download("Breviewer",B,b,key=replay)["expires_at"]==download("Breviewer",B,b,key=replay)["expires_at"]
    # Advance just this synthetic receipt beyond its deadline.
    admin.execute("update review.grants set issued_at=clock_timestamp()-interval '61 seconds' where request_key=%s",(replay,))
    download("Breviewer",B,b,410,replay)
    assert db("""select count(*) from review.downloads d join review.grants g on g.id=d.grant_id
        where g.request_key=%s""",replay)==2
    assert db("select count(*) from evidence.versions")==db("select count(*) from evidence.items")==3
    assert db("select count(*) from delivery.jobs where state='succeeded'")==3
    assert db("select count(*) from evidence.decisions where outcome='approved'")==2
    assert db("select count(*) from evidence.decisions where outcome='rejected'")==1
    assert db("select count(*) from evidence.observations o join evidence.versions v on v.id=o.version_id where v.digest=o.digest and v.size_bytes=o.size_bytes")==9
    for row,marker in [(a,"Atlas v1"),(b,"Beacon v1"),(a2,"Atlas v2")]:
        assert db("select array_agg(body order by page_number) from evidence.pages where version_id=%s",
            row["version_id"])==[marker+" ONE",marker+" TWO"]
        print(marker,sha256(sources[row["version_id"]]).hexdigest())
    print("M1 three-version demonstration, immutable lineage, two approvals, one rejection PASS")
    for t,label,row,other in [(A,"A",a2,b),(B,"B",b,a)]:
        trace=get(label+"owner",t,"audit-events?target="+row["version_id"]+"&limit=100")["items"]
        assert {"evidence.confirmed","delivery.accepted","delivery.running","evidence.scan","evidence.parse",
                "evidence.published","evidence."+("approved" if t==B else "rejected")}<={r["action"] for r in trace}
        assert all(word not in str(trace) for word in ("canary","generation","policy.pdf","http","signature","sha256"))
        foreign_job=db("select id from delivery.jobs where version_id=%s",other["version_id"])
        assert not get(label+"owner",t,"audit-events?target="+str(foreign_job))["items"]
        assert not get(label+"owner",t,"audit-events?target="+other["version_id"])["items"]
        assert detail("shared",t,other,404)["error"]["code"]==detail("shared",t,row|{"version_id":str(uuid4())},404)["error"]["code"]
        download("shared",t,other,404)
    print("Redacted trace, cross-tenant selectors and indistinguishable missing IDs PASS")

    # Separate fixtures. Keep the original role assignments unchanged.
    for t,label,contributor,viewer in [(A,"A","shared","Aviewer"),(B,"B","Bcontributor","shared")]:
        owner,manager,reviewer=[label+r for r in ("owner","security_admin","reviewer")]
        ordinary=upload(contributor,t,label+" ordinary",lines=["X"*2001,None,label+" LAST"])
        restricted=upload(reviewer,t,label+" restricted",sensitivity="restricted")
        empty=upload(owner,t,label+" scan",lines=[None])
        ctx["reserve"](viewer,t,status=403)
        ctx["reserve"](contributor,t,status=403,sensitivity="restricted")
        separate=ticket(manager,t,label+" independent")
        assert confirm(viewer,t,separate)==403
        assert confirm(owner,t,separate)==404
        assert confirm(manager,t,separate)==202
        publish(t,separate)
        download(contributor,t,separate,403)
        decide(manager,t,separate,status=403)
        decide(owner,t,separate)
        replacement=upload(manager,t,label+" independent replacement",separate)
        download(manager,t,separate,403)
        assert detail(owner,t,replacement)["predecessor"]==separate["version_id"]
        if t==B:
            upload(owner,t,"B owner replacement",replacement)
        for user in (owner,manager,reviewer,contributor,viewer):
            can_read=user!=viewer
            can_review=user in (owner,manager,reviewer)
            get(user,t,"audit-events",200 if user in (owner,manager) else 403)
            get(user,t,"organizations/"+str(t)+"/members",200 if user in (owner,manager) else 403)
            r=detail(user,t,ordinary)
            assert r["readable"]==can_read and r["can_review"]==can_review
            assert ("chunks" in r)==can_read
            download(user,t,ordinary,200 if can_read else 403)
            detail(user,t,restricted,200 if can_review else 404)
            download(user,t,restricted,200 if can_review else 404)
            scan=detail(user,t,empty)
            assert scan["code"]=="NO_TEXT" and scan["page_count"]==1 and scan["guidance"]
            assert not ({"pages","chunks","get_url","generation","bucket","object_key"}&set(scan))
            download(user,t,empty,403)
            if not can_review:
                decide(user,t,ordinary,status=403)
            if user not in (owner,manager):
                post(user,t,ordinary["document_id"]+"/versions",ctx["file"]|dict(
                    expected_current_version_id=ordinary["version_id"]),403)
        decide(reviewer,t,restricted,status=403)
        decide(manager,t,restricted,outcome="rejected")
        download(owner,t,restricted,403)
        decide(reviewer,t,empty,status=409)
        decide(reviewer,t,ordinary,status=404,item_id=restricted["version_id"])
        decide(reviewer,t,ordinary,status=409,expected_revision=2)
        decide(reviewer,t,ordinary,status=422,reason=" ")
        d=detail(reviewer,t,ordinary,suffix="?limit=1")
        assert d["pages"][1]["blank"] and d["chunks"][0]["end_offset"]==2000
        nxt=detail(reviewer,t,ordinary,suffix="?limit=1&cursor="+d["next_cursor"])
        assert nxt["chunks"][0]["text"]=="X" and nxt["chunks"][0]["start_offset"]==2000
        detail(reviewer,t,ordinary,400,"?cursor=invalid")
        # Revoking membership must also block an otherwise valid grant replay.
        grant_key=uuid4()
        download(contributor,t,ordinary,key=grant_key)
        member=ctx["members"][t,contributor]
        revision=db("select revision from trust.memberships where id=%s",member)
        for state in ("suspended","active"):
            changed=clients[manager].patch(f"/api/v1/organizations/{t}/members/{member}",
                json=dict(status=state,expected_revision=revision),headers={"idempotency-key":str(uuid4())})
            assert changed.status_code==200,changed.status_code
            revision=changed.json()["revision"]
            if state=="suspended":
                download(contributor,t,ordinary,404,grant_key)
        assert detail(contributor,t,ordinary)["readable"]
        print("S2",label,"five memberships, restricted, NO_TEXT, self-review and chunk pagination PASS")
    assert detail("shared",A,a2)["readable"] is False
    assert detail("shared",B,b)["readable"] is False
    assert detail("shared",A,a)["review"]=="approved"

    row=upload("shared",A,"Concurrency")
    def concurrent(user):
        body=dict(item_id=row["version_id"],version_id=row["version_id"],expected_revision=3,
            outcome="approved",reason="Checked")
        return clients[user].post("/api/v1/documents/"+row["document_id"]+"/review",json=body,
            headers={"x-organization-id":str(A),"idempotency-key":str(uuid4())}).status_code
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(concurrent,["Areviewer","Asecurity_admin"]))==[201,409]
    pair=[ticket(user,A,"Candidate "+str(i),row) for i,user in enumerate(["Aowner","Asecurity_admin"])]
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda x:confirm(x[0],A,x[1],row),zip(["Aowner","Asecurity_admin"],pair)))
    assert sorted(results)==[202,409],results
    assert db("select count(*) from evidence.versions where predecessor=%s",row["version_id"])==1
    assert db("select count(*) from evidence.decisions where version_id=%s",row["version_id"])==1
    assert db("select count(*) from evidence.versions")==db("select count(*) from evidence.items")
    download("Aowner",A,row,403)
    print("S4 decision and replacement races PASS")
    server=uvicorn.Server(uvicorn.Config(api.app,host="127.0.0.1",port=8443,access_log=False,
        ssl_certfile="/run/secrets/cert",ssl_keyfile="/run/secrets/key"))
    threading.Thread(target=server.run,daemon=True).start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(.1)
    subprocess.run(["node","browser-review.cjs"],input=json.dumps(dict(url=auth.ORIGIN,
        reviewer=clients["Areviewer"].cookies[auth.COOKIE],owner=clients["Aowner"].cookies[auth.COOKIE])),
        text=True,check=True,timeout=150)
    server.should_exit=True
    reader.close()
