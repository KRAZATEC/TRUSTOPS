"""T6 workspace routes. Storage I/O never holds a PostgreSQL transaction."""
from datetime import date
import os
from pathlib import Path
import time
from typing import Literal
from uuid import UUID, uuid5

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
import psycopg

import auth
from storage import Store, IntegrityError, store_call


class File(BaseModel):
    model_config=ConfigDict(extra="forbid")
    filename: str=Field(min_length=5,max_length=512,pattern=r"(?i)^[^/\\\x00-\x1f]+\.pdf$")
    content_type: Literal["application/pdf"]
    size_bytes: int=Field(strict=True,gt=0,le=10485760)
    sha256: str=Field(pattern="^[0-9a-f]{64}$")
    effective_on: date
    review_due: date|None=None
    expires_on: date|None=None

    @model_validator(mode="after")
    def dates(self):
        if any(d and d<=self.effective_on for d in (self.review_due,self.expires_on)):
            raise ValueError
        return self


class Upload(File):
    title: str=Field(min_length=1,max_length=512)
    category: str=Field(min_length=1,max_length=128)
    owner_id: UUID
    sensitivity: Literal["confidential","restricted"]


class Replacement(File):
    expected_current_version_id: UUID


class Confirmation(BaseModel):
    model_config=ConfigDict(extra="forbid")
    session_id: UUID
    version_id: UUID
    expected_current_version_id: UUID|None=None
    acknowledge_immediate_invalidation: bool|None=Field(default=None,strict=True)


def transaction(request,t,fn,*args,transform=None):
    session=auth.session(request)
    remaining=getattr(request.state,"deadline",time.monotonic()+15)-time.monotonic()
    if remaining<1:
        raise HTTPException(503)
    with psycopg.connect(host=os.getenv("PGHOST","postgres"),dbname="synthetic",user="intake_login",
            password=Path("/run/secrets/intake_password").read_text().strip(),connect_timeout=3,
            options="-c timezone=UTC -c lock_timeout=3000") as db:
        for name,value in session["identity"].items():
            db.execute("select set_config(%s,%s,true)",("trust."+name,value))
        db.execute("select set_config('trust.org',%s,true),set_config('statement_timeout',%s,true)",
                   (str(t),str(min(8000,int(remaining*1000)))))
        params=(t,*args)
        row=db.execute(f"select intake.{fn}("+",".join(["%s"]*len(params))+")",params).fetchone()[0]
        if time.monotonic()>=getattr(request.state,"deadline",float("inf")):
            raise HTTPException(503)
        return transform(row) if transform else row


def install(router,scope,parse_id,page):
    def tenant(request):
        return parse_id(request.headers.get("x-organization-id"))

    def key(request):
        if len(request.headers.getlist("idempotency-key"))!=1:
            raise HTTPException(400)
        return parse_id(request.headers["idempotency-key"])

    @router.get("/documents")
    def documents(request: Request,cursor: str="",limit: int=Query(25,ge=1,le=100)):
        with scope(request,tenant(request)) as (db,_):
            return page(db,"""select d.id,d.title,d.category,d.sensitivity,d.current_version,
                v.number,s.processing,s.review,s.revision from evidence.documents d
                join evidence.versions v on v.org=d.org and v.id=d.current_version
                join evidence.version_state s on s.org=d.org and s.id=d.current_version""",(),cursor,limit)

    def reserve(request,body,doc=None):
        t,k=tenant(request),key(request)
        with scope(request,t) as (db,profile):
            if profile["role"]=="viewer" or (doc and profile["role"] not in ("owner","security_admin")):
                raise HTTPException(403)
            if doc:
                meta=db.execute("""select title,category,owner_id,sensitivity,current_version
                     from evidence.documents where org=%s and id=%s""",(t,doc)).fetchone()
                if not meta:
                    raise HTTPException(404)
                prior=body.expected_current_version_id
                if prior!=meta["current_version"]:
                    raise HTTPException(409)
            else:
                meta=body.model_dump()
                prior=None
                if profile["role"]=="contributor" and body.sensitivity=="restricted":
                    raise HTTPException(403)
                if not body.title.strip() or not body.category.strip():
                    raise HTTPException(422)
        store=store_call(Store.configured)
        store_call(store.gate)
        sid=uuid5(profile["membership_id"],f"reserve/{doc}/{k}")
        row=transaction(request,t,"reserve",sid,request.state.rid,doc,prior,meta["owner_id"],
            meta["title"],meta["category"],meta["sensitivity"],store.bucket,body.filename,body.size_bytes,
            bytes.fromhex(body.sha256),body.effective_on,body.review_due,body.expires_on)
        return store_call(store.grant,row)

    @router.post("/documents/upload-sessions",status_code=201)
    def create(request: Request,body: Upload):
        return reserve(request,body)

    @router.post("/documents/{doc}/versions",status_code=201)
    def replace(request: Request,doc: UUID,body: Replacement):
        return reserve(request,body,doc)

    @router.post("/documents/{doc}/confirm-upload",status_code=202)
    def confirm(request: Request,doc: UUID,body: Confirmation):
        t,k=tenant(request),key(request)
        with scope(request,t) as (_,profile):
            if profile["role"]=="viewer":
                raise HTTPException(403)
        prior=body.expected_current_version_id
        if prior is None and len(body.model_fields_set)>2:
            raise HTTPException(400)
        args=(doc,body.session_id,body.version_id,prior,body.acknowledge_immediate_invalidation is True)
        row=transaction(request,t,"binding",*args)
        measured=(None,None,None)
        if row["status"]=="reserved" and not row["expired"]:
            store=store_call(Store.configured)
            try:
                measured=store_call(store.verify,row)
            except IntegrityError:
                # Null measurements make T4 isolate the session under its lock.
                pass
        receipt=transaction(request,t,"confirm",*args,k,request.state.rid,*measured)
        if receipt["status"]!="confirmed":
            raise HTTPException({"expired":410,"quarantined":422}.get(receipt["status"],409))
        return receipt
