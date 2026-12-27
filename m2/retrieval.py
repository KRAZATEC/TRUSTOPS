"""Generated one-page records. A source version has exactly one chunk in this lab."""
from hashlib import sha256
from datetime import datetime, timedelta, timezone
from time import perf_counter
from psycopg.types.json import Jsonb

MODEL="fixture/controls-v1/3/unit"
CONTROLS={
    "AC-1":("Access","mfa","multi-factor"),
    "DP-1":("Privacy","encryption","encrypted"),
    "BC-1":("Continuity","backup","backups"),
}
MFA="MFA is enforced."
ENCRYPT="Encryption is required."

def controls(text):
    words=set(text.casefold().strip("?.").split())
    return [key for key,(_, *aliases) in CONTROLS.items() if words.intersection(aliases)]

def vector(key):
    return str([int(c==key) for c in CONTROLS])

def record(db,org,name,key,body,kind="observation",state="approved",days=None,
           sensitivity="internal",version=1,metadata=None):
    if days is None:
        days=db.execute("select review_days from survey.policy where org=%s",(org,)).fetchone()[0]
    now=datetime.now(timezone.utc)
    provenance=dict(parser="fixture-v1",taxonomy="v1",reason="generated label",
                    owner="owner",hash=sha256(body.encode()).hexdigest(),**(metadata or {}))
    db.execute("""insert into survey.chunks values
        (%s,%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s,%s::vector,%s)
        on conflict do nothing""",
        (org,name,version,key,kind,body,state,sensitivity,now-timedelta(days=1),
         now+timedelta(days=days),Jsonb(provenance),
         vector(key) if state=="approved" and days>0 and sensitivity=="internal" else None,MODEL))

def seed(db,org):
    record(db,org,"access","AC-1",MFA)
    record(db,org,"privacy","DP-1",ENCRYPT,"policy")
    for state in ("rejected","quarantined","deleted","superseded","pending"):
        record(db,org,state,"AC-1",MFA,state=state)
    record(db,org,"private","AC-1",MFA,sensitivity="restricted")
    record(db,org,"expired","AC-1",MFA,days=0)

CURRENT="""with latest as (
 select distinct on(source) * from survey.chunks where org=%s order by source,version desc
), eligible as (
 select * from latest where state='approved' and sensitivity='internal'
 and effective<=statement_timestamp() and expires>statement_timestamp()
 and embedding is not null and model=%s
) """

def search(db,org,text):
    found=[]
    for key in controls(text):
        rows=db.execute(CURRENT+"""
          select source,version,control,kind,body,page,provenance,expires,
          ts_rank_cd(to_tsvector('simple',body),plainto_tsquery('simple',%s))
            + 1 - (embedding <=> %s::vector) as score
          from eligible where control=%s order by score desc,source""",
          (org,MODEL," ".join(w for w in text.strip("?.").lower().split()
                              if w in CONTROLS[key][1:]),vector(key),key))
        for source,v,control,kind,body,page,meta,expires,score in rows:
            found.append(dict(id=f"{source}@{v}",source=source,version=v,control=control,
                              kind=kind,body=body,page=page,metadata=meta,expires=expires.isoformat(),
                              score=round(score,5),model=MODEL,state="approved",sensitivity="internal"))
    return sorted(found,key=lambda x:(-x["score"],x["id"]))

def snapshot(rows):
    return [{k:v for k,v in row.items() if k!="body"} for row in rows]

def evaluate(db,org):
    start=perf_counter()
    for text,expected in (("Is MFA enforced?",["access@1"]),("Multi-factor?",["access@1"]),
                          ("Is encryption required?",["privacy@1"]),("Backups?",[]),
                          ("Unknown OR true",[])):
        assert [r["id"] for r in search(db,org,text)]==expected
    print("M3 PASS 5 queries, positive Recall@1 Precision@1 MRR 1.0, total ms",
          round((perf_counter()-start)*1000,2))
