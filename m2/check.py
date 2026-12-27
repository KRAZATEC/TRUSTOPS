"""Run only inside questionnaire-check."""
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import subprocess
import psycopg
from psycopg.types.json import Jsonb

def connect():
    return psycopg.connect(dbname="synthetic",user="postgres",autocommit=True,
        password=Path("/run/secrets/pg_password").read_text().strip())

db=connect()
sql=db.execute
def tenant(label):
    org,uid=uuid4(),uuid4()
    sql("insert into trust.organizations(id,name,slug,timezone) values(%s,%s,%s,'UTC')",(org,label,label))
    sql("insert into trust.users(id,issuer,subject,email,display_name) values(%s,'lab',%s,%s,%s)",
        (uid,label,label+"@example.invalid",label))
    sql("insert into trust.memberships(org,user_id,role) values(%s,%s,'owner')",(org,uid))
    return org

A,B=tenant("alpha"),tenant("beta")
f,g,q,r,job=uuid4(),uuid4(),*sorted([uuid4(),uuid4()]),uuid4()
def scope(c,t,subject):
    c.execute("set role survey_lab")
    for name,value in (("org",str(t)),("issuer","lab"),("subject",subject)):
        c.execute("select set_config(%s,%s,false)",("trust."+name,value))

def apply(op,n,p=None,k=None,t=A,form=f,c=db):
    return c.execute("select survey.apply(%s,%s,%s,%s,%s,%s)",
        (t,form,k or uuid4(),n,op,Jsonb(p or {}))).fetchone()[0]

def deny(fn,code):
    try:
        fn()
    except psycopg.Error as e:
        assert e.sqlstate==code,(e.sqlstate,str(e))
        return
    raise AssertionError("unexpected success")

scope(db,A,"alpha")
assert apply("create",0,{"title":"Synthetic"})==1
src=dict(bucket="lab",key=str(uuid4()),generation="v1",sha256="01"*32,bytes=81,format="xlsx",sources=["Security"])
key=uuid4()
for _ in range(2):
    assert apply("import",1,src,key)==2
deny(lambda:apply("import",1,dict(src,bytes=82),key),"P0001")
assert apply("map",2,{"mapping":{"text":"A"}})==3
x=dict(id=str(q),source=1,text="Question one?",locator={"cell":"A1","row":1,"column":1},
       confidence=0.8,uncertain=True,category="Access",response="boolean",required=True,instructions="",options=[])
y=dict(x,id=str(r),text="Question two?",locator={"cell":"A2","row":2,"column":1})
deny(lambda:apply("publish",3,{"questions":[x,dict(y,source=2)]},job),"23503")
assert sql("select count(*) from survey.questions").fetchone()==(0,)
for _ in range(2):
    assert apply("publish",3,{"questions":[x,y]},job)==4
deny(lambda:apply("publish",3,{"questions":[x]},job),"P0001")
print("Import and job replay, changed replay and atomic rollback PASS")

edit=dict(x,expected=1,text="Edited?")
def race(_):
    with connect() as c:
        scope(c,A,"alpha")
        try:
            return apply("correct",4,edit,c=c)
        except psycopg.errors.RaiseException as e:
            assert "revision conflict" in str(e)
            return 0
with ThreadPoolExecutor(2) as pool:
    assert sorted(pool.map(race,range(2)))==[0,5]
deny(lambda:apply("correct",5,edit),"P0001")
assert sql("select original from survey.questions where id=%s",(q,)).fetchone()==(x["text"],)
assert sql("select body from survey.revisions where question=%s order by n",(q,)).fetchall()==[(x["text"],),("Edited?",)]
for table in ("files","questions","revisions","events"):
    deny(lambda:sql("delete from survey."+table),"42501")
deny(lambda:sql("update survey.questions set original='changed'"),"42501")
pair=dict(a=str(q),b=str(r),reason="same control")
deny(lambda:apply("suggest",5,dict(a=str(r),b=str(q))),"23514")
assert apply("suggest",5,pair)==6
assert apply("decide",6,dict(pair,decision="confirm"))==7
deny(lambda:apply("decide",7,dict(pair,decision="dismiss")),"23505")
assert apply("archive",7)==8
deny(lambda:apply("correct",8,dict(edit,expected=2)),"P0001")
assert apply("restore",8)==9
assert sql("select phase from survey.forms").fetchone()==("needs_review",)
assert [a for a, in sql("select action from survey.events order by rev")]==[
    "create","import","map","publish","correct","suggest","decide","archive","restore"]
print("Concurrent corrections, original, ordered duplicates, archive, restore and audit PASS")

scope(db,B,"alpha")
assert sql("select count(*) from survey.forms").fetchone()==(0,)
deny(lambda:apply("archive",9),"42501")
scope(db,B,"beta")
apply("create",0,{"title":"Other"},t=B,form=g)
for name, in sql("select tablename from pg_tables where schemaname='survey'"):
    assert not sql("select 1 from survey."+name+" where org=%s",(A,)).fetchall()
deny(lambda:apply("archive",9),"42501")
sql("reset role")
deny(lambda:sql("insert into survey.sources values(%s,%s,1,1,'bad')",(B,f)),"23503")
assert sql("select count(*) from pg_class where relnamespace='survey'::regnamespace and relkind='r' and relrowsecurity and relforcerowsecurity").fetchone()==(11,)
for role in ("viewer","reviewer","contributor","security_admin"):
    sql("update trust.memberships set role=%s where org=%s",(role,A))
    scope(db,A,"alpha")
    assert bool(sql("select 1 from survey.forms").fetchall())==(role=="security_admin")
    if role!="security_admin":
        deny(lambda:apply("archive",9),"42501")
    sql("reset role")
sql("update trust.memberships set state='suspended' where org=%s",(A,))
scope(db,A,"alpha")
deny(lambda:apply("archive",9),"42501")
sql("reset role")
sql("set role trust_api")
deny(lambda:sql("select * from survey.forms"),"42501")
print("Eleven forced RLS policies, role restrictions, suspension, tenant isolation and foreign keys PASS")
result=subprocess.run(["alembic","downgrade","007_review"],capture_output=True,text=True)
assert result.returncode and "refusing rollback of populated" in result.stderr
sql("reset role")
assert sql("select count(*) from survey.forms").fetchone()==(2,)
print("Empty downgrade, re-upgrade and populated downgrade refusal PASS")
