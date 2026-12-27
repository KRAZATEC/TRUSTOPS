"""Synthetic adapter contract. No network or live credentials."""
import asyncio
import hashlib
import os
from unittest.mock import Mock, patch
import api
from storage import Store, HTTPException

raw='{"Statement":[{"Effect":"Deny"}]}'
client=Mock()
client.get_bucket_versioning.return_value={"Status":"Enabled"}
store=Store(client,"fixture",hashlib.sha256(raw.encode()).hexdigest())
client.get_bucket_policy.return_value={"Policy":'{"Statement": [ { "Effect": "Deny" } ]}'}
store.gate()

def denied(fn):
    try:
        fn()
    except HTTPException as error:
        assert error.status_code==503
    else:
        raise AssertionError("unsafe state accepted")

for value in (None,"","null","{","{}",raw.replace("Deny","Allow"),
              '{"Statement":[],"Statement":[{"Effect":"Deny"}]}'):
    client.get_bucket_policy.return_value={"Policy":value}
    denied(lambda:store.grant({}))
    denied(lambda:store.verify({}))
client.get_bucket_policy.side_effect=OSError()
denied(store.gate)
client.get_bucket_policy.side_effect=None
client.get_bucket_policy.return_value={"Policy":raw}
for status in ("Suspended",None,""):
    client.get_bucket_versioning.return_value={"Status":status}
    denied(store.gate)

async def startup():
    async with api.lifespan(api.app):
        pass

with patch.dict(os.environ,INTAKE_QUALIFIED="yes"),patch.object(Store,"configured",return_value=store):
    denied(lambda:asyncio.run(startup()))
    client.get_bucket_versioning.return_value={"Status":"Enabled"}
    asyncio.run(startup())
    client.get_bucket_policy.return_value={}
    denied(lambda:asyncio.run(startup()))
print("Startup, versioning, grant and confirmation policy drift PASS")
