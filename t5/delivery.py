"""Private T5 backend. No browser session or tenant role is accepted here."""
import asyncio
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4, uuid5

import jwt
import psycopg
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from starlette.exceptions import HTTPException as StarletteError

AUDIENCE = "trustops-delivery"
ROOT = Path(os.getenv("DELIVERY_CONFIG", "/run/delivery"))
ROLES = {"dispatch": "trust_dispatch", "worker": "trust_worker_backend",
         "operator": "trust_ops", "reaper": "trust_reaper"}
FAULTS = {400:"BAD_REQUEST", 401:"INVALID_IDENTITY", 403:"DENIED", 404:"NOT_FOUND",
          405:"METHOD", 409:"CONFLICT", 413:"LIMIT", 415:"MEDIA_TYPE", 422:"INVALID_RESULT",
          503:"UNAVAILABLE"}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
app.state.grant = None
app.state.approved_tools = None


def connect(role):
    return psycopg.connect(host=os.getenv("PGHOST","postgres"), dbname="synthetic",
        user=ROLES[role]+"_login", password=(ROOT/role).read_text().strip(),
        connect_timeout=2, options="-c timezone=UTC -c lock_timeout=2000")


def invoke(role, org, operation, *args, many=False, timeout=4000, transform=None):
    # Operation names and database credentials are selected by backend code.
    with connect(role) as db:
        db.execute("select set_config('trust.org',%s,true),set_config('statement_timeout',%s,true)",
                   (str(org),str(timeout)))
        params = (org, *args)
        rows = db.execute(f"select delivery.{operation}("+",".join(["%s"]*len(params))+")",params)
        value = [r[0] for r in rows] if many else rows.fetchone()[0]
        return transform(value) if transform and value else value


def identity(request, service, operation):
    header = request.headers.get("authorization","")
    if not header.startswith("Bearer ") or len(request.headers.getlist("authorization"))!=1:
        raise HTTPException(401)
    try:
        claims = jwt.decode(header[7:], (ROOT/(service+".pub")).read_bytes(), algorithms=["RS256"],
            audience=AUDIENCE, issuer="trustops-"+service,
            options={"strict_aud":True, "require":["sub","iat","exp","aud","iss","operation","org"]})
        if not 0 < claims["exp"]-claims["iat"] <= 120:
            raise HTTPException(401)
        claims["org"],claims["sub"] = UUID(claims["org"]),UUID(claims["sub"])
    except (jwt.PyJWTError,ValueError,TypeError,AttributeError):
        raise HTTPException(401) from None
    scope=getattr(app.state,"worker_scope",None)
    if service=="worker" and scope and scope!=(claims["sub"],claims["org"]):
        raise HTTPException(403)
    if claims["operation"]!=operation or (service=="operator" and
            (not isinstance(claims.get("amr"),list) or "mfa" not in claims["amr"])):
        raise HTTPException(403)
    return claims


def bound(claims, **expected):
    if any(claims.get(name)!=str(value) for name,value in expected.items()):
        raise HTTPException(403)


def key(request):
    try:
        if len(request.headers.getlist("idempotency-key"))!=1:
            raise ValueError
        return UUID(request.headers["idempotency-key"])
    except ValueError:
        raise HTTPException(400) from None


def error(req,status):
    code=FAULTS.get(status,"UNAVAILABLE")
    logging.warning("delivery %s request_id=%s",code,req.state.rid)
    return JSONResponse({"error":{"code":code,"message":"Request could not be processed",
                                  "request_id":req.state.rid}},status_code=status)


