"""Exercise PDF-14 with parsed input against T4 on a disposable cluster."""
import verify as t
from runner import sealed,parse
from fixtures import pdf
from hashlib import sha256
from uuid import uuid4

def submit(version,lines,prior=None):
    data=pdf(lines)
    digest=sha256(data).digest()
    with sealed(data) as stream:
        pages=[p["text"] for p in parse(stream,version)["pages"]]
    sid=uuid4()
    doc,v,_=t.call("Aowner",t.A,"reserve",sid,uuid4(),prior and prior[0],prior and prior[1],
        t.mids[t.A,"owner"],"PDF14","Policy","confidential","lab","test.pdf",
        "application/pdf",len(data),digest,t.today,None,None)
    assert t.call("Aowner",t.A,"confirm",doc,sid,v,prior and prior[1],bool(prior),
        "generation",len(data),digest,uuid4())=="confirmed"
    t.start(v)
    result=t.call(None,t.A,"publish",v,2,uuid4(),len(data),digest,"controlled","1","snapshot-1",
                  "clean",len(data),digest,"pypdf",version,pages)
    assert result==("no_text" if lines==[None] else "published")
    return doc,v

def denied(v):
    assert not t.readable("Areviewer",t.A,v)
    with t.denies(t.errors.InsufficientPrivilege,t.errors.InvalidParameterValue):
        t.decide(v)

for version in ("7.0.1","7.4.2"):
    # Age synthetic reservations to isolate the tenant quota between scenarios.
    t.admin.execute("""update evidence.upload_sessions set reserved_at=reserved_at-interval '1 hour',
        deadline=deadline-interval '1 hour'""")
    _,empty=submit(version,[None])
    denied(empty)
    for table in ("pages","chunks"):
        assert not t.scalar("select count(*) from evidence."+table+" where version_id=%s",empty)
    _,rejected=submit(version,["REJECT"])
    t.decide(rejected,outcome="rejected")
    denied(rejected)
    prior=submit(version,["PRIOR"])
    _,current=submit(version,["FIRST","",None,"LAST"],prior)
    denied(prior[1])
    assert t.readable("Areviewer",t.A,current)
    assert t.scalar("select array_agg(page_number order by chunk_index) from evidence.chunks where version_id=%s",current)==[1,4]
    for state in ("deletion_pending","deleted","restoring"):
        # Simulate lifecycle state in the test database only. Roll back fixture injection.
        with t.admin.transaction(force_rollback=True):
            t.admin.execute("alter table evidence.version_state disable trigger valid_transition")
            t.admin.execute("update evidence.version_state set retention=%s where id=%s",(state,current))
            t.admin.execute("alter table evidence.version_state enable trigger valid_transition")
            with t.context(t.admin,"Areviewer",t.A) as q:
                assert not q("select evidence.readable(%s,%s)",(t.A,current)).fetchone()[0]
                with t.denies(t.errors.InvalidParameterValue),t.admin.transaction():
                    q("select evidence.decide(%s,%s,3,gen_random_uuid(),'approved','test',gen_random_uuid())",(t.A,current))
    print("PDF-14",version,"NO_TEXT, rejected, superseded, purge and restore read/decision gates PASS")
