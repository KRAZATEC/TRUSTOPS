"""Restartable local worker. Grants are inherited only from the lab owner session."""
from uuid import uuid5
from fastapi import HTTPException
from workflow import context,command
from assurance import now

def send(db,org,f,view,state,action,key,question=None):
    return command(db,org,f,view,dict(form=str(f),rev=state["rev"],head=state["head"],
                   operation=str(key),action=action,reason="Synthetic worker",question=question),None)

def tick(db,org,view,f,daily=True):
    try:
        state=context(db,org,f,view)
    except HTTPException as exc:
        if exc.status_code in (404,409):
            return
        raise
    if state["role"]!="owner":
        raise HTTPException(403)
    for event in state["history"]:
        if event["action"]!="batch" or event["rev"]!=state["rev"]:
            continue
        # Only missing answers. Never replace an edit or regenerate a stale draft here.
        for qid,item in state["items"].items():
            if item["answer"] or item["question"]["status"]!="reviewed":
                continue
            key=uuid5(f,str(event["seq"])+"/"+qid)
            if db.execute("select 1 from survey.activity where org=%s and operation=%s",(org,key)).fetchone():
                continue
            try:
                with db.transaction():
                    state=send(db,org,f,view,state,"draft",key,qid)
            except ValueError:
                state=send(db,org,f,view,state,"quota",key,qid)
    if daily:
        key=uuid5(f,str(state["rev"])+"/daily/"+now(db).date().isoformat())
        if not db.execute("select 1 from survey.activity where org=%s and operation=%s",(org,key)).fetchone():
            send(db,org,f,view,state,"monitor",key)

def daily_run(connect,scoped,org,view):
    with connect() as db:
        scoped(db)
        forms=db.execute("select id from survey.forms where org=%s order by id",(org,)).fetchall()
    for f, in forms:
        with connect() as db:
            scoped(db)
            tick(db,org,view,f)