@app.exception_handler(StarletteError)
async def denied(req,exc):
    return error(req,exc.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(req,exc):
    return error(req,422)


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result or v is None:
            raise ValueError
        result[k]=v
    return result


@app.middleware("http")
async def limits(req,call_next):
    req.state.rid=str(uuid4())
    action=req.url.path.rsplit("/",1)[-1]
    size,cap,seconds={"claim":(2048,8192,5),"complete":(16<<20,4096,20),
        "fail":(8192,4096,5),"document-processing":(4096,4096,10)}.get(action,(4096,4096,5))
    if req.method=="GET":
        size,cap=0,65536
    try:
        async with asyncio.timeout(seconds):
            if req.url.scheme!="https":
                raise HTTPException(403)
            if req.headers.get("content-encoding","identity")!="identity":
                raise HTTPException(415)
            body=bytearray()
            async for block in req.stream():
                if len(body)+len(block)>size:
                    raise HTTPException(413)
                body.extend(block)
            if req.method=="POST":
                if req.headers.get("content-type","").split(";")[0]!="application/json":
                    raise HTTPException(415)
                req.state.body=json.loads(body.decode("utf8"),object_pairs_hook=unique)
            resp=await call_next(req)
            if int(resp.headers.get("content-length",0))>cap:
                raise HTTPException(503)
    except HTTPException as exc:
        resp=error(req,exc.status_code)
    except ValidationError:
        resp=error(req,422)
    except (ValueError,RecursionError):
        resp=error(req,400)
    except psycopg.errors.InsufficientPrivilege:
        resp=error(req,404)
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.UniqueViolation):
        resp=error(req,409)
    except (psycopg.errors.CheckViolation,psycopg.DataError):
        resp=error(req,422)
    except Exception:
        resp=error(req,503)
    resp.headers.update({"X-Request-ID":req.state.rid,"Cache-Control":"no-store"})
    return resp


class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def canonical(cls,data):
        if isinstance(data,dict):
            for name,field in cls.model_fields.items():
                if field.annotation is UUID and name in data and str(UUID(str(data[name])))!=data[name]:
                    raise ValueError
        return data


class Acceptance(Strict):
    event_id: UUID
    workflow: Literal["WF-01"]
    workflow_version: Literal["1"]
    execution_id: UUID


class Claim(Strict):
    job_type: Literal["document-processing"]


class Binding(Strict):
    lease_id: UUID
    organization_id: UUID
    version_id: UUID
    attempt: int=Field(gt=0,strict=True)
    fence: int=Field(gt=0,strict=True)
    generation: str=Field(min_length=1,max_length=1024)


class FailureCode(Binding):
    stage: Literal["read","scan","parse","publish"]
    code: Literal["STORAGE_UNAVAILABLE","SCANNER_UNAVAILABLE","PARSER_TIMEOUT","MALWARE","ACTIVE_CONTENT",
                  "DIGEST_MISMATCH","INVALID_PDF","ENCRYPTED","RESOURCE_LIMIT","RESULT_LIMIT","INVALID_RESULT"]


class Measurement(Strict):
    sha256: str=Field(pattern="^[0-9a-f]{64}$")
    size_bytes: int=Field(gt=0,strict=True)


Tool = Annotated[str, Field(pattern="^[ -~]{1,128}$")]


class Scan(Measurement):
    engine: Tool
    engine_version: Tool
    signature_version: Tool
    verdict: Literal["clean"]


class FailedScan(Scan):
    verdict: Literal["clean","infected"]


class Extraction(Measurement):
    parser: Tool
    parser_version: Tool
    page_count: int=Field(ge=1,le=100,strict=True)


class Failure(FailureCode):
    scan: FailedScan|None=None
    extraction: Extraction|None=None


class Page(Strict):
    page_number: int=Field(ge=1,le=100,strict=True)
    text: str=Field(max_length=100000)


class Complete(Binding):
    scan: Scan
    extraction: Extraction
    pages: list[Page]=Field(min_length=1,max_length=100)


class Retry(Strict):
    expected_revision: int=Field(gt=0,strict=True)
    reason: Literal["dependency_restored","capacity_restored","timeout_resolved"]


def acceptance_key(event):
    return uuid5(event,"document-processing")


@app.post("/internal/v1/jobs/document-processing")
def accept(request: Request):
    c=identity(request,"workflow","accept")
    body=Acceptance.model_validate(request.state.body)
    bound(c,event_id=body.event_id)
    if key(request)!=acceptance_key(body.event_id):
        raise HTTPException(409)
    data=invoke("dispatch",c["org"],"accept",c["sub"],body.event_id,UUID(c["claim"]),
                UUID(c["version_id"]),UUID(c["document_id"]),body.execution_id,key(request))
    return JSONResponse(data,status_code=200 if data.pop("replay") else 201)


@app.get("/internal/v1/jobs/{job}")
def status(request: Request,job: UUID):
    c=identity(request,"workflow","status")
    bound(c,job_id=job)
    data=invoke("dispatch",c["org"],"status",c["sub"],UUID(c["event_id"]),job)
    if not data:
        raise HTTPException(404)
    return data


