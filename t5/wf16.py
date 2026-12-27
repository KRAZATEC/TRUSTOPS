"""Backend polling and bounded WF-01 transport. No queue state in the runner."""
import asyncio
import hashlib
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import logging
import os
import time
from uuid import UUID

import httpx
import jwt
import psycopg

import delivery


def retry_seconds(value):
    if not value:
        return None
    if value.isdecimal():
        return min(121,int(value)) if len(value)<10 else 121
    try:
        delta=parsedate_to_datetime(value)-datetime.now(timezone.utc)
        return min(121,max(0,int(delta.total_seconds()+0.999)))
    except (TypeError,ValueError,OverflowError):
        return None


async def send(client,url,headers,envelope):
    """HTTP success does not acknowledge an event. Only the acceptance transaction can."""
    if not url.startswith("https://"):
        raise ValueError("TLS required")
    encoded=json.dumps(envelope,separators=(",",":")).encode()
    if len(encoded)>4096:
        return "BAD_ENVELOPE",None
    try:
        async with asyncio.timeout(10):
            async with client.stream("POST",url,headers=headers,content=encoded,follow_redirects=False) as response:
                status=response.status_code
                if status in (401,403):
                    return "PERMISSION",None
                if status==429 or 500<=status<=599:
                    return ("RATE_LIMIT" if status==429 else "UPSTREAM_5XX",
                            retry_seconds(response.headers.get("retry-after")))
                if not 200<=status<300 or response.headers.get("content-encoding","identity")!="identity":
                    return "BAD_ENVELOPE",None
                total=0
                async for chunk in response.aiter_bytes():
                    total+=len(chunk)
                    if total>4096:
                        return "BAD_ENVELOPE",None
                return None,None
    except (httpx.HTTPError,TimeoutError):
        return "NETWORK",None


async def dispatch_once(client,url,tenant,dispatcher,receiver,signing_key):
    claim=await asyncio.to_thread(delivery.invoke,"dispatch",tenant,"dispatch",dispatcher,receiver)
    if not claim:
        return False
    envelope=claim["envelope"]
    now=int(time.time())
    credential=jwt.encode(dict(iss="trustops-dispatcher",aud=str(receiver),sub=str(dispatcher),
        iat=now,exp=now+25,operation="deliver.WF-01",org=str(tenant),claim=claim["claim"],
        event_id=envelope["event_id"],version_id=envelope["resource_id"],document_id=envelope["document_id"],
        envelope_hash=hashlib.sha256(json.dumps(envelope,sort_keys=True,separators=(",",":")).encode()).hexdigest()),
        signing_key,algorithm="RS256")
    headers={"Authorization":"Bearer "+credential,"Content-Type":"application/json","Accept-Encoding":"identity"}
    code,delay=await send(client,url,headers,envelope)
    if code:
        await asyncio.to_thread(delivery.invoke,"dispatch",tenant,"dispatch_error",
            UUID(envelope["event_id"]),UUID(claim["claim"]),dispatcher,code,delay)
    return True


async def poll(tenant,callback):
    while True:
        started=time.monotonic()
        try:
            await callback()
        except (psycopg.Error,OSError,ValueError,jwt.PyJWTError):
            logging.error("WF-16 POLL_FAILED org=%s",tenant)
        await asyncio.sleep(max(0,4-(time.monotonic()-started)))


async def main():
    tenants={UUID(t) for t in os.environ["DELIVERY_ORGS"].split(",")}
    tasks=[poll(t,lambda org=t: asyncio.to_thread(delivery.invoke,"reaper",org,"sweep")) for t in tenants]
    url=os.getenv("WF01_URL")
    async with httpx.AsyncClient(trust_env=False,timeout=10) as client:
        if url:
            if not url.startswith("https://"):
                raise ValueError("TLS required")
            ids=UUID(os.environ["DISPATCHER_ID"]),UUID(os.environ["WORKFLOW_ID"])
            signing_key=(delivery.ROOT/"dispatcher.pem").read_bytes()
            tasks.extend(poll(t,lambda org=t: dispatch_once(client,url,org,*ids,signing_key)) for t in tenants)
        await asyncio.gather(*tasks)


if __name__=="__main__":
    asyncio.run(main())
