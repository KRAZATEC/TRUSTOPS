"""Disposable T1 provider probes. Run only on the private Compose lab."""
import base64
import hashlib
import secrets
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

bucket = "synthetic-" + secrets.token_hex(6)
client = boto3.client(
    "s3", endpoint_url="http://storage:9000", region_name="us-east-1",
    aws_access_key_id="synthetic-storage-admin",
    aws_secret_access_key=Path("/run/secrets/minio_password").read_text().strip(),
    config=Config(signature_version="s3v4", retries={"max_attempts": 1}),
)
client.create_bucket(Bucket=bucket)
client.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
assert client.get_bucket_versioning(Bucket=bucket)["Status"] == "Enabled"
payload = b"synthetic T1 storage probe"
digest = base64.b64encode(hashlib.sha256(payload).digest()).decode()
params = dict(Bucket=bucket, Key="conditional", ChecksumSHA256=digest, IfNoneMatch="*")


def put_once(_):
    try:
        return client.put_object(**params, Body=payload)["VersionId"]
    except ClientError as error:
        assert error.response["ResponseMetadata"]["HTTPStatusCode"] in (409, 412)
        return None


with ThreadPoolExecutor(max_workers=2) as workers:
    versions = list(filter(None, workers.map(put_once, range(2))))
assert len(versions) == 1 and versions[0] != "null", versions
print("STOR-01 concurrent conditional creation passed")
try:
    client.put_object(**dict(params, Key="bad-checksum"), Body=b"altered")
except ClientError as error:
    assert error.response["ResponseMetadata"]["HTTPStatusCode"] == 400
else:
    raise AssertionError("checksum mismatch accepted")
exact = dict(Bucket=bucket, Key="conditional", VersionId=versions[0])
metadata = client.head_object(**exact, ChecksumMode="ENABLED")
assert metadata["ChecksumSHA256"] == digest and metadata["ContentLength"] == len(payload)
print("STOR-02 SHA-256 and length passed")
other = client.put_object(Bucket=bucket, Key="conditional", Body=b"second")["VersionId"]
client.put_object(Bucket=bucket, Key="other", Body=b"independent")
assert other != versions[0]
assert client.get_object(**exact)["Body"].read() == payload
print("STOR-03 generation binding passed")
client.delete_object(**exact)
assert client.get_object(Bucket=bucket, Key="conditional", VersionId=other)["Body"].read() == b"second"
assert client.get_object(Bucket=bucket, Key="other")["Body"].read() == b"independent"
assert all(v["VersionId"] != versions[0] for v in client.list_object_versions(Bucket=bucket)["Versions"])
print("STOR-04 exact version deletion passed")


def expect_denied(request):
    try:
        urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as error:
        if error.code == 400 and isinstance(request, urllib.request.Request):
            from xml.etree import ElementTree
            reason = ElementTree.fromstring(error.read()).findtext("Code")
            assert reason in ("UnsignedHeaders", "AccessDenied"), reason
        else:
            assert error.code == 403, error.code
    else:
        raise AssertionError("unexpected access")


expect_denied(f"http://storage:9000/{bucket}/other")
expect_denied(f"http://storage:9000/{bucket}/")
print("STOR-05 anonymous read/list denied")
url = client.generate_presigned_url("put_object", Params=dict(params, Key="expired"), ExpiresIn=2)
headers = {"If-None-Match": "*", "x-amz-checksum-sha256": digest}
valid_url = client.generate_presigned_url("put_object", Params=dict(params, Key="scoped"), ExpiresIn=60)
expect_denied(urllib.request.Request(valid_url, method="PUT", data=payload,
                                   headers={"x-amz-checksum-sha256": digest}))
expect_denied(urllib.request.Request(valid_url, headers=headers))
expect_denied(urllib.request.Request(valid_url, method="DELETE", headers=headers))
expect_denied(urllib.request.Request(valid_url.replace("/scoped?", "/different?"),
                                   method="PUT", data=payload, headers=headers))
request = urllib.request.Request(valid_url, method="PUT", data=payload, headers=headers)
with urllib.request.urlopen(request, timeout=10) as response:
    assert response.status == 200
try:
    urllib.request.urlopen(request, timeout=10)
except urllib.error.HTTPError as error:
    assert error.code == 412
else:
    raise AssertionError("overwrite allowed")
print("STOR-01 and STOR-05 signed PUT restrictions passed")
time.sleep(4)
expect_denied(urllib.request.Request(url, method="PUT", data=payload, headers={
    "If-None-Match": "*", "x-amz-checksum-sha256": digest,
}))
print("STOR-01 expired PUT denied")




