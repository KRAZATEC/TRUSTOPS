"""Evidence review. All source coordinates stay inside the private signer."""
from datetime import datetime,timezone
import os
import base64
from pathlib import Path
from typing import Literal
from uuid import UUID,uuid5
from urllib.parse import urlsplit,parse_qs

import boto3
from botocore.config import Config
from fastapi import HTTPException,Query,Request
from pydantic import BaseModel,ConfigDict,Field
import auth
import intake
import storage

REVIEWERS=("owner","security_admin","reviewer")

AUDIT="""select * from (
 select id,actor,action,target_type,target,result,occurred_at,correlation,
        null::text service,null::uuid version_id,null::uuid event_id,null::uuid job_id,null::int attempt
 from trust.audit
 union all select * from review.audit(%s)
 union all select * from review.delivery_audit(%s)
) events"""

SUMMARY="""select v.id,v.document_id,v.number,v.predecessor,v.uploader,v.confirmed_at,v.effective_on,
 coalesce(v.review_due,(v.confirmed_at at time zone 'UTC')::date+90) review_due,v.expires_on,
 s.processing,s.scan,s.extraction,s.review,s.revision,s.code,s.page_count,s.superseded_by,
 s.id item_id,d.current_version,d.title,d.category,d.sensitivity,d.owner_id,
 evidence.readable(v.org,v.id) readable, review.summary(v.org,v.id) provenance,
 case when r.id is not null then jsonb_build_object('decision_id',r.id,'state',r.outcome,
 'reviewer',r.reviewer,'decided_at',r.decided_at) end decision
 from evidence.documents d join evidence.versions v on v.org=d.org and v.document_id=d.id
 join evidence.version_state s on s.org=v.org and s.id=v.id
 left join evidence.decisions r on r.org=v.org and r.version_id=v.id
 where d.org=%s and d.id=%s"""


class Decision(BaseModel):
    model_config=ConfigDict(extra="forbid")
    version_id: UUID
    item_id: UUID
    expected_revision: int=Field(strict=True,gt=0,le=9223372036854775807)
    outcome: Literal["approved","rejected"]
    reason: str=Field(min_length=1,max_length=2000)


class Download(BaseModel):
    model_config=ConfigDict(extra="forbid")


def signer():
    endpoint=storage.origin()
    if not endpoint or os.getenv("INTAKE_QUALIFIED")!="yes":
        raise HTTPException(503)
    root=Path("/run/secrets")
    client=boto3.client("s3",endpoint_url=endpoint,region_name=os.getenv("INTAKE_REGION","us-east-1"),
        aws_access_key_id=(root/"download_access").read_text().strip(),
        aws_secret_access_key=(root/"download_secret").read_text().strip(),
        config=Config(signature_version="s3v4",s3={"addressing_style":"path"}))
    return client


def sign(client,row):
    expiry=datetime.fromisoformat(row["expires_at"])
    if row["bucket"]!=os.environ["INTAKE_BUCKET"] or row["generation"].strip().lower() in ("","null"):
        raise HTTPException(503)
    # The SDK reads its own clock. Recalculate once if signing crossed a second.
    for _ in range(2):
        now=datetime.now(timezone.utc).replace(microsecond=0)
        seconds=min(60,int((expiry-now).total_seconds()))
        if seconds<=0:
            raise HTTPException(410)
        url=client.generate_presigned_url("get_object",HttpMethod="GET",ExpiresIn=seconds,
            Params={"Bucket":row["bucket"],"Key":row["key"],"VersionId":row["generation"],
                    "ResponseContentDisposition":'attachment; filename="evidence.pdf"',
                    "ResponseCacheControl":"private, no-store"})
        query=parse_qs(urlsplit(url).query)
        if query.get("versionId")!=[row["generation"]] or query.get("X-Amz-Expires")!=[str(seconds)]:
            raise HTTPException(503)
        if query.get("X-Amz-Date")==[now.strftime("%Y%m%dT%H%M%SZ")]:
            return {"get_url":url,"expires_at":expiry}
    raise HTTPException(503)


