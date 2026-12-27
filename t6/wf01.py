"""WF-01 private ingress. Authentication and token exchange stay outside n8n."""
import asyncio
import json
import os
from pathlib import Path
from secrets import compare_digest
from threading import Lock
import time
from typing import Literal
from uuid import UUID,uuid5

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import httpx
import jwt
from pydantic import BaseModel,ConfigDict,ValidationError

app=FastAPI(openapi_url=None,docs_url=None,redoc_url=None,redirect_slashes=False)
ROOT=Path(os.getenv("WF01_CONFIG","/run/workflow"))


class Envelope(BaseModel):
    model_config=ConfigDict(extra="forbid")
    event_id: UUID
    event_type: Literal["document.uploaded.v1"]
    occurred_at: str
    organization_id: UUID
    resource_type: Literal["document_version"]
    resource_id: UUID
    document_id: UUID
    correlation_id: UUID
    workflow: Literal["WF-01"]
    workflow_version: Literal["1"]


def exact(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError
    return dict(pairs)


async def post(client,url,body,headers):
    if not url.startswith("https://"):
        raise ValueError
    async with client.stream("POST",url,json=body,headers=headers) as resp:
        if resp.status_code not in (200,201):
            resp.raise_for_status()
            raise ValueError
        if resp.headers.get("content-encoding","identity")!="identity":
            raise ValueError
        raw=bytearray()
        async for part in resp.aiter_bytes():
            if len(raw)+len(part)>4096:
                raise ValueError
            raw.extend(part)
        return json.loads(raw.decode(),object_pairs_hook=exact)


def credentials(request,event):
    token=request.headers.get("authorization","")
    if not token.startswith("Bearer ") or len(request.headers.getlist("authorization"))!=1:
        raise ValueError
    receiver=str(UUID(os.environ["WORKFLOW_ID"]))
    c=jwt.decode(token[7:],(ROOT/"dispatcher.pub").read_bytes(),algorithms=["RS256"],
        issuer="trustops-dispatcher",audience=receiver,options={"strict_aud":True,
          "require":["sub","org","iat","exp","claim","event_id","document_id","version_id","operation"]})
    if (not 0<c["exp"]-c["iat"]<=30 or c["operation"]!="deliver.WF-01"
        or c["sub"]!=os.environ["DISPATCHER_ID"] or c["org"]!=str(event.organization_id)
        or c["event_id"]!=str(event.event_id) or c["version_id"]!=str(event.resource_id)
        or c["document_id"]!=str(event.document_id)
        or c["envelope_hash"]!=fingerprint(event.model_dump(mode="json"))):
        raise ValueError
    UUID(c["claim"])
    return receiver,c


def fingerprint(body):
    import hashlib
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()


# Single private proxy process. This map contains only in-flight credentials.
# Losing it fails closed. The dispatcher recovers from PostgreSQL.
active={}
lock=Lock()


async def forward(client,event,receiver,claims):
    envelope=event.model_dump(mode="json")
    with lock:
        entry=active.setdefault(event.event_id,dict(claims=claims,refs=0,event=event,receipt=None))
        if entry["claims"]["claim"]!=claims["claim"] or entry["event"]!=event:
            return JSONResponse({},409)
        entry["refs"]+=1
    try:
        secret=(ROOT/"webhook_key").read_text().strip()
        if len(secret)<32:
            return JSONResponse({},503)
        result=await post(client,os.environ["WF01_WEBHOOK"],envelope,
            {"X-WF01-Key":secret,"Accept-Encoding":"identity"})
        if entry["receipt"] is None or result!=entry["receipt"]:
            return JSONResponse({},502)
        return result
    finally:
        with lock:
            entry["refs"]-=1
            if not entry["refs"]:
                del active[event.event_id]


@app.post("/internal/v1/jobs/document-processing")
async def exchange(request: Request):
    try:
        async with asyncio.timeout(8):
            keys=request.headers.getlist("x-wf01-callback")
            secret=(ROOT/"callback_key").read_text().strip()
            if (request.url.scheme!="https" or len(keys)!=1 or len(secret)<32
                    or not compare_digest(keys[0],secret)):
                return JSONResponse({},403)
            if request.headers.get("content-type","").split(";")[0]!="application/json":
                return JSONResponse({},415)
            body=bytearray()
            async for part in request.stream():
                if len(body)+len(part)>4096:
                    return JSONResponse({},413)
                body.extend(part)
            handoff=json.loads(body.decode(),object_pairs_hook=exact)
            with lock:
                entry=active.get(UUID(str(handoff["event_id"])))
            if not entry:
                return JSONResponse({},403)
            async with httpx.AsyncClient(timeout=6,trust_env=False,verify=os.getenv("WF01_CA") or True) as client:
                result=await accept(client,entry["event"],os.environ["WORKFLOW_ID"],entry["claims"],handoff)
            entry["receipt"]=result
            return result
    except httpx.HTTPStatusError as e:
        return JSONResponse({},e.response.status_code if e.response.status_code>=400 else 502)
    except (ValueError,KeyError,TypeError,RecursionError):
        return JSONResponse({},400)
    except (OSError,httpx.HTTPError,TimeoutError):
        return JSONResponse({},503)


async def accept(client,event,receiver,claims,handoff):
    envelope=event.model_dump(mode="json")
    if (not isinstance(handoff,dict) or set(handoff)!={"event_id","workflow","workflow_version","execution_id"}
        or any(handoff[k]!=envelope[k] for k in ("event_id","workflow","workflow_version"))):
        raise ValueError
    # Namespace native n8n execution IDs by event to get a canonical UUID.
    execution=handoff["execution_id"]
    if not isinstance(execution,str) or not execution.isascii() or not execution.isdigit() or len(execution)>32:
        raise ValueError
    handoff["execution_id"]=str(uuid5(event.event_id,"WF-01/"+execution))
    now=int(time.time())
    if claims["exp"]<=now:
        raise ValueError
    grant={k:claims[k] for k in ("org","event_id","claim","version_id","document_id","exp")}
    grant.update(iss="trustops-workflow",sub=receiver,aud="trustops-delivery",operation="accept",iat=now)
    signed=jwt.encode(grant,(ROOT/"workflow.pem").read_bytes(),algorithm="RS256")
    receipt=await post(client,os.environ["DELIVERY_URL"]+"/internal/v1/jobs/document-processing",
        handoff,{"Authorization":"Bearer "+signed,"Accept-Encoding":"identity",
                 "Idempotency-Key":str(uuid5(event.event_id,"document-processing"))})
    return {"job_id":str(UUID(receipt["job_id"]))}


@app.post("/internal/v1/wf-01")
async def receive(request: Request):
    try:
        async with asyncio.timeout(10):
            if request.url.scheme!="https" or request.headers.get("content-encoding","identity")!="identity":
                return JSONResponse({},403)
            if request.headers.get("content-type","").split(";")[0]!="application/json":
                return JSONResponse({},415)
            body=bytearray()
            async for part in request.stream():
                if len(body)+len(part)>4096:
                    return JSONResponse({},413)
                body.extend(part)
            raw=json.loads(body.decode(),object_pairs_hook=exact)
            event=Envelope.model_validate(raw)
            if event.model_dump(mode="json")!=raw:
                return JSONResponse({},400)
            try:
                receiver,claims=credentials(request,event)
            except (jwt.PyJWTError,ValueError,KeyError,TypeError):
                return JSONResponse({},403)
            async with httpx.AsyncClient(timeout=8,trust_env=False,verify=os.getenv("WF01_CA") or True) as client:
                return await forward(client,event,receiver,claims)
    except httpx.HTTPStatusError as e:
        status=e.response.status_code
        headers={}
        if status>=500 or status==429:
            value=e.response.headers.get("retry-after","")
            if value.isdecimal() and len(value)<10:
                headers["Retry-After"]=value
        return JSONResponse({},status if 400<=status<=599 else 502,headers=headers)
    except (ValueError,ValidationError,TypeError,RecursionError):
        return JSONResponse({},400)
    except (KeyError,OSError,httpx.HTTPError,TimeoutError):
        return JSONResponse({},503)
