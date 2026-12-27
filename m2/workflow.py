"""Serialized, append-only commands for the questionnaire lab."""
from hashlib import sha256
import json
from uuid import UUID
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from retrieval import search, snapshot
import assurance
from provider import draft
from delivery import render
from fastapi.responses import Response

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
    lineage={}
    for seq,actor,action,data,at,rev in db.execute("""select seq,actor,action,details,at,rev
        from survey.activity where org=%s and form=%s order by seq""",(org,f)):
        history.append(dict(seq=seq,actor=str(actor),action=action,at=at,rev=rev,
                            reason=data["reason"],question=data.get("question"),change=data.get("change"),
                            text=data["answer"]["answer"] if rev==form["rev"] and "answer" in data else None))
        if rev==form["rev"] and "answer" in data:
            lineage[seq]=data["answer"]["retrieval"]["sources"]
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
    for event in history:
        item=items.get(event["question"])
        if not item or lineage.get(event["seq"])!=snapshot(item["sources"]):
            event["text"]=None
    assurance.library(db,org,f,items)
    state=dict(form=f,rev=form["rev"],head=history[-1]["seq"] if history else 0,
                actor=str(member),role=role,labels=form["labels"],items=items,history=history)
    assurance.dashboard(db,org,state)
    return state

def command(db,org,f,view,p,template):
    state=context(db,org,f,view)
    actor=state["actor"]
    key=UUID(p["operation"])
    digest=sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()
    prev=db.execute("select digest,actor from survey.activity where org=%s and operation=%s",(org,key)).fetchone()
    if prev:
        check(p["action"]!="download")
        check(prev==(digest,UUID(actor)) and p["form"]==str(f))
        return state
    check(p["form"]==str(f) and p["rev"]==state["rev"] and p["head"]==state["head"])
    action=p["action"]
    reason=p["reason"]
    check(isinstance(reason,str) and 0<len(reason.strip())<=256,422)
    data=dict(reason=reason,policy="1",question=p.get("question"))
    item=state["items"].get(data["question"])
    if action in ("batch","quota"):
        check(state["role"]=="owner",403)
    elif action in ("sync","revoke","accept","expire"):
        check(state["role"]==("security_admin" if action=="accept" else "owner"),403)
        data["change"]=assurance.change(db,org,action)
    elif action in ("monitor","complete"):
        check(state["role"]=="owner",403)
        assurance.monitor(db,state,data,action)
    elif action in ("export","download"):
        check(state["role"]=="owner",403)
        result,data["manifest"]=render(db,org,state,view(db,f),template)
        if action=="download":
            check(db.execute("""select 1 from survey.activity where org=%s and form=%s
                and rev=%s and seq=%s and actor=%s and action='export'
                and at>clock_timestamp()-interval '5 minutes' and details->'manifest'=%s""",
                (org,f,state["rev"],state["head"],actor,Jsonb(data["manifest"]))).fetchone())
            data["export"]=state["head"]
    elif action in ("approve","reject","request","return","escalate","edit"):
        check(item and item["answer"] and item["answer"]["review"]!="stale")
        old=item["answer"]
        if action=="edit":
            check(state["role"]=="owner",403)
            text=p["text"]
            check(isinstance(text,str) and 0<len(text.strip())<=1024,422)
            base=draft(item["question"],item["sources"],str(key))
            valid=base["status"]=="supported" and text in (base["answer"],base["answer"]+".")
            data["answer"]=dict(old,answer=text,review="draft",author=actor,
                validated="supported" if valid else "needs_review",
                claims=base["claims"] if valid else [],previous=old["seq"])
        else:
            check(state["role"]=="security_admin" and actor!=old["author"],403)
            check(old["review"]=="draft")
            if action=="request":
                assurance.monitor(db,state,data,action)
            if action=="approve":
                check(old["validated"]=="supported" and old["citations"])
            data["answer"]=dict(old,review="approved" if action=="approve" else action,
                                revision=old["seq"],reviewer=actor)
    elif action in ("draft","reuse"):
        check(state["role"]=="owner",403)
        check(item and item["question"]["status"]=="reviewed")
        data["answer"]=dict(draft(item["question"],item["sources"],str(key)),author=actor)
        if action=="reuse":
            suggestion=item.get("suggestion")
            check(suggestion and p["approval"]==suggestion["approval"])
            answer=data["answer"]
            check(answer["validated"]=="supported" and suggestion["text"] in (answer["answer"],answer["answer"]+"."))
            answer.update(answer=suggestion["text"],prior=suggestion)
    else:
        raise HTTPException(422)
    db.execute("""insert into survey.activity(org,form,rev,operation,digest,actor,action,details)
        values(%s,%s,%s,%s,%s,%s,%s,%s)""",(org,f,state["rev"],key,digest,actor,action,Jsonb(data)))
    if action=="download":
        return Response(result,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Cache-Control":"no-store","Content-Disposition":"attachment; filename=approved.xlsx"})
    return context(db,org,f,view)
