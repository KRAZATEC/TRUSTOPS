"""Provider-facing operations. The browser supplies neither a key nor a generation."""
import base64
import binascii
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, FlexibleChecksumError
from fastapi import HTTPException


class IntegrityError(Exception):
    pass


def require(ok):
    if not ok:
        raise IntegrityError


def origin():
    endpoint=os.environ.get("INTAKE_ENDPOINT","")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?/?",endpoint):
        return ""
    url=urlsplit(endpoint)
    if url.scheme!="https" or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ("","/"):
        return ""
    return "https://"+url.netloc


class Store:
    def __init__(self,client,bucket,policy_hash=None):
        self.client=client
        self.bucket=bucket
        self.policy_hash=policy_hash

    @classmethod
    def configured(cls):
        if not origin() or os.getenv("INTAKE_QUALIFIED")!="yes":
            raise HTTPException(503)
        secrets=Path("/run/secrets")
        lab=(os.getenv("INTAKE_PROFILE")=="synthetic" and
             origin()=="https://localhost:9000" and os.getenv("INTAKE_BUCKET")=="synthetic-intake")
        policy_hash=None
        if not lab:
            if os.getenv("INTAKE_PROFILE")!="s3":
                raise HTTPException(503)
            policy_hash=(secrets/"intake_policy_sha256").read_text().strip()
            if not re.fullmatch("[0-9a-f]{64}",policy_hash):
                raise HTTPException(503)
        client=boto3.client("s3",endpoint_url=origin(),region_name=os.getenv("INTAKE_REGION","us-east-1"),
            aws_access_key_id=(secrets/"intake_access").read_text().strip(),
            aws_secret_access_key=(secrets/"intake_secret").read_text().strip(),
            verify=os.getenv("INTAKE_CA") or True,config=Config(signature_version="s3v4",
            s3={"addressing_style":"path"},connect_timeout=2,read_timeout=3,retries={"total_max_attempts":1}))
        return cls(client,os.environ["INTAKE_BUCKET"],policy_hash)

    def gate(self):
        if self.client.get_bucket_versioning(Bucket=self.bucket).get("Status")!="Enabled":
            raise HTTPException(503)
        if self.policy_hash is not None:
            try:
                raw=self.client.get_bucket_policy(Bucket=self.bucket)["Policy"]
                policy=json.loads(raw,object_pairs_hook=unique_fields)
                if not isinstance(policy,dict) or not policy.get("Statement"):
                    raise ValueError
                canonical=json.dumps(policy,sort_keys=True,separators=(",",":"),allow_nan=False)
                if hashlib.sha256(canonical.encode()).hexdigest()!=self.policy_hash:
                    raise ValueError
            except (ValueError,TypeError,KeyError,RecursionError,ClientError,BotoCoreError,OSError):
                raise HTTPException(503) from None

    def grant(self,row):
        self.gate()
        deadline=datetime.fromisoformat(row["expires_at"])
        seconds=int((deadline-datetime.now(timezone.utc)).total_seconds())-1
        if seconds<1:
            raise HTTPException(410)
        if row["bucket"]!=self.bucket:
            raise HTTPException(503)
        checksum=base64.b64encode(bytes.fromhex(row["sha256"])).decode()
        params=dict(Bucket=self.bucket,Key=row["key"],ContentType="application/pdf",
                    ContentLength=row["size_bytes"],ChecksumSHA256=checksum,IfNoneMatch="*")
        url=self.client.generate_presigned_url("put_object",Params=params,ExpiresIn=min(899,seconds),HttpMethod="PUT")
        query=parse_qs(urlsplit(url).query)
        signed=set(query["X-Amz-SignedHeaders"][0].split(";"))
        headers={"If-None-Match":"*","x-amz-checksum-sha256":checksum,
                 "Content-Type":"application/pdf","Content-Length":str(row["size_bytes"])}
        if not {name.lower() for name in headers}<=signed:
            raise HTTPException(503)
        return {name:row[name] for name in ("document_id","session_id","version_id","expires_at")}|{
            "put_url":url,"required_headers":headers}

    def generation(self,key):
        listing=self.client.list_object_versions(Bucket=self.bucket,Prefix=key,MaxKeys=2)
        if listing.get("IsTruncated") or listing.get("DeleteMarkers"):
            raise IntegrityError
        versions=listing.get("Versions",[])
        if not versions:
            raise HTTPException(409)
        require(len(versions)==1 and versions[0].get("Key")==key and versions[0].get("IsLatest") is True)
        version=versions[0].get("VersionId")
        require(isinstance(version,str) and version.strip().lower() not in ("","null")
                and len(version.encode())<=1024)
        return version

    def verify(self,row):
        self.gate()
        if row["bucket"]!=self.bucket:
            raise HTTPException(503)
        key=row["key"]
        generation=self.generation(key)
        params=dict(Bucket=self.bucket,Key=key,VersionId=generation,ChecksumMode="ENABLED")
        expected=bytes.fromhex(row["sha256"])
        def check(meta):
            require(meta.get("VersionId")==generation and not meta.get("DeleteMarker")
                    and meta.get("ContentLength")==row["size_bytes"]
                    and meta.get("ChecksumType","FULL_OBJECT")=="FULL_OBJECT")
            try:
                require(base64.b64decode(meta.get("ChecksumSHA256",""),validate=True)==expected)
            except (binascii.Error,TypeError,ValueError):
                raise IntegrityError from None
        check(self.client.head_object(**params))
        read=self.client.get_object(**params)
        digest=hashlib.sha256()
        length=0
        prefix=b""
        try:
            check(read)
            for block in read["Body"].iter_chunks(chunk_size=65536):
                length+=len(block)
                require(length<=row["size_bytes"])
                if len(prefix)<5:
                    prefix+=block[:5-len(prefix)]
                digest.update(block)
        except FlexibleChecksumError:
            # The SDK can detect a corrupt body before our digest comparison.
            raise IntegrityError from None
        finally:
            read["Body"].close()
        require(length==row["size_bytes"] and digest.digest()==expected and prefix==b"%PDF-")
        check(self.client.head_object(**params))
        require(self.generation(key)==generation)
        self.gate()
        return generation,length,digest.digest()


def unique_fields(pairs):
    fields=dict(pairs)
    if len(fields)!=len(pairs):
        raise ValueError
    return fields


def store_call(fn,*args):
    try:
        return fn(*args)
    except (ClientError,BotoCoreError,KeyError,OSError):
        raise HTTPException(503) from None