def install(router,scope,parse_id,page):
    def tenant(request):
        return parse_id(request.headers.get("x-organization-id"))

    def key(request):
        if len(request.headers.getlist("idempotency-key"))!=1:
            raise HTTPException(400)
        return parse_id(request.headers["idempotency-key"])

    def version(db,t,doc,v):
        row=db.execute(SUMMARY+" and v.id=%s",(t,doc,v)).fetchone()
        if not row:
            raise HTTPException(404)
        return row

    @router.get("/documents/{doc}")
    def document(request:Request,doc:UUID,cursor:str="",limit:int=Query(25,ge=1,le=100)):
        t=tenant(request)
        with scope(request,t) as (db,_):
            current=db.execute(SUMMARY+" and d.current_version=v.id",(t,doc)).fetchone()
            if not current:
                raise HTTPException(404)
            history=page(db,SUMMARY,(t,doc),cursor,limit)
            return dict(id=doc,current=current,**history)

    @router.get("/documents/{doc}/versions/{v}")
    def detail(request:Request,doc:UUID,v:UUID,cursor:str="",limit:int=Query(25,ge=1,le=100),
               page_number:int|None=Query(None,ge=1,le=100)):
        t=tenant(request)
        with scope(request,t) as (db,profile):
            row=version(db,t,doc,v)
            row["can_review"]=(row["readable"] and row["review"]=="pending" and
                profile["role"] in REVIEWERS and profile["membership_id"]!=row["uploader"])
            if row["code"]=="NO_TEXT":
                row["guidance"]="Ask an owner or security admin to replace this file with a searchable PDF."
            if not row["readable"]:
                return row
            row["pages"]=db.execute("""select page_number,blank,encode(digest,'hex') sha256
                from evidence.pages where org=%s and version_id=%s order by page_number""",(t,v)).fetchall()
            if page_number and page_number>row["page_count"]:
                raise HTTPException(404)
            after=-1
            if cursor:
                try:
                    token=base64.b64decode(cursor+"="*(-len(cursor)%4),altchars=b"-_",validate=True)
                    if len(token)!=19 or token[:16]!=v.bytes or token[16]!=(page_number or 0):
                        raise ValueError
                    after=int.from_bytes(token[17:],"big")
                except ValueError:
                    raise HTTPException(400) from None
            chunks=db.execute("""select id,item_id,page_number,chunk_index,start_offset,end_offset,
                body as text,encode(digest,'hex') sha256 from evidence.chunks
                where org=%s and version_id=%s and chunk_index>%s and (%s::int is null or page_number=%s)
                order by chunk_index limit %s""",(t,v,after,page_number,page_number,limit+1)).fetchall()
            row["chunks"]=chunks[:limit]
            row["next_cursor"]=auth.b64(v.bytes+bytes([page_number or 0])+
                chunks[limit-1]["chunk_index"].to_bytes(2,"big")) if len(chunks)>limit else None
            return row

    @router.post("/documents/{doc}/review",status_code=201)
    def decide(request:Request,doc:UUID,body:Decision):
        t,k=tenant(request),key(request)
        with scope(request,t) as (db,profile):
            row=version(db,t,doc,body.version_id)
            if row["item_id"]!=body.item_id:
                raise HTTPException(404)
            if profile["role"] not in REVIEWERS or row["uploader"]==profile["membership_id"]:
                raise HTTPException(403)
            if not body.reason.strip() or "\x00" in body.reason:
                raise HTTPException(422)
            decision=uuid5(profile["membership_id"],f"review/{doc}/{k}")
            if not row["readable"] and (not row["decision"] or row["decision"]["decision_id"]!=str(decision)):
                raise HTTPException(409)
            db.execute("select evidence.decide(%s,%s,%s,%s,%s,%s,%s)",
                (t,body.version_id,body.expected_revision,decision,body.outcome,body.reason,request.state.rid))
            return db.execute("""select id decision_id,outcome as state,decided_at from evidence.decisions
                               where org=%s and id=%s""",(t,decision)).fetchone()

    @router.post("/documents/{doc}/versions/{v}/download")
    def download(request:Request,doc:UUID,v:UUID,body:Download):
        t,k=tenant(request),key(request)
        with scope(request,t) as (db,_):
            if not version(db,t,doc,v)["readable"]:
                raise HTTPException(403)
        client=storage.store_call(signer)
        return intake.transaction(request,t,"download",doc,v,k,request.state.rid,
            transform=lambda row:storage.store_call(sign,client,row))
