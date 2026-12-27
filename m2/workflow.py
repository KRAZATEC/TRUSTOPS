"""Serialized, append-only commands for the questionnaire lab."""
from hashlib import sha256
import json
from uuid import UUID
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from retrieval import search, snapshot
from provider import draft

def check(condition,code=409):
    if not condition:
        raise HTTPException(code)

def context(db,org,f,view):
    # Same lock order for every derived operation. Questionnaire writes take the second lock.
    db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))",(str(org),))
    db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))",(str(org)+str(f),))
    form=view(db,f)
    check(form["phase"]=="needs_review" and not form["pairs"])
    member,role=db.execute("select member,trust.access(%s) from trust.discover() where org=%s",(org,org)).fetchone()
    history=[]
    answers={}
    for seq,actor,action,data,at,rev in db.execute("""select seq,actor,action,details,at,rev
        from survey.activity where org=%s and form=%s order by seq""",(org,f)):
        history.append(dict(seq=seq,actor=str(actor),action=action,at=at,rev=rev,
                            reason=data["reason"],question=data.get("question")))
        if rev==form["rev"] and "answer" in data:
            answers[data["question"]]=dict(data["answer"],seq=seq)
    items={}
    for q in form["items"]:
        if q["excluded"]:
            continue
        rows=search(db,org,q["text"])
        answer=answers.get(q["id"])
        if answer and answer["retrieval"]["sources"]!=snapshot(rows):
            answer=dict(review="stale",seq=answer["seq"])
        items[q["id"]]=dict(question=q,answer=answer,sources=rows)
    return dict(form=f,rev=form["rev"],head=history[-1]["seq"] if history else 0,
                actor=str(member),role=role,items=items,history=history)

def command(db,org,f,view,p):
    state=context(db,org,f,view)
    actor=state["actor"]
    key=UUID(p["operation"])
    digest=sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()
    prev=db.execute("select digest,actor from survey.activity where org=%s and operation=%s",(org,key)).fetchone()
    if prev:
        check(prev==(digest,UUID(actor)) and p["form"]==str(f))
        return state
    check(p["form"]==str(f) and p["rev"]==state["rev"] and p["head"]==state["head"])
    action=p["action"]
    reason=p["reason"]
    check(isinstance(reason,str) and 0<len(reason.strip())<=256,422)
    data=dict(reason=reason,policy="1",question=p.get("question"))
    item=state["items"].get(data["question"])
    if action=="draft":
        check(state["role"]=="owner",403)
        check(item and item["question"]["status"]=="reviewed")
        data["answer"]=dict(draft(item["question"],item["sources"],str(key)),author=actor)
    else:
        raise HTTPException(422)
    db.execute("""insert into survey.activity(org,form,rev,operation,digest,actor,action,details)
        values(%s,%s,%s,%s,%s,%s,%s,%s)""",(org,f,state["rev"],key,digest,actor,action,Jsonb(data)))
    return context(db,org,f,view)
