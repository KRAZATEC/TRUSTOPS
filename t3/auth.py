"""Single-process synthetic OIDC session store. Restart invalidates all sessions."""
import base64
import hashlib
import os
import secrets
import time
from threading import Lock
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse, Response

ORIGIN = os.getenv("ORIGIN", "https://localhost:8443")
ISSUER = os.getenv("ISSUER", "http://localhost:8180/realms/synthetic")
BACKCHANNEL = os.getenv("BACKCHANNEL", "http://identity:8080/realms/synthetic")
CLIENT = "trustops-t3"
CALLBACK = ORIGIN + "/api/v1/auth/callback"
COOKIE = "__Host-trustops"
FLOW = "__Host-flow"
pending = {}
sessions = {}
lock = Lock()


def random():
    return secrets.token_urlsafe(32)


def b64(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def expire():
    now = time.time()
    for store in (pending, sessions):
        for key in list(store):
            if store[key]["until"] <= now:
                del store[key]


def login():
    flow, state, nonce, verifier = (random() for _ in range(4))
    with lock:
        expire()
        if len(pending) >= 512:
            raise HTTPException(429)
        pending[flow] = dict(state=state, nonce=nonce, verifier=verifier, until=time.time()+300)
    params = dict(client_id=CLIENT, response_type="code", redirect_uri=CALLBACK,
                  scope="openid profile email", state=state, nonce=nonce, prompt="login",
                  code_challenge_method="S256", code_challenge=b64(hashlib.sha256(verifier.encode()).digest()))
    response = RedirectResponse(ISSUER + "/protocol/openid-connect/auth?" + urlencode(params), 303)
    response.set_cookie(FLOW, flow, secure=True, httponly=True, samesite="lax", max_age=300)
    return response


def provider(endpoint, data=None):
    url = BACKCHANNEL + "/protocol/openid-connect/" + endpoint
    response = httpx.post(url, data=data, timeout=5) if data else httpx.get(url, timeout=5)
    if response.status_code >= 500:
        raise HTTPException(503)
    if response.status_code != 200:
        raise HTTPException(401)
    return response.json()


def exchange(request, code, state):
    with lock:
        expire()
        flow = pending.pop(request.cookies.get(FLOW), None)
    if not flow or not code or not secrets.compare_digest(flow["state"].encode(), state.encode()):
        raise HTTPException(401)
    try:
        token = provider("token", dict(grant_type="authorization_code", client_id=CLIENT,
                        redirect_uri=CALLBACK, code=code, code_verifier=flow["verifier"]))["id_token"]
        header = jwt.get_unverified_header(token)
        if header["alg"] != "RS256":
            raise HTTPException(401)
        key = next(k for k in provider("certs")["keys"] if k.get("kid") == header["kid"]
                   and k.get("use") == "sig" and k.get("alg") == "RS256" and k["kty"] == "RSA")
        claims = jwt.decode(token, jwt.PyJWK.from_dict(key).key, algorithms=["RS256"],
                            audience=CLIENT, issuer=ISSUER, options={"strict_aud": True,
                            "require": ["sub","exp","iat","iss","aud","nonce","email","email_verified"]})
        if (claims["nonce"] != flow["nonce"] or claims.get("azp", CLIENT) != CLIENT
                or claims["email_verified"] is not True or not claims["sub"] or not claims["email"]):
            raise HTTPException(401)
        return dict(issuer=ISSUER, subject=claims["sub"], verified_email=claims["email"].lower(),
                    display_name=claims.get("name") or claims.get("preferred_username") or "Member")
    except (jwt.PyJWTError, KeyError, ValueError, StopIteration, TypeError, AttributeError):
        raise HTTPException(401) from None


def issue(request, identity):
    sid, now = random(), time.time()
    with lock:
        expire()
        sessions.pop(request.cookies.get(COOKIE), None)
        sessions[sid] = dict(identity=identity, csrf=random(), until=now+1800, end=now+28800)
    response = RedirectResponse("/", 303)
    response.delete_cookie(FLOW, secure=True, httponly=True)
    response.set_cookie(COOKIE, sid, secure=True, httponly=True, samesite="lax", max_age=28800)
    return response


def session(request: Request):
    with lock:
        expire()
        current = sessions.get(request.cookies.get(COOKIE))
        if not current or current["end"] <= time.time():
            raise HTTPException(401)
        if request.method != "GET" and (request.headers.get("origin") != ORIGIN or
                not secrets.compare_digest(request.headers.get("x-csrf-token","").encode(), current["csrf"].encode())):
            raise HTTPException(403)
        current["until"] = min(current["end"], time.time()+1800)
        return current


def logout(request: Request):
    session(request)
    with lock:
        sessions.pop(request.cookies.get(COOKIE), None)
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, secure=True, httponly=True)
    return response
