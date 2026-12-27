"""Offline fixture server. No network listener outside the BuildKit namespace."""
import json
from contextvars import ContextVar
from psycopg import sql
import secrets
import subprocess
from threading import Thread
from pathlib import Path
from uuid import uuid4,uuid5,UUID
from difflib import SequenceMatcher
import time
import psycopg
from psycopg.types.json import Jsonb
import uvicorn
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse
from samples import xlsx,pdf
from preview import preview,measure
from workbook import COLUMNS

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
sessions={secrets.token_hex(32):s for s in ("owner","admin","outsider")}
subject=ContextVar("subject")
password=secrets.token_hex(32)
org=uuid4()
fixtures={"xlsx":xlsx(),"csv":b'ID,Question,Category,Answer\n1,Is encryption required?,Privacy,\n',
          "pdf":pdf(("Are backups encrypted? How often?","Is MFA required?"))}
formats=["boolean","text","multiple","single","attachment","number","date","custom","unknown"]
taxonomy={"Access control":"access|mfa|authentication","Encryption":"encrypt|cipher",
          "Data protection":"retention|data protection","Incident response":"incident",
          "Business continuity":"continuity|backup","Vulnerability management":"vulnerab",
          "Secure development":"development|sdlc","Privacy":"privacy","Vendor management":"vendor",
          "Physical security":"physical"}
def category(text):
    return next((k for k,v in taxonomy.items() if any(w in text.lower() for w in v.split("|"))),"Unclassified")

def connect():
    return psycopg.connect(dbname="synthetic",user="survey_session",password=password)

def bootstrap():
    return psycopg.connect(dbname="synthetic",user="postgres",
        password=Path("/run/secrets/pg_password").read_text().strip())

def require(ok):
    if not ok:
        raise HTTPException(422,"Invalid fixture or edit")

@app.middleware("http")
async def auth(request,call):
    actor=sessions.get(request.cookies.get("lab",""))
    if request.headers.get("host")!="127.0.0.1:8765" or not actor:
        from fastapi.responses import Response
        return Response(status_code=403)
    if request.method=="POST" and request.headers.get("origin")!="http://127.0.0.1:8765":
        from fastapi.responses import Response
        return Response(status_code=403)
    subject.set(actor)
    return await call(request)

@app.get("/")
def index():
    return FileResponse("lab.html")

@app.get("/sample/{kind}")
def sample(kind:str):
    from fastapi.responses import Response
    require(kind in fixtures)
    return Response(fixtures[kind])

def scoped(db):
    db.execute("set local role survey_lab")
    for key,val in (("org",str(org)),("issuer","fixture"),("subject",subject.get())):
        db.execute("select set_config(%s,%s,true)",("trust."+key,val))

@app.get("/forms")
def forms():
    with connect() as db:
        scoped(db)
        return db.execute("select id,title,phase from survey.forms order by title,id").fetchall()

def view(db,f):
    row=db.execute("select title,rev,result,phase from survey.forms where org=%s and id=%s",(org,f)).fetchone()
    if not row:
        raise HTTPException(404)
    title,rev,job,phase=row
    items=db.execute("select items from survey.layouts where org=%s and form=%s and job=%s order by rev desc limit 1",(org,f,job)).fetchone()
    originals={}
    base=[]
    for q,body,loc,cat,resp,required,instructions,options in db.execute("""select id,original,locator,category,response,required,instructions,options from survey.questions q
        join survey.revisions r on (q.org,q.job,q.id)=(r.org,r.job,r.question)
        where q.org=%s and q.job=%s and r.n=1 order by ordinal""",(org,job)):
        originals[str(q)]=dict(text=body,locator=loc)
        base.append(dict(id=str(q),sources=[str(q)],text=body,category=cat,response=resp,excluded=False,status="needs_review",required=required,instructions=instructions,options=options))
    pairs=db.execute("""select d.a,d.b from survey.duplicates d left join survey.dispositions s using(org,job,a,b)
        where d.org=%s and d.job=%s and s.decision is null""",(org,job)).fetchall()
    history=db.execute("select rev,action,at,actor from survey.events where org=%s and form=%s order by rev",(org,f)).fetchall()
    snapshots=db.execute("select rev,items from survey.layouts where org=%s and form=%s order by rev",(org,f)).fetchall()
    decisions=db.execute("select a,b,decision,reason from survey.dispositions where org=%s and job=%s",(org,job)).fetchall()
    categories=db.execute("""select distinct x->>'category' from survey.layouts l,
        lateral jsonb_array_elements(l.items) x where l.org=%s order by 1 limit 100""",(org,)).fetchall()
    allowed,labels=db.execute("select formats,labels from survey.policy where org=%s",(org,)).fetchone()
    return dict(labels=labels,actor=subject.get(),id=f,title=title,phase=phase,rev=rev,items=items[0] if items else base,originals=originals,
                categories=[c for c, in categories if c],suggestions={key:category(v["text"]) for key,v in originals.items()},
                pairs=pairs,history=history,formats=allowed,snapshots=dict(snapshots),decisions=decisions)

