import base64
import json
import time
import asyncio
import intake
import review
import storage
import hashlib
import logging
import os
import smtplib
from contextlib import asynccontextmanager, contextmanager
from email.message import EmailMessage
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import httpx
import psycopg
from psycopg.rows import dict_row
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

import auth

@asynccontextmanager
async def lifespan(application):
    if os.getenv("INTAKE_QUALIFIED")=="yes":
        provider=storage.store_call(storage.Store.configured)
        await asyncio.to_thread(storage.store_call,provider.gate)
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None,lifespan=lifespan)
api = APIRouter(prefix="/api/v1")
api.add_api_route("/auth/login", auth.login, methods=["GET"])
api.add_api_route("/auth/logout", auth.logout, methods=["POST"])
admins = ("owner", "security_admin")
errors = {400: "Malformed request", 401: "Sign in again", 403: "Action not permitted",
          404: "Resource unavailable", 405: "Method not allowed", 409: "Request conflict",
          410: "Upload expired", 413: "Request too large", 415: "Expected JSON", 422: "Check the submitted fields",
          429: "Too many requests", 503: "Service unavailable", 500: "Unexpected error"}


def failure(request, status, code=None):
    message = errors.get(status, "Request failed")
    logging.warning("workspace status=%s request_id=%s", status, request.state.rid)
    return JSONResponse({"error": {"code": code or message.upper().replace(" ", "_"),
                         "message": message, "request_id": str(request.state.rid)}}, status)


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return failure(request, exc.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    malformed={"json_invalid"}
    if request.url.path.startswith("/api/v1/documents/"):
        malformed.add("extra_forbidden")
    return failure(request,400 if any(e["type"] in malformed for e in exc.errors()) else 422)


def unique_fields(pairs):
    fields=dict(pairs)
    if len(fields)!=len(pairs):
        raise ValueError
    return fields


async def intake_body(request,call_next):
    confirm=request.url.path.endswith("/confirm-upload")
    if request.headers.get("content-encoding","identity")!="identity":
        return failure(request,415)
    async with asyncio.timeout(30):
        request.state.deadline=time.monotonic()+29
        data=bytearray()
        async for block in request.stream():
            if len(data)+len(block)>(4096 if confirm else 16384):
                return failure(request,413)
            data.extend(block)
        try:
            json.loads(data.decode("utf8"),object_pairs_hook=unique_fields)
        except (ValueError,RecursionError):
            return failure(request,400)
        request._body=bytes(data)
        response=await call_next(request)
        if confirm and int(response.headers.get("content-length","0"))>4096:
            return failure(request,503)
        return response


@app.middleware("http")
async def boundary(request, call_next):
    request.state.rid = uuid4()
    try:
        if len(request.headers.getlist("x-organization-id")) > 1:
            response = failure(request, 400)
        elif request.method in ("PATCH","POST") and not request.url.path.endswith("/auth/logout"):
            if request.headers.get("content-type","").split(";")[0] != "application/json":
                response = failure(request, 415)
            elif request.url.path.startswith("/api/v1/documents/"):
                response = await intake_body(request,call_next)
            elif len(await request.body()) > 16384:
                response = failure(request, 413)
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
    except psycopg.errors.ProgramLimitExceeded:
        response = failure(request,429)
    except (psycopg.errors.InvalidParameterValue, psycopg.errors.UniqueViolation):
        response = failure(request, 409)
    except psycopg.errors.InsufficientPrivilege:
        response = failure(request, 404)
    except (psycopg.Error, httpx.HTTPError, OSError):
        response = failure(request, 503)
    except Exception:
        response = failure(request, 500)
    response.headers.update({"X-Request-ID": str(request.state.rid), "Cache-Control": "no-store",
        "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
    if storage.origin():
        response.headers["Content-Security-Policy"]+="; connect-src 'self' "+storage.origin()
    return response


def parse_id(value):
    try:
        return UUID(value or "")
    except ValueError:
        raise HTTPException(400) from None


@contextmanager
def database(identity, login=False):
    with psycopg.connect(host=os.getenv("PGHOST","postgres"), dbname="synthetic",
            user="workspace_login", password=Path("/run/secrets/api_password").read_text().strip(),
            connect_timeout=4, row_factory=dict_row) as db:
        for field, value in identity.items():
            db.execute("select set_config(%s,%s,true)", ("trust."+field,value))
        if login:
            db.execute("select trust.identify()")
        elif not db.execute("select trust.active_identity() as ok").fetchone()["ok"]:
            raise HTTPException(401)
        yield db


@contextmanager
def scope(request, org=None, manage=False):
    session = auth.session(request)
    selector = request.headers.get("x-organization-id")
    if selector is not None and parse_id(selector) != org:
        raise HTTPException(400)
    with database(session["identity"]) as db:
        profile = None
        if org:
            profile = db.execute("select * from trust.workspaces() where id=%s", (org,)).fetchone()
            if not profile:
                raise HTTPException(404)
            db.execute("select set_config('trust.org',%s,true)", (str(org),))
            if manage and profile["role"] not in admins:
                raise HTTPException(403)
        yield db, profile


@api.get("/auth/callback")
def callback(request: Request, code: str="", state: str=""):
    identity = auth.exchange(request,code,state)
    with database(identity, login=True):
        pass
    return auth.issue(request,identity)


@api.get("/auth/session")
def current(request: Request):
    session = auth.session(request)
    with database(session["identity"]):
        return dict(display_name=session["identity"]["display_name"], csrf=session["csrf"])


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Role = Literal["owner","security_admin","reviewer","contributor","viewer"]


class Organization(Body):
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(pattern="^[a-z0-9-]{1,64}$")
    timezone: str = Field(min_length=1, max_length=64)


class Invitation(Body):
    email: EmailStr
    role: Role


class Redemption(Body):
    token: str = Field(pattern="^[A-Za-z0-9_-]{43}$")


class Change(Body):
    expected_revision: int = Field(gt=0, strict=True, le=9223372036854775807)
    role: Role | None = None
    status: Literal["active","suspended","removed"] | None = None

    @model_validator(mode="after")
    def single_change(self):
        if (self.role is None) == (self.status is None):
            raise ValueError("one change required")
        return self


def mutate(db, request, op, **fields):
    if len(request.headers.getlist("idempotency-key")) != 1:
        raise HTTPException(400)
    params = dict(op=op,k=parse_id(request.headers["idempotency-key"]),
                  correlation_id=request.state.rid, **fields)
    bindings = ",".join(name+"=>%s" for name in params)
    return db.execute(f"select * from trust.mutate({bindings})",tuple(params.values())).fetchone()


def page(db, sql, args, cursor, limit):
    after = UUID(int=0)
    if cursor:
        try:
            after = UUID(bytes=base64.urlsafe_b64decode(cursor+"=="))
        except (ValueError,TypeError):
            raise HTTPException(400) from None
    rows = db.execute(f"select * from ({sql}) p where id>%s order by id limit %s",
                      (*args, after, limit+1)).fetchall()
    return dict(items=rows[:limit], next_cursor=auth.b64(rows[limit-1]["id"].bytes) if len(rows)>limit else None)


@api.get("/organizations")
def organizations(request: Request, cursor: str="", limit: int=Query(25,ge=1,le=100)):
    with scope(request) as (db,_):
        return page(db,"select * from trust.workspaces()",(),cursor,limit)


@api.get("/organizations/{org}")
def workspace(request: Request, org: UUID):
    with scope(request,org) as (_,profile):
        return profile


@api.post("/organizations",status_code=201)
def create(request: Request, body: Organization):
    with scope(request) as (db,_):
        if not db.execute("select 1 from pg_timezone_names where name=%s",(body.timezone,)).fetchone():
            raise HTTPException(422)
        row = mutate(db,request,"create",org_name=body.name,org_slug=body.slug,zone=body.timezone)
        return dict(organization_id=row["organization_id"],membership_id=row["result_id"])


@api.get("/organizations/{org}/members")
def members(request: Request, org: UUID, cursor: str="", limit: int=Query(25,ge=1,le=100)):
    with scope(request,org,True) as (db,_):
        return page(db,"select * from trust.roster(%s)",(org,),cursor,limit)


@api.patch("/organizations/{org}/members/{member}")
def change(request: Request, org: UUID, member: UUID, body: Change):
    with scope(request,org,True) as (db,profile):
        old = db.execute("select role,state from trust.memberships where org=%s and id=%s",(org,member)).fetchone()
        if not old:
            raise HTTPException(404)
        if profile["role"]=="security_admin" and (old["role"] in admins or body.role in admins):
            raise HTTPException(403)
        row = mutate(db,request,"change",tenant=org,target_id=member,expected=body.expected_revision,
                     new_role=body.role,new_state=body.status)
        return dict(membership_id=member,revision=row["revision"],role=body.role or old["role"],
                    status=body.status or old["state"])


def deliver(address,token):
    message = EmailMessage()
    message["From"] = "workspace@example.invalid"
    message["To"] = address
    message["Subject"] = "Your TrustOps workspace invitation"
    message.set_content("Sign in with this email at "+auth.ORIGIN+
                        " and select Join workspace. Your single-use code expires in 24 hours.\n\n"+token)
    with smtplib.SMTP(os.getenv("SMTP_HOST","mail"),1025,timeout=5) as smtp:
        smtp.send_message(message)


@api.post("/organizations/{org}/invitations",status_code=201)
def invite(request: Request, org: UUID, body: Invitation):
    token = auth.random()
    digest = hashlib.sha256(token.encode()).digest()
    with scope(request,org,True) as (db,profile):
        if profile["role"]=="security_admin" and body.role in admins:
            raise HTTPException(403)
        row = mutate(db,request,"invite",tenant=org,new_role=body.role,address=str(body.email),token_digest=digest)
        receipt = db.execute("select * from trust.invite_receipt(%s,%s,%s)",
                             (org,row["result_id"],digest)).fetchone()
        if receipt["fresh"]:
            deliver(str(body.email),token)
        return dict(invitation_id=row["result_id"],expires_at=receipt["expires_at"])


@api.post("/invitations/accept")
def accept(request: Request, body: Redemption):
    with scope(request) as (db,_):
        row = mutate(db,request,"accept",token_digest=hashlib.sha256(body.token.encode()).digest())
        return dict(organization_id=row["organization_id"],membership_id=row["result_id"])


@api.get("/audit-events")
def audit(request: Request, target: UUID | None=None, cursor: str="", limit: int=Query(25,ge=1,le=100)):
    org = parse_id(request.headers.get("x-organization-id"))
    with scope(request,org,True) as (db,_):
        return page(db,review.AUDIT+(" where target=%s or version_id=%s" if target else ""),
                    (org,org,target,target) if target else (org,org),cursor,limit)


intake.install(api,scope,parse_id,page)
review.install(api,scope,parse_id,page)
app.include_router(api)
app.mount("/", StaticFiles(directory="dist",html=True), name="ui")
