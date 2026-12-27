"""Synthetic V6 transport boundaries using the deployed request middleware."""
import asyncio
import time
import httpx
from starlette.requests import Request
from starlette.responses import Response
import api
import delivery
import wf01


def request(action,size,slow=False):
    async def receive():
        if slow:
            await asyncio.sleep(40)
        return {"type":"http.request","body":b"{}"+b" "*(size-2) if size>=2 else b"x"*size}
    path="/api/v1/documents/doc/" if action=="confirm-upload" else "/internal/v1/"
    return Request({"type":"http","scheme":"https","path":path+action,"query_string":b"",
        "headers":[(b"content-type",b"application/json"),(b"host",b"lab.invalid")],
        "method":"GET" if action=="status" else "POST"},receive)


async def check(action,cap,maximum,seconds):
    middleware=api.boundary if action=="confirm-upload" else delivery.limits
    async def ok(req):
        return Response(b"x"*maximum)
    async def oversized(req):
        return Response(b"x"*(maximum+1))
    async def delayed(req):
        await asyncio.sleep(seconds+3)
        return Response()
    assert (await middleware(request(action,cap),ok)).status_code==200
    assert (await middleware(request(action,cap+1),ok)).status_code==413
    assert (await middleware(request(action,cap),oversized)).status_code==503
    start=time.monotonic()
    result=await middleware(request(action,cap),delayed)
    elapsed=time.monotonic()-start
    assert result.status_code==503 and seconds-.1<=elapsed<seconds+3
    print("T9 V6",action,cap,maximum,round(elapsed,2),"PASS")


async def webhook():
    for size,status in [(4096,400),(4097,413)]:
        assert (await wf01.receive(request("wf-01",size))).status_code==status
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req:
                httpx.Response(200,content=b"{}"+b" "*(size-2)))) as client:
            try:
                assert await wf01.post(client,"https://lab.invalid",{}, {})=={} and size==4096
            except ValueError:
                assert size==4097
    assert (await wf01.receive(request("wf-01",4096,True))).status_code==503
    print("T9 V6 webhook request, response, delayed input PASS")


async def run():
    cases=[("confirm-upload",4096,4096,30),("document-processing",4096,4096,10),
           ("claim",2048,8192,5),("complete",16<<20,4096,20),("fail",8192,4096,5),
           ("retry",4096,4096,5),("status",0,65536,5)]
    await asyncio.gather(webhook(),*(check(*case) for case in cases))

asyncio.run(run())