@app.get("/forms/{f}")
def read(f:UUID):
    with connect() as db:
        scoped(db)
        return view(db,f)

def generate(kind,sheet,columns,form):
    rows=previews[kind]["sheets"][sheet-1]["rows"]
    text=columns["question"]
    chosen=[v for v in columns.values() if v]
    require(set(columns)=={"question","context","answer","category","id","options"})
    require(len(chosen)==len(set(chosen)) and all(k in rows[0]["cells"] for k in chosen))
    require(text in rows[0]["cells"])
    questions=[]
    for row in rows if kind=="pdf" else rows[1:]:
        cells=row["cells"]
        original=cells.get(text,"")
        require(original.strip() and len(original)<=8192)
        loc=dict(page=row["row"],start=row["start"],end=row["end"]) if kind=="pdf" else dict(
            sheet=previews[kind]["sheets"][sheet-1]["name"],row=row["row"],column=COLUMNS.index(text)+1,cell=text+str(row["row"]))
        loc.update(external_id=cells.get(columns["id"],""),prior_answer=cells.get(columns["answer"],""))
        questions.append(dict(id=str(uuid5(form,json.dumps(loc,sort_keys=True))),text=original,source=row["row"] if kind=="pdf" else sheet,
            locator=loc,category=cells.get(columns.get("category"),"") or category(original),
            instructions=cells.get(columns.get("context"),""),response="unknown",required=False,
            options=cells.get(columns["options"],"").splitlines(),confidence=0 if kind=="pdf" else 1,uncertain=True))
    require(1<=len(questions)<=100)
    return questions

@app.post("/preview/{kind}")
async def inspect(kind:str,request:Request):
    require(kind in fixtures and request.headers.get("content-length")==str(len(fixtures[kind])))
    require(await request.body()==fixtures[kind])
    return previews[kind]

@app.post("/write")
def write(data:dict):
    try:
        with connect() as db:
            scoped(db)
            db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))",(str(org),))
            f=UUID(data["id"])
            op=data["op"]
            revision=data["rev"]
            def change(action,p):
                nonlocal revision
                key=uuid5(f,str(revision)+"/"+action) if op=="import" else uuid4()
                revision=db.execute("select survey.apply(%s,%s,%s,%s,%s,%s)",
                    (org,f,key,revision,action,Jsonb(p))).fetchone()[0]
            if op=="import":
                kind=data["kind"]
                sheet=data["sheet"]
                cols=data["columns"]
                doc=previews[kind]
                require(1<=sheet<=len(doc["sheets"]))
                require(revision==0)
                questions=generate(kind,sheet,cols,f)
                change("create",{"title":data["title"]})
                labels=["Page "+str(n+1) for n in range(len(questions))] if kind=="pdf" else [s["name"] for s in doc["sheets"]]
                change("import",dict(bucket="fixture",key=str(f),generation=doc["sha256"],bytes=doc["size_bytes"],
                                     sha256=doc["sha256"],format=kind,sources=labels))
                change("map",{"mapping":dict(sheet=sheet,columns=cols)})
                change("publish",{"questions":questions})
                for i,x in enumerate(questions):
                    for y in questions[:i]:
                        if SequenceMatcher(None,x["text"].casefold(),y["text"].casefold()).ratio()>=.9:
                            a,b=sorted([x["id"],y["id"]])
                            change("suggest",dict(a=a,b=b))
            elif op=="decide":
                change(op,{k:data[k] for k in ("a","b","decision","reason")})
            elif op in ("archive","restore"):
                change(op,{})
            else:
                current=view(db,f)
                items=current["items"]
                i=data["index"]
                require(type(i)==int and 0<=i<len(items))
                item=items[i]
                if op=="exclude":
                    item["excluded"]=not item["excluded"]
                elif op=="move":
                    require(i>0)
                    items[i-1],items[i]=items[i],items[i-1]
                elif op=="merge":
                    other=items.pop(i+1)
                    items[i]=dict(item,id=str(uuid4()),text=item["text"]+" "+other["text"],
                        sources=list(dict.fromkeys(item["sources"]+other["sources"])),status="needs_review")
                elif op=="split":
                    cut=int(data["cut"])
                    require(0<cut<len(item["text"]))
                    items[i:i+1]=[dict(item,id=str(uuid4()),text=t,status="needs_review") for t in (item["text"][:cut],item["text"][cut:])]
                elif op=="add":
                    items.append(dict(id=str(uuid4()),sources=[],text=data["text"],category="Manual",
                                      response="unknown",options=[],status="needs_review",excluded=False))
                elif op=="edit":
                    require(data["response"] in current["formats"] and len(data["category"])<=128)
                    options=data["options"].splitlines()
                    require(len(options)<=50 and all(0<len(o)<=100 for o in options))
                    if data["response"] in ("multiple","single","custom"):
                        require(options)
                    require(type(data["required"]) is bool and isinstance(data["instructions"],str) and len(data["instructions"])<=2048)
                    require(isinstance(data["text"],str) and 0<len(data["text"].strip())<=8192)
                    item.update(required=data["required"],instructions=data["instructions"],text=data["text"],category=data["category"],response=data["response"],options=options,
                                status="needs_review" if data["response"]=="unknown" else "reviewed")
                else:
                    raise HTTPException(422)
                change(op,dict(items=items))
            return view(db,f)
    except (ValueError,KeyError,IndexError,TypeError):
        raise HTTPException(422) from None
    except psycopg.Error:
        raise HTTPException(409,"Revision conflict or invalid change") from None

