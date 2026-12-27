# TRUSTOPS · T1 synthetic lab

The founder authorised a T1-only exception on 26 December 2026 against v0.5. The supplied GPT-6 review conditionally recommended T1 only. T0 remains open. T2 and later work require separate authorisation. Independent human security review remains mandatory before pilot deployment.

Run from the t1 directory in PowerShell 7. Initialise with ./Initialize.ps1 once. Run docker compose config --quiet and docker compose up -d --wait for PostgreSQL and captured mail. Additional services use profiles. Start only one heavy candidate at a time using docker compose up -d followed by its service name. The lab has no published ports. Use synthetic data only. Run docker compose down between clean demonstrations. This lab stores disposable data. Signature updates run separately via docker compose run --rm updater.

## Recheck the lab

After initialisation, run these PowerShell commands from this directory.

    docker compose up -d --wait postgres mail identity
    ./Verify.ps1

The readiness script checks the internal network, probes PostgreSQL and pgvector in a rolled-back transaction, waits up to 15 minutes for realm discovery, and checks captured mail readiness. Start each candidate with docker compose up -d n8n2 or docker compose up -d n8n3. Stop one before starting the other. Build the exact MinIO source with docker compose build storage. The storage service uses disposable memory-backed data. Keep all services confined to synthetic data. See [qualification evidence](QUALIFICATION.md).

The scanner runs once per input after checking the daily database timestamp. Run docker compose run --rm updater before scanning, then pipe synthetic text to docker compose run -T --rm --no-deps scanner. Treat every nonzero result as blocked.

The provider probe uses an isolated Python test container with a read-only SDK volume. On this host the probe volume holds boto3 1.40.70 and botocore 1.40.76. Recreate the probe dependencies if needed with docker compose run --rm updater to initialise the update network, then run the following commands from the workspace root. The Python image ID is specific to this local host.

    docker run --rm --network trustops-t1_update --mount type=volume,src=trustops-t1-probe,dst=/probe sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc python -m pip install --no-cache-dir --target=/probe boto3==1.40.70 botocore==1.40.76
    docker compose -f t1/compose.yaml up -d --no-build storage
    docker run --rm --network trustops-t1_lab --read-only --cap-drop ALL --mount type=volume,src=trustops-t1-probe,dst=/probe,readonly --mount "type=bind,src=$PWD/t1/storage_probe.py,dst=/storage_probe.py,readonly" --mount "type=bind,src=$PWD/t1/private/minio_password,dst=/run/secrets/minio_password,readonly" -e PYTHONPATH=/probe sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc python -B /storage_probe.py
    docker compose -f t1/compose.yaml stop storage
