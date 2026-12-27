# T7 · PDF extraction

[Qualification record](QUALIFICATION.md) · [Acceptance matrix](../docs/v0.5/08_ACCEPTANCE_MATRIX.md) · [Delivery](../t5/README.md) · [Intake](../t6/README.md)

## Reproduce the synthetic checks

From the repository root on Docker Desktop with Linux amd64 containers, run the checks in order. Allow time for the pinned MinIO source build and signature download. Keep the Docker VM free of other heavy builds during the scanner test.

    .\t7\Verify.ps1 -Realtime -RefreshSignatures -Workflows

Workflows runs the private WF-02 webhook on both digest-pinned n8n images. The test imports an isolated workflow copy with a temporary header credential and verifies the response projection for success, retry, failure and quarantine.

The comparison installs both exact wheel hashes, generates the same synthetic inputs for both and writes JSON measurements to t7/results. It fails on an unexpected classification, changed text or different fixture hash. The lifecycle check exercises the remaining database predicates for both versions. Delivery tests use real PostgreSQL with test service keys. The optional Realtime switch measures a full abandoned lease. Without it, the regression tests advance the test deadline.

RefreshSignatures forces a fresh updater build before the integration test. FreshClam needs network access and verifies the databases in its own stage. The isolated verification step runs without external networking. It uses a private MinIO instance, a disposable cluster, temporary keys and a preloaded ClamAV daemon. Missing or stale signatures must fail the scan. The test does not fall back to the controlled verdicts used for parser comparison.

## Processing flow

1. Apply Alembic revision 006_extraction through the shared T3 migration target. Provision the T5 service logins. The T7 delivery API signs an HTTPS GET for the exact bucket, key and generation returned by the scoped claim transaction. Credentials for this signer must have version-specific read permissions only. A grant lasts at most 60 seconds and ends before its lease. The worker checks the origin, generation, length and SHA-256.
2. The supervisor seals the input in a Linux memfd. It opens a read-only descriptor, streams and measures the scanner input, then measures the parser input again. The scanner uses a Unix socket, a 30-second deadline and a signature age limit of 24 hours. Its active version is checked on both sides of the scan. Only a clean result can proceed.
3. The unprivileged parser receives the sealed descriptor, a bounded output file and an empty environment. Imports are prepared before the document is read. A Linux seccomp allowlist blocks network access, opening files, execution and child processes. One CPU, 512 MiB address space, a 30-second supervisor deadline and a 16 MiB output ceiling apply. The parser has no writable scratch path. The supervisor container has a 100 MiB temporary filesystem. This implementation requires Linux x86-64.
4. FastAPI checks the worker and tenant, active lease, generation, attempt and fence. PostgreSQL atomically records the observations, page order, blank markers, chunk offsets, hashes, audit and receipt. No pages are published on NO_TEXT, quarantine or failure. A valid completion replay returns its receipt. T5 owns expiry, retries and operator replay.
5. WF-02 is an optional observer. Import [WF-02.json](WF-02.json) inactive and provision Header Auth X-WF02-Key for its private webhook. Run python observer.py in the workflow-runtime image with DELIVERY_URL, WF02_WEBHOOK, WORKFLOW_ID, WORKFLOW_ORG, EVENT_ID, JOB_ID and optionally WF02_CA. Mount workflow.pem and status_key under /run/workflow. The adapter reads a bound status and forwards only job ID, correlation ID, status, code and attempt. Terminal failures are marked for WF-16. The observer cannot claim, finish or retry jobs.

## Separate service configuration

The [Compose overlay](compose.yaml) describes the private processing services. It requires a provisioned T3 network, T5 credentials and qualified HTTPS storage. It has no host ports. Attach the storage endpoint to trustops-t7_work with the DNS name on its certificate. Keep PostgreSQL on trustops-t3_lab. The scanner has no network interface beyond loopback. The worker shares its Unix socket and has no database network or storage credentials.

- Supply WORKER_ID and WORKER_ORG as UUIDs for one scoped worker and tenant. Set READ_ORIGIN to an HTTPS origin without a path and READ_BUCKET to the private bucket. READ_REGION defaults to us-east-1.
- The external trustops-t7-delivery volume contains the T5 API secrets and public keys, the TLS key and cert for delivery, and read_access and read_secret. The external trustops-t7-worker volume contains only worker.pem and ca.pem for the worker and trusted HTTPS endpoints. Secrets must be readable by UID 10001. Keep signing keys separate from verification keys.
- Rebuild the scanner from the fresh stage when its snapshot changes. Wait for readiness before allowing claims. Use the processing profile only in the isolated lab. EXTRACTION_QUALIFIED defaults to no. A disabled signer rolls back claims. Do not enable customer intake or treat these checks as pilot approval.

The browser inspection, download and review experience belongs to T8. Physical purge and recovery drills remain T9 work.