import workflow
import jobs
from fastapi import BackgroundTasks

def consume(f):
    with connect() as db:
        scoped(db)
        jobs.tick(db,org,view,f,daily=False)

@app.get("/review/{f}")
def queue(f:UUID):
    with connect() as db:
        scoped(db)
        return workflow.context(db,org,f,view)

@app.post("/review/{f}")
def act(f:UUID,data:dict,background:BackgroundTasks):
    try:
        with connect() as db:
            scoped(db)
            require(data["action"]!="quota")
            state=workflow.command(db,org,f,view,data,fixtures["xlsx"])
        if data["action"]=="batch":
            background.add_task(consume,f)
        return state
    except (ValueError,TypeError,KeyError,AttributeError):
        raise HTTPException(422) from None

if __name__=="__main__":
    # Only generated fixtures are admitted. Use controlled scan observations.
    previews={k:preview(v,k,lambda s:dict(**measure(s),verdict="clean")) for k,v in fixtures.items()}
    with bootstrap() as db:
        db.execute(sql.SQL("create role survey_session login password {} in role survey_lab").format(sql.Literal(password)))
        db.execute("insert into trust.organizations(id,name,slug,timezone) values(%s,'Lab','lab','UTC')",(org,))
        db.execute("insert into trust.users(issuer,subject,email,display_name) values('fixture','owner','owner@example.invalid','Owner')")
        db.execute("insert into trust.memberships(org,user_id,role) select %s,id,'owner' from trust.users where issuer='fixture'",(org,))
        db.execute("insert into trust.users(issuer,subject,email,display_name) values('fixture','admin','admin@example.invalid','Admin')")
        db.execute("insert into trust.memberships(org,user_id,role) select %s,id,'security_admin' from trust.users where issuer='fixture' and subject='admin'",(org,))
        import retrieval
        db.execute(Path("assurance.sql").read_text())
        db.execute("insert into survey.policy values(%s,%s,%s,30)",(org,formats,Jsonb({"AC-1":"Access","DP-1":"Privacy","BC-1":"Continuity"})))
        retrieval.seed(db,org)
        other=uuid4()
        db.execute("insert into trust.organizations(id,name,slug,timezone) values(%s,'Other','other','UTC')",(other,))
        db.execute("insert into survey.policy values(%s,array['unknown','text'],'{}',7)",(other,))
        retrieval.record(db,other,"foreign","AC-1",retrieval.MFA)
    subject.set("owner")
    with connect() as db:
        scoped(db)
        retrieval.evaluate(db,org)
        import provider
        provider.evaluate()
        assert db.execute("select formats from survey.policy").fetchall()==[(formats,)]
        assert not retrieval.search(db,other,"MFA")
    subject.set("outsider")
    with connect() as db:
        scoped(db)
        assert not db.execute("select * from survey.policy").fetchall()
        assert not retrieval.search(db,org,"MFA")
    server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8765,access_log=False))
    Thread(target=server.run,daemon=True).start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(.1)
    subprocess.run(["node","browser.cjs"],input=json.dumps(list(sessions)),text=True,check=True,timeout=120)
    subject.set("owner")
    def run_and_count():
        jobs.daily_run(connect,scoped,org,view)
        with connect() as db:
            scoped(db)
            return db.execute("select count(*) from survey.activity where action='monitor' and details->>'reason'='Synthetic worker'").fetchone()[0]
    assert run_and_count()==run_and_count()>=2
    print("Daily synthetic report tick and restart replay PASS")
