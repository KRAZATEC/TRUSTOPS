# T5 · Delivery foundation

[Milestone](../docs/v0.5/06_MILESTONE_1.md) · [Recovery policy](../docs/v0.5/04_TRUSTOPS_AUTOMATION.md) · [Test evidence](QUALIFICATION.md)

Revision `004_delivery` follows T4 in the [shared migration build](../t3/Dockerfile). This is a synthetic backend. No n8n release, storage policy or PDF parser has been selected.

## Reproduce from the workspace root

The fast suite runs with `./t5/Verify.ps1` or the first command below. The second repeats it with real elapsed time for the abandoned dispatch and job. Both use temporary PostgreSQL data and service keys in a network-isolated BuildKit step.

    docker build --target delivery-check --no-cache-filter delivery-check --progress=plain --output=type=cacheonly -f t3/Dockerfile .
    docker build --build-arg T5_REALTIME=1 --target delivery-check --no-cache-filter delivery-check --progress=plain --output=type=cacheonly -f t3/Dockerfile .

The migration test upgrades, reverses only 004 and upgrades again. Downgrade destroys delivery history and is appropriate only for the disposable lab. Install 004 before confirming test versions. It does not enqueue pre-migration records or assume that old files are still safe.

## Transaction boundaries

1. The confirmation history trigger adds one pending event with the original correlation ID. A rollback removes both. Supersession cancels open work and invalidates the previous lease in the same transaction as the pointer change.
2. The dispatcher takes one due event with SKIP LOCKED, commits its 30-second assignment, then sends the bounded envelope with a short-lived credential in a header. HTTP success alone leaves it dispatching. Only an authenticated acceptance creates the job, records the workflow receipt and changes the event to accepted. Losing the acknowledgement cannot reset an accepted event.
3. Claim serialization is per tenant. Two slots are available, including running jobs awaiting expiry cleanup. Each new assignment increments the attempt and fence. Reusing a claim key can only return that worker’s still-live assignment. A missing grant signer aborts the database transaction. The operator cannot manufacture a worker lease.
4. Completion and failure match the tenant, worker, version, job, lease, attempt, fence, generation and revision. Publication, final attempt receipt, evidence state, audit and job outcome commit together. A late failure cannot reverse success. An identical authorized completion replay can recover the original receipt after supersession without restoring access.
5. WF-16 separates event and job budgets. Attempts 1–3 use 5, 15 and 45 seconds plus 0–3 seconds of jitter. A longer Retry-After through 120 seconds wins. A larger delay pauses the event for intervention. A resume preserves attempts already consumed. Only exhausted transient work can receive a fresh four-attempt cycle. Permanent errors and quarantine require corrected input.

## Private runtime

Build the standalone HTTPS service with `docker build --target delivery-runtime -f t3/Dockerfile -t trustops-delivery .`. It listens on 9443 inside the container. Keep it separate from the public workspace API. The `migrate` target includes [provision.py](provision.py). After Alembic upgrade, run it once as the lab migrator with PGHOST, the existing /run/secrets/pg_password and DELIVERY_CONFIG pointing at an isolated credential volume. It creates four backend logins. Do not mount that volume in a worker, workflow service or browser-facing container.

The default config path is /run/delivery. The API needs the TLS cert and key files named cert and key, the dispatch, worker and operator database secrets and workflow.pub, worker.pub and operator.pub RSA verification keys. Use separate signing authorities. The reaper uses the reaper secret. The dispatch runner needs dispatch and dispatcher.pem. Use read-only mounts scoped to the process and UID 10001. No signing key is included here.

Run `python wf16.py` in the delivery image with DELIVERY_ORGS set to a comma-separated list of permitted organization UUIDs. It starts an independent sweep per tenant on a four-second cadence. Set WF01_URL, DISPATCHER_ID and WORKFLOW_ID only for a configured private HTTPS workflow receiver. Without a URL, only lease recovery runs. The dispatcher signs a 25-second assignment for the configured receiver. WF-01 must authenticate that assignment and obtain an operation-bound backend credential with the same assignment fields. Do not forward the dispatcher credential as a backend token.

### Authentication

All service calls require HTTPS and an RS256 bearer token. Each token has the exact audience trustops-delivery, issuer trustops-workflow, trustops-worker or trustops-operator as appropriate, UUID sub and org, iat, exp, and a single operation. Maximum lifetime is 120 seconds. The issuer must independently authorize the tenant, purpose and bindings before signing. Operator credentials require MFA in amr. No workspace cookie or membership role grants operator access.

| Route under /internal/v1 | Operation and additional signed binding |
|---|---|
| POST /jobs/document-processing | accept with event_id, claim, document_id and version_id. Body contains event_id, workflow WF-01, workflow_version 1 as a string and execution_id UUID. Use UUIDv5 of event ID and document-processing for Idempotency-Key. |
| GET /jobs/{id} | status with event_id and job_id |
| POST /jobs/claim | claim with job_type document-processing in the body |
| POST /jobs/{id}/complete or /fail | complete or fail with job_id, lease_id, version_id, attempt and fence as signed strings. Body follows B3. The T5 failure subset accepts binding, stage and code. |
| GET /jobs, /outbox or /alerts | view.jobs, view.outbox or view.alerts. Optional state, cursor and limit from 1 to 100. |
| POST /jobs/{id}/retry or /outbox/{id}/retry | retry.jobs or retry.outbox with target, revision as string, and remediation matching the submitted reason |

POSTs require a UUID Idempotency-Key. Send distinct keys for claims, completions and failure reports. Retry identical requests with the same key after a lost response. Use a new claim key for new work. See [the synthetic client](test_delivery.py) for request examples.

## Operator procedure

The [terminal view](ops.py) prompts privately for an operator token. It never places credentials in command arguments. Use a trusted service CA. Examples from the delivery image follow.

    python ops.py https://delivery:9443/internal/v1 alerts --ca /run/delivery/ca.pem
    python ops.py https://delivery:9443/internal/v1 jobs --state failed --ca /run/delivery/ca.pem
    python ops.py https://delivery:9443/internal/v1 outbox --state dead_letter --ca /run/delivery/ca.pem

Check correlation, tenant grant, current revision, failure code and attempt count. After remediation, obtain a new target-bound MFA token. Submit the same command with `--retry UUID --revision N --reason dependency_restored` for the jobs or outbox row. The other permitted reasons are capacity_restored and timeout_resolved. The CLI displays a request UUID before submitting. Reuse it with --key after an ambiguous response. A conflict requires rereading the row. A permanent or superseded item cannot be replayed.

[WF-16.json](WF-16.json) is an inactive notification subworkflow for terminal journal rows. It validates IDs, attempt and safe codes, selects the security or operations channel and discards every other field. Use the alert ID for downstream deduplication. The durable operator feed is available independently. No external notifications are enabled. The candidate-specific trigger and destination must be qualified before activation.

## Integration limits

T6 owns storage verification and the real WF-01 receiver. T7 must install a local, exact-generation grant signer via app.state.grant and the qualified scanner/parser tuple via app.state.approved_tools. Both default to disabled. Add partial failure observations, stage timing and full result corpus qualification there. The verifier only injects synthetic grant and engine fixtures. Configure ingress limits and infrastructure TLS before service deployment. No persistent service is started by these tests.