@app.post("/internal/v1/jobs/claim")
def claim(request: Request):
    c=identity(request,"worker","claim")
    Claim.model_validate(request.state.body)
    def attach(row):
        # A local signer must bind the exact version and never outlive deadline.
        if not app.state.grant:
            raise HTTPException(503)
        grant=app.state.grant(c["sub"],row.copy())
        row.pop("bucket",None)
        row.pop("object_key",None)
        if not grant or len(JSONResponse(dict(row,read_grant=grant)).body)>8192:
            raise HTTPException(503)
        return dict(row,read_grant=grant)
    value=invoke("worker",c["org"],"claim_bound",c["sub"],key(request),transform=attach)
    return value if value else Response(status_code=204)


@app.post("/internal/v1/{kind}/{target}/retry",status_code=202)
def retry(request: Request,kind: Literal["jobs","outbox"],target: UUID):
    c=identity(request,"operator","retry."+kind)
    body=Retry.model_validate(request.state.body)
    bound(c,target=target,revision=body.expected_revision,remediation=body.reason)
    return {"id":invoke("operator",c["org"],"retry",c["sub"],kind,target,body.expected_revision,
                        body.reason,key(request))}


@app.post("/internal/v1/jobs/{job}/{operation}")
def finish(request: Request,job: UUID,operation: Literal["fail","complete"]):
    c=identity(request,"worker",operation)
    body=(Complete if operation=="complete" else Failure).model_validate(request.state.body)
    if c["org"]!=body.organization_id or len(body.generation.encode())>1024:
        raise HTTPException(403)
    bound(c,job_id=job,lease_id=body.lease_id,version_id=body.version_id,
          attempt=body.attempt,fence=body.fence)
    if isinstance(body,Complete):
        if (len(body.pages)!=body.extraction.page_count or sum(len(p.text) for p in body.pages)>2000000
                or any(i!=p.page_number or "\x00" in p.text for i,p in enumerate(body.pages,1))):
            raise HTTPException(422)
        if (body.scan.engine,body.scan.engine_version,body.extraction.parser,
                body.extraction.parser_version)!=app.state.approved_tools:
            raise HTTPException(422)
    else:
        if any(getattr(body,k) is None for k in body.model_fields_set):
            raise HTTPException(422)
        if getattr(app.state,"worker_scope",None):
            allowed={
                "read":{"STORAGE_UNAVAILABLE","DIGEST_MISMATCH","INVALID_PDF","RESOURCE_LIMIT"},
                "scan":{"SCANNER_UNAVAILABLE","MALWARE","DIGEST_MISMATCH"},
                "parse":{"PARSER_TIMEOUT","ACTIVE_CONTENT","INVALID_PDF","ENCRYPTED",
                         "RESOURCE_LIMIT","RESULT_LIMIT","INVALID_RESULT","DIGEST_MISMATCH"},
                "publish":{"INVALID_RESULT","RESULT_LIMIT","DIGEST_MISMATCH"}}
            if (body.code not in allowed[body.stage] or
                    (body.stage in ("parse","publish") or body.code=="MALWARE") and not body.scan or
                    body.stage=="read" and body.scan or body.stage!="publish" and body.extraction):
                raise HTTPException(422)
        tools=app.state.approved_tools
        if body.scan and (not tools or (body.scan.engine,body.scan.engine_version)!=tools[:2]
                or (body.scan.verdict=="infected")!=(body.code=="MALWARE") and body.code!="DIGEST_MISMATCH"):
            raise HTTPException(422)
        if body.extraction and (not body.scan or body.scan.verdict!="clean" or
                (body.extraction.parser,body.extraction.parser_version)!=tools[2:]):
            raise HTTPException(422)
    payload=body.model_dump(exclude=set(Binding.model_fields),exclude_none=True)
    return invoke("worker",c["org"],"finish",job,c["sub"],body.lease_id,body.version_id,
                  body.attempt,body.fence,body.generation,key(request),Jsonb(payload),
                  timeout=16000 if operation=="complete" else 4000)


@app.get("/internal/v1/{kind}")
def diagnostics(request: Request,kind: Literal["jobs","outbox","alerts"],state: str|None=None,
                cursor: UUID=UUID(int=0),limit: int=Query(25,ge=1,le=100)):
    c=identity(request,"operator","view."+kind)
    rows=invoke("operator",c["org"],"diagnostics",kind,state,cursor,limit+1,many=True)
    return dict(items=rows[:limit],next_cursor=rows[limit-1]["id"] if len(rows)>limit else None)
