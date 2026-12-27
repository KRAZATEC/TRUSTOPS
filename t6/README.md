# T6 · Evidence intake

This extends the T3 workspace, T4 evidence model and T5 delivery service. It is a synthetic lab. T0 and T1 decisions remain open. Keep real documents out of this environment. The T3 default configuration leaves storage grants disabled.

## Verification

When intake is enabled, the API checks storage at startup. Only the synthetic fixture uses `INTAKE_PROFILE=synthetic`, bucket `synthetic-intake` and endpoint `https://localhost:9000` together. All other enabled configurations require `INTAKE_PROFILE=s3` and a read-only `/run/secrets/intake_policy_sha256` containing the lowercase SHA-256 of the independently reviewed policy. Canonicalize the approved JSON with Python `json.dumps(policy, sort_keys=True, separators=(",",":"), allow_nan=False).encode()`. Never seed the expected value from an unreviewed live bucket. The runtime needs read access to policy and versioning status. Reject runtime administrative permissions during qualification.

The check detects changed content, including array reordering. It cannot prove IAM effects, validate the original approval, monitor between requests or latch a drift incident. STOR-09 and STOR-10 remain open. Disabled workspaces have no startup dependency on storage.

Run from the repository root in PowerShell with Docker Desktop running Linux containers. The first build needs network access for pinned dependencies. Verification runs in BuildKit with external networking disabled. Each check uses an empty database or isolated workflow directory and temporary credentials.

```powershell
.\t6\Verify.ps1 -Fast
.\t6\Verify.ps1
.\t6\Verify.ps1 -Provider -Candidates
```

- Fast checks use a storage double and advance the abandoned dispatch deadline in the test database.
- The default adds Chromium, a synthetic TLS PUT endpoint and a real 30-second claim expiry.
- Provider builds the T1 source pin locally as trustops-t6-minio and replaces the storage double with a fresh versioned bucket. The test uses disposable admin credentials only inside the network-isolated check. Allow time for the Go build.
- Candidates runs the same WF-01 import and webhook exercise on each digest separately. The isolated copy uses a test ID, a loopback callback recorder and disposable credential references. The 3.7.6 instance initializes its active encryption key on first boot. The 2.50.20 instance imports credentials offline to avoid a SQLite lock. No workflow runtime is selected by this command.

Run the suites sequentially as the script does. An overlapping n8n startup and provider run produced a 503 during the concurrent acceptance check on the local Docker VM. The tests keep the application timeouts in place.

See [qualification](QUALIFICATION.md) for observed results and open gates.

## Workspace and storage

Build the runtime and migrate targets of [the shared Dockerfile](../t3/Dockerfile). The synthetic initializer supplies a separate intake password. Migration 005 adds a private, forced-RLS receipt table. The intake login can execute scoped functions and has no direct table access. The workspace still uses the T3 session, CSRF header and organization selector. Every mutation requires a UUID Idempotency-Key.

In Evidence, select Upload PDF, fill out the document metadata and dates, then choose a searchable PDF up to 10 MiB. The browser computes SHA-256 locally. It sends metadata to POST /api/v1/documents/upload-sessions and the file directly to the returned HTTPS PUT URL. The browser sets the signed Content-Length from the file. The final POST to /api/v1/documents/{doc}/confirm-upload carries only session_id and version_id for initial uploads. A 202 receipt means the version is pending processing. It makes no claim about malware or extraction.

Owners and security admins can use Replace PDF. POST /api/v1/documents/{doc}/versions binds the expected current version. Confirmation additionally requires expected_current_version_id and acknowledge_immediate_invalidation set to true. The transaction checks the live role, actor, reservation and current pointer again. A replacement immediately supersedes the predecessor. An unsuccessful extraction cannot restore it.

Storage requires INTAKE_ENDPOINT (an HTTPS origin), INTAKE_BUCKET, optional INTAKE_REGION and INTAKE_CA, and read-only files /run/secrets/intake_access and /run/secrets/intake_secret. Use a dedicated private bucket, versioning, provider-enforced conditional writes, full checksums, restricted version listing and pinned reads. Permit CORS PUT from the workspace origin only with the signed headers. Never log signed URLs. INTAKE_QUALIFIED=yes is an explicit operator assertion that the storage policy has passed qualification. The runtime also checks versioning. Keep the assertion unset outside isolated tests while T1 remains open.

An absent object yields 409. Retry temporary dependency failures with the same confirmation key. A confirmed session returns the original receipt subject to current access. Expired reservations lose quota and cannot be confirmed. Quarantined objects remain isolated. This service has no delete permission. Physical orphan reconciliation and deletion require the separate retention procedure.

## Private WF-01 handoff

Build workflow-runtime from the shared Dockerfile. Use one private proxy process named workflow, with TLS on 9444, and route the T5 dispatcher to /internal/v1/wf-01. Configure DISPATCHER_ID, WORKFLOW_ID, WF01_WEBHOOK (the private production webhook URL), DELIVERY_URL (T5 HTTPS origin) and optionally WF01_CA. Mount cert, key, dispatcher.pub, workflow.pem, webhook_key and callback_key under /run/workflow. Use distinct random keys of at least 32 bytes. T5 must trust the matching workflow public key.

Import [WF-01](WF-01.json) inactive. Configure separate Header Auth credentials for the webhook (X-WF01-Key) and processing callback (X-WF01-Callback). Trust the proxy certificate and restrict egress to the private proxy. Do not persist execution bodies or export credentials.

The proxy checks the signed envelope before forwarding its allowlisted fields. The workflow validates them and posts only event ID, workflow, workflow version and execution ID. The proxy binds that callback to a live in-flight assignment, signs a short-lived acceptance request and derives the idempotency key from event ID and purpose. Credentials stay outside the event body. Restarting the proxy drops in-flight credentials. Only a committed T5 acceptance acknowledges an event. A lost reply is recovered through PostgreSQL. Multi-process routing needs an equivalent binding before scaling.
