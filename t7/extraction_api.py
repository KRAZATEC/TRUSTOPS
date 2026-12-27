"""T5 private backend with a lease-limited version-specific GET signer."""
from datetime import datetime,timezone
import os
from pathlib import Path
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError
from fastapi import HTTPException

import delivery

app=delivery.app


def configure(client,bucket,worker,tenant):
    def sign(who,row):
        if who!=worker or UUID(row["organization_id"])!=tenant:
            raise HTTPException(403)
        expires=int((datetime.fromisoformat(row["deadline"])-datetime.now(timezone.utc)).total_seconds())-1
        if (expires<1 or bucket!=row["bucket"] or not row["generation"].strip()
                or row["generation"].strip().lower()=="null"):
            raise HTTPException(503)
        try:
            return client.generate_presigned_url("get_object",HttpMethod="GET",ExpiresIn=min(60,expires),
                Params={"Bucket":bucket,"Key":row["object_key"],"VersionId":row["generation"]})
        except BotoCoreError:
            raise HTTPException(503) from None
    app.state.worker_scope=(worker,tenant)
    app.state.grant=sign
    app.state.approved_tools=("ClamAV","1.5.5","pypdf","7.4.2")


if os.getenv("EXTRACTION_QUALIFIED")=="yes":
    origin=os.environ["READ_ORIGIN"]
    if not origin.startswith("https://"):
        raise ValueError("TLS required")
    s3=boto3.client("s3",endpoint_url=origin,region_name=os.getenv("READ_REGION","us-east-1"),
        aws_access_key_id=(delivery.ROOT/"read_access").read_text().strip(),
        aws_secret_access_key=(delivery.ROOT/"read_secret").read_text().strip(),
        config=Config(signature_version="s3v4",s3={"addressing_style":"path"}))
    configure(s3,os.environ["READ_BUCKET"],UUID(os.environ["WORKER_ID"]),UUID(os.environ["WORKER_ORG"]))
