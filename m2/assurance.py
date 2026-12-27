"""Synthetic continuous assurance. No credentials or provider clients."""
from datetime import timedelta
from hashlib import sha1
from fastapi import HTTPException
from retrieval import record,snapshot,MFA,controls

def now(db):
    return db.execute("select statement_timestamp() at time zone 'UTC'").fetchone()[0]

def change(db,org,action):
    # A deterministic local read-only snapshot stream for one permitted file.
    old,version,meta=db.execute("""select state,version,provenance from survey.chunks
        where org=%s and source='access' order by version desc limit 1""",(org,)).fetchone()
    transitions={"sync":("approved","pending"),"accept":("pending","approved"),
                 "expire":("approved","expired"),"revoke":(None,"revoked")}
    required,new=transitions[action]
    if old=="revoked" or required and old!=required:
        raise HTTPException(409)
    if action=="sync":
        meta=dict(repository="fixture/controls",ref="refs/heads/main",path="evidence/access.txt",
                  commit=sha1(f"fixture-{version}".encode(),usedforsecurity=False).hexdigest(),
                  synced=now(db).isoformat()+"Z")
    else:
        meta={k:meta[k] for k in ("repository","ref","path","commit","synced") if k in meta}
    record(db,org,"access","AC-1",MFA,state=new,version=version+1,metadata=meta,
           days=0 if new=="expired" else None)
    return dict(source="access",previous=old,current=new,version=version+1,provenance=meta)

def meaning(q):
    return [q.get(k) for k in ("text","instructions","category","response","options","required")]

def library(db,org,f,items):
    # Only the latest event for a question in the current revision of an active form.
    for source,seq,a in db.execute("""with ranked as (
      select distinct on(a.form,a.details->>'question') a.form,a.seq,a.details->'answer' answer
      from survey.activity a join survey.forms f
      on (a.org,a.form,a.rev)=(f.org,f.id,f.rev)
      where a.org=%s and a.form<>%s and f.phase='needs_review' and a.details ? 'answer'
      order by a.form,a.details->>'question',a.seq desc)
      select form,seq,answer from ranked where answer->>'review'='approved' order by seq desc""",(org,f)):
        for entry in items.values():
            retrieval=a["retrieval"]
            if ("suggestion" not in entry and entry["question"]["status"]=="reviewed"
                and meaning(entry["question"])==meaning(retrieval["query"])
                and snapshot(entry["sources"])==retrieval["sources"]):
                entry["suggestion"]=dict(form=str(source),approval=seq,text=a["answer"])

def dashboard(db,org,state):
    cutoff=now(db)
    tasks={}
    last=None
    for seq,data in db.execute("""select seq,details from survey.activity where org=%s
        and form=%s and rev=%s and action in ('monitor','request','complete') order by seq""",
        (org,state["form"],state["rev"])):
        if "report" in data:
            last=data["report"]
        for task in data.get("tasks",[]):
            tasks[task["question"]]=task
        if "closed" in data:
            tasks.pop(data["closed"],None)
    counts={}
    missing=[]
    sources={}
    for key,item in state["items"].items():
        answer=item["answer"] or {}
        status=answer.get("review","unreviewed")
        counts[status]=counts.get(status,0)+1
        if not item["sources"] or status=="stale" or answer.get("validated","supported")!="supported":
            missing.append(key)
        for r in item["sources"]:
            sources[r["id"]]=r["expires"]
    report=dict(cutoff=cutoff.isoformat()+"Z",revision=state["rev"],total=len(state["items"]),
                states=counts,missing=missing,sources=sources,open_tasks=len(tasks),
                overdue=[key for key,t in tasks.items() if t["due"]<=cutoff.isoformat()+"Z"])
    state.update(tasks=tasks,report=report,last_report=last)

def monitor(db,state,data,action):
    tasks=state["tasks"]
    report=state["report"]
    key=data.get("question")
    if action=="complete":
        if key not in tasks:
            raise HTTPException(409)
        data["closed"]=key
        return
    keys=[key] if action=="request" else report["missing"]
    data["tasks"]=[dict(question=k,owner="owner",due=(now(db)+timedelta(days=7)).isoformat()+"Z",
                        controls=controls(state["items"][k]["question"]["text"]),reason=data["reason"])
                   for k in keys if k not in tasks]
    if action=="monitor":
        data["report"]=dict(report,open_tasks=len(tasks)+len(data["tasks"]))
        data["reminders"]=report["overdue"]
