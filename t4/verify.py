"""Synthetic PostgreSQL contract tests. Only run in the isolated evidence-check stage."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import psycopg
from psycopg import errors

print("T4 migration round trip PASS")
today = datetime.now(timezone.utc).date()
digest = sha256(b"synthetic").digest()


def connect(user="workspace_login"):
    secret = "pg_password" if user == "postgres" else "api_password"
    return psycopg.connect(host="127.0.0.1", dbname="synthetic", user=user,
                           password=Path("/run/secrets", secret).read_text().strip(), autocommit=True)


admin = connect("postgres")
api = connect()
print(admin.execute("show server_version").fetchone())
# No runtime role can supply measured storage or worker observations in T4.
# Use a disposable role to exercise only the internal calls in this test.
internal = ["reserve", "confirm", "start_processing", "publish", "fail"]
admin.execute("create role fixture_backend")
admin.execute("grant usage on schema evidence to fixture_backend")
for name in internal:
    admin.execute(f"grant execute on function evidence.{name} to fixture_backend")


@contextmanager
def context(c, user, org=None):
    with c.transaction():
        if user:
            for k, value in dict(issuer="synthetic", subject=user, display_name=user,
                                 verified_email=user+"@example.com").items():
                c.execute("select set_config(%s,%s,true)", ("trust."+k, value))
        if org is not None:
            c.execute("select set_config('trust.org',%s,true)", (str(org),))
        yield c.execute


@contextmanager
def denies(*expected):
    try:
        yield
    except expected:
        return
    raise AssertionError(f"expected {expected}")


def call(user, org, name, *fields, abort=False):
    privileged = name in internal
    with connect("postgres" if privileged else "workspace_login") as c:
        if privileged:
            c.execute("set session authorization fixture_backend")
        with context(c,user,org) as q:
            args = (org, *fields)
            sql = f"select * from evidence.{name}("+",".join(["%s"]*len(args))+")"
            result = q(sql,args).fetchone()
            if abort:
                raise RuntimeError("injected rollback")
            return result[0] if len(result)==1 else result


def race(*jobs):
    barrier = Barrier(len(jobs))
    def run(job):
        barrier.wait(timeout=15)
        try:
            return job()
        except (errors.InvalidParameterValue,errors.InsufficientPrivilege):
            return "denied"
    with ThreadPoolExecutor(len(jobs)) as pool:
        return list(pool.map(run,jobs))


roles = ["owner","security_admin","reviewer","contributor","viewer"]
orgs, mids = {}, {}
for label in "BA":
    for role in roles:
        user = "shared" if (label,role) in [("A","contributor"),("B","viewer")] else label+role
        with context(api,user) as q:
            q("select trust.identify()")
        if role=="owner":
            with context(api,user) as q:
                org, mid, _ = q("""select * from trust.mutate('create',gen_random_uuid(),gen_random_uuid(),
                    org_name=>%s,org_slug=>%s,zone=>'UTC')""",(label,label.lower())).fetchone()
                orgs[label]=org
        else:
            token = sha256(uuid4().bytes).digest()
            with context(api,label+"owner",org) as q:
                q("""select trust.mutate('invite',gen_random_uuid(),gen_random_uuid(),%s,
                    new_role=>%s,address=>%s,token_digest=>%s)""",(org,role,user+"@example.com",token))
            with context(api,user) as q:
                mid=q("""select result_id from trust.mutate('accept',gen_random_uuid(),gen_random_uuid(),
                    token_digest=>%s)""",(token,)).fetchone()[0]
        mids[org,role]=mid
A,B=orgs["A"],orgs["B"]


def reserve(user="shared", t=A, doc=None, prior=None, sensitivity="confidential",
            effective=today, due=None, sid=None, owner=None, size=9, mime="application/pdf"):
    sid = sid or uuid4()
    doc, v, deadline = call(user,t,"reserve",sid,uuid4(),doc,prior,owner or mids[t,"owner"],
         "Policy","Security",sensitivity,"lab","original.pdf",mime,size,digest,effective,due,None)
    return doc,sid,v,prior


def confirm(row,user="shared",t=A,ack=None,generation="g1",measured=digest,abort=False,cancel=False):
    return call(user,t,"confirm",*row,row[3] is not None if ack is None else ack,
                generation,9,measured,uuid4(),cancel,abort=abort)


def start(v,t=A,rev=1):
    return call(None,t,"start_processing",v,rev,uuid4())


def publish(v,t=A,pages=None,rev=2,scan=digest,parsed=digest,verdict="clean",abort=False):
    return call(None,t,"publish",v,rev,uuid4(),9,scan,"scanner","1","123",verdict,
                9,parsed,"parser","1",["Alpha","Beta"] if pages is None else pages,abort=abort)


def decide(v,user="Areviewer",t=A,rev=3,outcome="approved",key=None):
    return call(user,t,"decide",v,rev,key or uuid4(),outcome,"Checked source",uuid4())


def scalar(sql,*args):
    return admin.execute(sql,args).fetchone()[0]


def readable(user,t,v):
    with context(api,user,t) as q:
        return q("select evidence.readable(%s,%s)",(t,v)).fetchone()[0]


a1=reserve()
assert reserve(sid=a1[1])==a1
with denies(RuntimeError):
    confirm(a1,abort=True)
assert scalar("select count(*) from evidence.versions")==0
assert scalar("select state from evidence.upload_sessions where id=%s",a1[1])=="reserved"
assert race(*([lambda:confirm(a1)]*20))==["confirmed"]*20
v1=a1[2]
for table in ("versions","items","version_state","observations"):
    assert scalar(f"select count(*) from evidence.{table}")==1
assert scalar("select count(*) from evidence.history where action='confirmed'")==1
assert start(v1)==2
with denies(RuntimeError):
    publish(v1,abort=True)
assert scalar("select count(*) from evidence.pages")==0
assert scalar("select count(*) from evidence.observations")==1
assert not readable("Aowner",A,v1)
print("Confirmation x20, one version/item/state, rollback before and after publication PASS")
for invalid in ([],["x"]*101,["x"*100001],[None],["x"*100000]*20+["x"]):
    with denies(errors.InvalidParameterValue):
        publish(v1,pages=invalid)
sample="😀"*2000+"z"
assert publish(v1,pages=[sample,"\u2000\u0085\u3000","\u200b"])=="published"
assert scalar("select count(*) from evidence.pages where blank")==1
assert admin.execute("""select chunk_index,page_number,start_offset,end_offset,digest
 from evidence.chunks order by chunk_index""").fetchall()==[
    (0,1,0,2000,sha256(sample[:2000].encode()).digest()),(1,1,2000,2001,sha256(b"z").digest()),
    (2,3,0,1,sha256("\u200b".encode()).digest())]
assert readable("shared",A,v1) and not readable("Aviewer",A,v1)
with denies(errors.InvalidParameterValue):
    publish(v1)
with denies(errors.InsufficientPrivilege):
    decide(v1,"shared")
with denies(errors.InvalidParameterValue):
    decide(v1,rev=1)
assert race(lambda:decide(v1),lambda:decide(v1,"Aowner")).count("denied")==1
assert scalar("select count(*) from evidence.decisions")==1
print("Limits, Unicode blankness, exact chunks, stale revision and concurrent decisions PASS")

b1=reserve("Bcontributor",B)
vb=b1[2]
assert confirm(b1,"Bcontributor",B)=="confirmed"
start(vb,B)
assert publish(vb,B,["b"*20000]*100)=="published"
assert scalar("select count(*) from evidence.chunks where version_id=%s",vb)==1000
key=uuid4()
assert decide(vb,"Breviewer",B,key=key)==decide(vb,"Breviewer",B,key=key)
assert not readable("shared",B,vb)
assert readable("Breviewer",B,vb)
assert not readable("Aowner",B,vb)
print("B maximum scalar count and 1000 chunks, role switching and decision replay PASS")
# Negative integrity probes bypass RLS only to exercise the underlying constraints.
for sql,args,error in [
 ("update evidence.documents set current_version=%s where id=%s",(vb,a1[0]),errors.ForeignKeyViolation),
 ("update evidence.documents set owner_id=%s where id=%s",(mids[B,"owner"],a1[0]),errors.ForeignKeyViolation),
 ("delete from evidence.items where id=%s",(v1,),errors.ForeignKeyViolation),
 ("delete from evidence.version_state where id=%s",(v1,),errors.ForeignKeyViolation),
 ("insert into evidence.items(org,id) values(%s,%s)",(A,v1),errors.UniqueViolation),
 ("update evidence.chunks set item_id=%s where version_id=%s",(vb,v1),errors.CheckViolation),
 ("update evidence.chunks set page_number=99 where version_id=%s and chunk_index=0",(v1,),errors.ForeignKeyViolation),
 ("insert into evidence.decisions select gen_random_uuid(),org,item_id,version_id,reviewer,outcome,reason,expected_revision,decided_at from evidence.decisions where item_id=%s",(v1,),errors.UniqueViolation)
]:
    with denies(error), admin.transaction():
        admin.execute(sql,args)

for role in ["Aviewer","Acontributor"]:
    with denies(errors.InsufficientPrivilege):
        reserve(role)
with denies(errors.InsufficientPrivilege):
    reserve(sensitivity="restricted")
with denies(errors.InsufficientPrivilege):
    reserve(owner=mids[B,"owner"])
with denies(errors.CheckViolation):
    reserve(size=10485761)
with denies(errors.CheckViolation):
    reserve(mime="text/plain")
with denies(errors.InsufficientPrivilege):
    reserve(doc=a1[0],prior=v1)
two=[reserve("Aowner",A,a1[0],v1) for _ in range(2)]
with denies(errors.InvalidParameterValue):
    confirm(two[0],"Aowner",ack=False)
with denies(errors.InsufficientPrivilege):
    confirm(two[0],"Asecurity_admin")
assert readable("shared",A,v1)
results=race(*[lambda x=x:confirm(x,"Aowner") for x in two])
assert sorted(results)==["confirmed","stale"]
v2=two[results.index("confirmed")][2]
assert not readable("Aowner",A,v1)
assert scalar("select review from evidence.version_state where id=%s",v1)=="approved"
assert scalar("select superseded_by from evidence.version_state where id=%s",v1)==v2
assert start(v2)==2
publish(v2)
with denies(errors.InsufficientPrivilege):
    decide(v2,"Aowner")
decide(v2,outcome="rejected")
assert not readable("Aowner",A,v2) and not readable("Aowner",A,v1)
with denies(errors.CheckViolation):
    admin.execute("update evidence.documents set current_version=%s where id=%s",(v1,a1[0]))
with denies(errors.CheckViolation):
    admin.execute("update evidence.version_state set revision=revision-1 where id=%s",(v2,))
with denies(errors.CheckViolation):
    admin.execute("update evidence.upload_sessions set state='reserved',confirmed_version=null where id=%s",(a1[1],))
with context(api,"Breviewer",B) as q:
    assert q("select count(*) from evidence.chunks").fetchone()==(1000,)
assert readable("Breviewer",B,vb)
assert scalar("select count(*) from evidence.decisions where outcome='approved'")==2
print("Composite keys, delayed checks, warning, replacement race and three-version history PASS")

blank=reserve("Aowner",sensitivity="restricted")
assert confirm(blank,"Aowner")=="confirmed"
start(blank[2])
assert publish(blank[2],pages=["","\n\u202f"])=="no_text"
assert not readable("Aowner",A,blank[2])
with denies(errors.InsufficientPrivilege):
    decide(blank[2])
for table in ("pages","chunks"):
    assert scalar(f"select count(*) from evidence.{table} where version_id=%s",blank[2])==0
with context(api,"shared",A) as q:
    assert not q("select id from evidence.versions where id=%s",(blank[2],)).fetchall()
with denies(errors.ForeignKeyViolation):
    admin.execute("update evidence.documents set current_version=%s where id=%s",(v2,blank[0]))

for stage in ("scan","parsed","infected"):
    row=reserve()
    confirm(row)
    start(row[2])
    args={"verdict":"infected"} if stage=="infected" else {stage:bytes(32)}
    assert publish(row[2],**args)=="quarantined"
    assert not readable("Aowner",A,row[2])
    assert scalar("select count(*) from evidence.pages where version_id=%s",row[2])==0
    with denies(errors.InvalidParameterValue):
        start(row[2],rev=3)
print("Restricted NO_TEXT and quarantine with zero publication PASS")
# Additional cases in B keep both tenants below the ten reservations/minute quota.
for effective,due in [(today+timedelta(days=1),None),(today-timedelta(days=1),today)]:
    row=reserve("Bowner",B,effective=effective,due=due)
    confirm(row,"Bowner",B)
    start(row[2],B)
    publish(row[2],B)
    assert not readable("Breviewer",B,row[2])
    with denies(errors.InsufficientPrivilege):
        decide(row[2],"Breviewer",B)
bad=reserve("Bowner",B)
assert confirm(bad,"Bowner",B,generation="null")=="quarantined"
assert scalar("select count(*) from evidence.versions where id=%s",bad[2])==0
cancelled=reserve("Bowner",B)
assert confirm(cancelled,"Bowner",B,cancel=True)=="cancelled"
assert confirm(cancelled,"Bowner",B)=="cancelled"
expired=reserve("Bowner",B)
admin.execute("""update evidence.upload_sessions set deadline=deadline-interval '1 hour',
 reserved_at=reserved_at-interval '1 hour' where id=%s""",(expired[1],))
assert confirm(expired,"Bowner",B)=="expired"

pending=reserve("Bowner",B)
confirm(pending,"Bowner",B)
v=pending[2]
start(v,B)
assert call(None,B,"fail",v,2,"SCANNER_UNAVAILABLE",True,uuid4())=="pending"
assert start(v,B,3)==4
with denies(errors.InvalidParameterValue):
    publish(v,B,rev=2)
replacement=reserve("Bowner",B,pending[0],v)
both=race(lambda:publish(v,B,rev=4),lambda:confirm(replacement,"Bowner",B))
assert both[1]=="confirmed" and both[0] in ("denied","published")
assert not readable("Bowner",B,v)
with denies(errors.InvalidParameterValue):
    publish(v,B,rev=4)
with denies(errors.InvalidParameterValue):
    decide(v,"Breviewer",B,rev=5)
print("Date gates, terminal sessions, retries and publication vs supersession PASS")
tables=[r[0] for r in admin.execute("""select relname from pg_class
 where relnamespace='evidence'::regnamespace and relkind='r' and relrowsecurity and relforcerowsecurity""")]
assert len(tables)==10
for scope in [None,"","bad",A,B]:
    for table in tables:
        with context(api,"Aowner",scope) as q:
            if table in ("upload_sessions","observations"):
                with denies(errors.InsufficientPrivilege):
                    q(f"select org from evidence.{table}")
            else:
                rows=q(f"select distinct org from evidence.{table}").fetchall()
                assert rows==([(A,)] if scope==A and table not in ('pages','chunks') else [])
        for verb in ["insert into {} default values","update {} set id=id","delete from {}","truncate {}"]:
            with denies(errors.InsufficientPrivilege),context(api,"Aowner",scope) as q:
                q(verb.format("evidence."+table))
for private in ("object_key","filename","generation","digest"):
    with denies(errors.InsufficientPrivilege),context(api,"Aowner",A) as q:
        q(f"select {private} from evidence.versions")
with denies(errors.InsufficientPrivilege):
    api.execute("set role trust_evidence")
for i in range(100):
    for scope in (A,B,None):
        try:
            with context(api,"shared",scope) as q:
                rows=q("select distinct org from evidence.documents").fetchall()
                assert rows==([(scope,)] if scope else [])
                assert not q("select id from evidence.chunks").fetchall()
                if i%4==1:
                    raise RuntimeError()
                if i%4==2:
                    q("select 1/0")
                if i%4==3:
                    q("set local statement_timeout='5ms'")
                    q("select pg_sleep(1)")
                    raise AssertionError
        except (RuntimeError,errors.DivisionByZero,errors.QueryCanceled):
            pass
        assert not api.execute("select id from evidence.documents").fetchall()
print("D1/D2 ten forced RLS tables, private columns, 100 single-connection cycles PASS")

for role in ("trust_worker_backend","trust_dispatch","trust_lifecycle"):
    with connect("postgres") as c:
        c.execute("set session authorization "+role)
        with denies(errors.InsufficientPrivilege):
            c.execute("select * from evidence.pages")
with context(api,"Breviewer",B) as q:
    q("create temp table versions(id uuid)")
    q("create temp table documents(id uuid)")
    q("create temp table version_state(id uuid)")
    assert q("select evidence.readable(%s,%s)",(B,vb)).fetchone()==(True,)
with denies(errors.InsufficientPrivilege), context(api,"Breviewer",B) as q:
    q("select evidence.start_processing(%s,%s,1,gen_random_uuid())",(B,vb))
funcs=admin.execute("""select proname,pg_get_userbyid(proowner),proconfig,
 has_function_privilege('trust_api',p.oid,'EXECUTE'),
 exists(select from aclexplode(proacl) where grantee=0),
 has_function_privilege('trust_worker_backend',p.oid,'EXECUTE')
 from pg_proc p where (pronamespace='evidence'::regnamespace or proname='evidence_actor') and prosecdef""").fetchall()
assert len(funcs)==10
for name,owner,path,allowed,public,worker in funcs:
    assert owner==("trust_entry" if name=="evidence_actor" else "trust_evidence")
    assert not public and not worker and path==["search_path=pg_catalog, pg_temp"]
    assert allowed==(name in ["visible","metadata","readable","decide"])
admin.execute("set enable_seqscan=off")
for statement,index in [("select * from evidence.documents where org=%s order by created_at,id","documents_created"),
                        ("select * from evidence.chunks where org=%s order by version_id,chunk_index","chunk_index")]:
    plan=admin.execute("explain "+statement,(B,)).fetchall()
    assert index in str(plan),plan
print("D4-D6 T4 privilege checks, temporary-name collisions, definer inventory and index paths PASS")

# An invalidated uploader must not confirm or even replay a previous receipt.
held=reserve()
with context(api,"Aowner",A) as q:
    q("""select trust.mutate('change',gen_random_uuid(),gen_random_uuid(),%s,%s,1,
       new_state=>'suspended')""",(A,mids[A,"contributor"]))
for attempt in (held,a1):
    with denies(errors.InsufficientPrivilege):
        confirm(attempt)
assert scalar("select state from evidence.upload_sessions where id=%s",held[1])=="reserved"
with context(api,"shared",A) as q:
    assert not q("select id from evidence.documents").fetchall()
# Even a future writer must not skip measurements or change an existing receipt.
latest=replacement[2]
start(latest,B)
with denies(errors.CheckViolation):
    admin.execute("""update evidence.version_state set processing='needs_review',scan='clean',
        extraction='succeeded',review='pending',page_count=1,revision=revision+1 where id=%s""",(latest,))
assert call(None,B,"fail",latest,2,"INVALID_PDF",False,uuid4())=="failed"
with denies(errors.InvalidParameterValue):
    start(latest,B,3)
assert not readable("Bowner",B,latest)
assert not readable("Bowner",B,v)
with connect("postgres") as c:
    c.execute("set session authorization trust_evidence")
    for table in ("versions","items","observations","pages","chunks","decisions","history"):
        with denies(errors.InsufficientPrivilege),context(c,None,B) as q:
            q(f"update evidence.{table} set id=id")
print("Revoked uploader, guarded publication, terminal failure and append-only privileges PASS")
