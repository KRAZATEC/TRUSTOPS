"""Run only in the disposable test image. Synthetic issuer and SMTP capture."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread, Barrier
from urllib.parse import urlparse,parse_qs
from uuid import uuid4
import hashlib
import os
import json
import subprocess
import time

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
import psycopg
import uvicorn

import auth
import api

admin=psycopg.connect(host="127.0.0.1",dbname="synthetic",user="postgres",
                       password=Path("/run/secrets/pg_password").read_text(),autocommit=True)
key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
public=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
public.update(kid="local",alg="RS256",use="sig")
tokens={}
mail={}
auth.provider=lambda endpoint,data=None: {"keys":[public]} if endpoint=="certs" else {"id_token":tokens[data["code"]]}
api.deliver=lambda email,token: mail.update({email:token})


def client():
    return TestClient(api.app,base_url=auth.ORIGIN,follow_redirects=False)


def login(user,invalid=""):
    c=client()
    response=c.get("/api/v1/auth/login")
    params=parse_qs(urlparse(response.headers["location"]).query)
    assert params["code_challenge_method"]==["S256"]
    assert "HttpOnly" in response.headers["set-cookie"] and "Secure" in response.headers["set-cookie"]
    flow=auth.pending[c.cookies.get(auth.FLOW)]
    assert auth.b64(hashlib.sha256(flow["verifier"].encode()).digest())==params["code_challenge"][0]
    now=int(time.time())
    claims=dict(iss=auth.ISSUER,sub=user,aud=auth.CLIENT,nonce=params["nonce"][0],email_verified=True,
                email=user+"@example.com",name=user.title(),exp=now+300,iat=now)
    if invalid in claims:
        claims[invalid]={"exp":now-1,"email_verified":False}.get(invalid,"wrong")
    code=str(uuid4())
    tokens[code]=jwt.encode(claims, "x"*48 if invalid=="algorithm" else
        rsa.generate_private_key(public_exponent=65537,key_size=2048) if invalid=="signature" else key,
        algorithm="HS256" if invalid=="algorithm" else "RS256",headers={"kid":"local"})
    args=dict(code=code,state="wrong" if invalid=="state" else params["state"][0])
    result=c.get("/api/v1/auth/callback",params=args)
    assert result.status_code==(401 if invalid else 303),(invalid,result.text)
    assert c.get("/api/v1/auth/callback",params=args).status_code==401
    if not invalid:
        assert result.headers["location"]=="/"
        c.headers.update({"origin":auth.ORIGIN,"x-csrf-token":c.get("/api/v1/auth/session").json()["csrf"]})
    return c


def call(c,path,body=None,status=200,method=None,key=None,org=None,headers=None):
    h={"Idempotency-Key":str(key or uuid4())}
    if org:
        h["X-Organization-ID"]=org
    h.update(headers or {})
    r=c.request(method or ("POST" if body is not None else "GET"),"/api/v1/"+path,json=body,headers=h)
    assert r.status_code==status,(path,r.status_code,r.text,status)
    assert r.headers["x-request-id"]
    if status>=400:
        assert r.json()["error"]["request_id"]==r.headers["x-request-id"]
    return r.json() if r.content else None


for invalid in ["iss","aud","signature","algorithm","exp","nonce","state","email_verified"]:
    login("invalid",invalid)
call(client(),"organizations",status=401)
temp=login("temp")
call(temp,"organizations",{},422)
call(temp,"auth/logout",{},403,headers={"origin":"https://other.invalid"})
call(temp,"auth/logout",{},403,headers={"x-csrf-token":"bad"})
call(temp,"auth/logout",{},204)
call(temp,"organizations",status=401)
for field in ("until","end"):
    temp=login("temp")
    auth.sessions[temp.cookies.get(auth.COOKIE)][field]=0
    call(temp,"organizations",status=401)
print("S1 login, PKCE, callback replay, invalid claims, CSRF, logout, idle and absolute expiry PASS")
users={}
orgs={}
members={}
roles=["owner","security_admin","reviewer","contributor","viewer"]
for label in ["b","a"]:
    for role in roles:
        name="shared" if (label,role) in [("a","contributor"),("b","viewer")] else label+role.replace("_","")
        if name not in users:
            users[name]=login(name)
        c=users[name]
        if role=="owner":
            owner=c
            body=dict(name="Atlas Labs" if label=="a" else "Beacon",slug=label,timezone="UTC")
            call(c,"organizations",body|{"extra":1},422)
            call(c,"organizations",body,400,headers={"Idempotency-Key":"bad"})
            k=uuid4()
            row=call(c,"organizations",body,201,key=k)
            assert call(c,"organizations",body,201,key=k)==row
            call(c,"organizations",body|{"name":"Conflict"},409,key=k)
            orgs[label]=t=row["organization_id"]
            path="organizations/"+t
        else:
            email=name+"@example.com"
            k=uuid4()
            invite=dict(email=email,role=role)
            receipt=call(owner,path+"/invitations",invite,201,key=k)
            assert set(receipt)=={"invitation_id","expires_at"}
            token=mail[email]
            assert call(owner,path+"/invitations",invite,201,key=k)==receipt and mail[email]==token
            call(owner,"invitations/accept",dict(token=token),404)
            if label=="b" and role=="viewer":
                call(owner,path+"/invitations",invite,201)
                call(c,"invitations/accept",dict(token=token),404)
                token=mail[email]
                admin.execute("update trust.invitations set created_at=created_at-interval '2 days',expires_at=expires_at-interval '2 days' where state='pending'")
                call(c,"invitations/accept",dict(token=token),404)
                call(owner,path+"/invitations",invite,201)
                token=mail[email]
            gate=Barrier(2)
            def redeem(_):
                gate.wait(timeout=5)
                return c.post("/api/v1/invitations/accept",json={"token":token},headers={"Idempotency-Key":str(uuid4())})
            with ThreadPoolExecutor(2) as executor:
                responses=sorted(executor.map(redeem,range(2)),key=lambda r:r.status_code)
            assert [r.status_code for r in responses]==[200,404]
            row=responses[0].json()
            call(c,"invitations/accept",dict(token=token),404)
        members[label,role]=(c,row["membership_id"])
print("S1 invitation expiry, replacement, wrong email, replay and 8 concurrent redemptions PASS")
for label,t in orgs.items():
    path="organizations/"+t
    other=orgs["b" if label=="a" else "a"]
    for role in roles:
        c,mid=members[label,role]
        assert call(c,path)["role"]==role
        call(c,path,status=400,org=other)
        allowed=role in roles[:2]
        roster=call(c,path+"/members",status=200 if allowed else 403)
        events=call(c,"audit-events",status=200 if allowed else 403,org=t)
        if allowed:
            assert len(roster["items"])==5 and len(events["items"])>=9
            page=call(c,path+"/members?limit=2")
            assert len(call(c,path+"/members?cursor="+page["next_cursor"])["items"])==3
        if role!="owner":
            call(c,path+"/invitations",dict(email="new@example.com",role="owner"),403)
            call(c,path+"/members/"+members[label,"owner"][1],dict(expected_revision=1,role="viewer"),403,"PATCH")
    owner=members[label,"owner"][0]
    call(owner,"organizations/"+other,status=404)
    call(owner,"audit-events",status=400)
    call(owner,"audit-events",status=404,org=other)
    call(owner,path+"/members/"+members["b" if label=="a" else "a","viewer"][1],
         dict(expected_revision=1,role="viewer"),404,"PATCH")
for label,role in [("a","contributor"),("b","viewer"),("a","contributor")]:
    assert call(users["shared"],"organizations/"+orgs[label])["role"]==role
print("S2 ten memberships, membership and audit permissions, paging, forged selectors, A-B-A PASS")

server=uvicorn.Server(uvicorn.Config(api.app,host="127.0.0.1",port=8443,access_log=False,
        ssl_keyfile="/run/secrets/key",ssl_certfile="/run/secrets/cert"))
thread=Thread(target=server.run,daemon=True)
thread.start()
for _ in range(100):
    if server.started:
        break
    time.sleep(.05)
assert server.started
if not os.getenv("API_ONLY"):
    subprocess.run(["node","browser.cjs"],input=json.dumps([users[u].cookies.get(auth.COOKIE)
    for u in ("aowner","shared")]),text=True,check=True,timeout=90)
server.should_exit=True
thread.join(5)
if not os.getenv("API_ONLY"):
    call(users["shared"],"organizations",status=401)
    users["shared"]=login("shared")
path="organizations/"+orgs["a"]
target=path+"/members/"+members["a","contributor"][1]
change=dict(status="removed",expected_revision=1)
call(users["asecurityadmin"],target,change,200,"PATCH")
call(users["asecurityadmin"],target,change,409,"PATCH")
call(users["shared"],path,status=404)
assert len(call(users["shared"],"organizations")["items"])==1
admin.execute("update trust.users set active=false where subject='shared'")
call(users["shared"],"organizations",status=401)
assert admin.execute("select count(*) from trust.memberships").fetchone()==(10,)
print("S1 disabled account, next-request revocation and stale revision PASS")
