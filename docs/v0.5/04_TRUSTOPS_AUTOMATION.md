# TRUSTOPS-AUTO-001 · v0.5 · Delivery and recovery

[Baseline](../v0.1/04_TRUSTOPS_AUTOMATION.md) · Amends §§2–9. [Decision record](README.md)

## Commit boundaries

1. **Confirmation.** In one PostgreSQL transaction consume the verified session, insert immutable version and pending evidence item, advance the current pointer, invalidate prior eligibility, append audit and insert one pending document.uploaded.v1 event. Rollback leaves no published version or event. Clean up orphan storage separately.
2. **Dispatch.** Claim due rows with skip-locked semantics, assign a 30-second claim and commit before network I/O. Deliver at least once over authenticated private transport. Allow only event_id, event_type, occurred_at, organization_id, resource_type, resource_id, document_id, correlation_id and workflow metadata. Use resource_type document_version and resource_id equal to the version ID. Reject unknown fields. The backend resolves all resource links independently.
3. **WF-01.** n8n authenticates the dispatcher, validates envelope version and calls the backend using a scoped service identity and key derived from event ID and purpose. Verify a live dispatch assignment to that service and the persisted tenant/version/document binding. Reject mismatch. For valid duplicates return the existing job. Cancel obsolete unaccepted events with an audit record.
4. **Acceptance.** Lock event and target. Create or recover the unique durable job, record workflow reference, mark event accepted with job ID and audit in one commit. A webhook HTTP success alone cannot complete delivery. Resolve ambiguous timeouts by rereading committed state. Never regress accepted state. The worker can now claim the job even if n8n stops.
5. **WF-02.** n8n may observe status and route failure metadata. Backend owns durable queue dispatch. Workers poll the authenticated claim endpoint. Claim one eligible job atomically, increase attempt/fence and issue a 120-second lease bound to worker and tenant. A repeated claim key returns only the same live assignment. Use a fresh key for new work. Expired credentials cannot renew access implicitly.
6. **Publication.** Lock the job and version. Verify unexpired lease, caller, fence, tenant, active organisation, current version, observations and bounded result. Write chunks, review readiness, attempt result and audit atomically with job success. Idempotent completion returns its saved receipt after caller verification. Different or late results cannot overwrite published work. Quarantine outcomes discard extracted data.

## WF-16 and retry policy

Backend owns counters and schedules. n8n handles safe alerts and invokes no independent automatic job retries. Use separate budgets for event delivery and job execution, each with four total attempts per authorised cycle. After failures 1–3 wait 5, 15 and 45 seconds respectively plus 0–3 seconds jitter. Honour longer Retry-After up to 120 seconds, otherwise pause for operator intervention. Poll due work and expired leases at least every five seconds while healthy.

- Event states are pending → dispatching → accepted, retry_wait, cancelled or dead_letter. Expired dispatch without acceptance counts as a failed attempt. Update by claim token and state to avoid racing a late acceptance.
- Job states are queued → running → succeeded, retry_wait, cancelled, quarantined or failed. Reclaim expired leases through retry_wait. Preserve attempt history. Increment the fence on reassignment and reject late commits even before reassignment.
- Retry transient network, storage, scanner availability, rate limit and 5xx errors. Treat confirmed duplicate results as success. Stop on malformed input, permission failure, invalid resource, integrity failure or unsafe content. Alert on authentication failures. Cancel deleted or superseded work. Scanner failure never implies clean.
- Operators see safe codes, IDs, counters and deadlines. Replay only exhausted transient failures after rechecking scope, resource eligibility and remediation. Lock the terminal record, require reason and expected revision, start a new budget cycle on the same ID and preserve monotonic attempt numbers. Record actor, time and outcome. Permanent input, quarantine and supersession require a new valid upload where applicable.
- Restrict n8n editor and credentials to operators. Disable content-bearing execution persistence. Exclude filenames, email, object keys, signed links, tokens, extracted content, prompts and answers from workflow data and diagnostics. Later WF-03–11 pass IDs and safe status only. Backend services handle classification, retrieval, provider requests, verification, task decisions and workbook generation.

## Recovery acceptance

| ID | Fault injection | Required observation |
|---|---|---|
| R1 | Roll back confirmation, then concurrently confirm one session 20 times and deliver its event 20 times. | Rollback publishes zero records. Success yields one version, item, event and job. |
| R2 | Stop dispatcher after claim, then stop n8n immediately after backend acceptance before response. | Unaccepted claim becomes recoverable within 35 seconds before backoff. Accepted job persists and executes once logically. |
| R3 | Interrupt worker before commit, reclaim, then deliver old and new results. Repeat with lost completion response. | Expiry detected within 125 seconds of claim. One published chunk set and one success audit. Late writes rejected. |
| R4 | Force four transient failures, replay concurrently twice, then succeed. Repeat for permission and malware failures. | Bounded attempts, one authorised replay cycle, preserved history. Zero automatic retries for permanent failures. |
| R5 | Deliver wrong-tenant, unknown-version, deleted and out-of-order events. | No job for invalid binding, no obsolete publication, safe audited rejection or cancellation. |

## M1 capacity qualification · R11

Measure from lease commit through durable publication, including poll/scheduler delay, grant delivery, storage read, both byte checks, scanner, parser, serialisation, result upload, validation and database writes. Record per-stage duration, total, p95 and maximum by fixture and concurrency. Use a monotonic elapsed timer and backend database time for expiry. Reserve 15 seconds inside the 120-second lease. Stop claiming if capacity tests fail. Never extend a lease or grant. On expiry discard local results and reassign with new attempt, fence and grant. If bounded workloads cannot pass, require a reviewed change to capacity or a fenced renewal contract before acceptance. See V7.

A worker failure following transport rejection uses a distinct failure key. A lost completion response must first resolve via an identical idempotent replay. Only the current live attempt can fail. A committed success cannot be reversed by a delayed failure. Parser wall-clock timeout is transient under the bounded budget. Deterministic size, decompression, memory or output violations are permanent.

## D2 · Workflow runtime qualification

Use identical synthetic workflow contracts on n8n 3.7.6 and 2.50.20. Record separate results for N8N-01–04 and R1–R5. Only an approved digest-qualified comparison candidate may become the M1 runtime. See the [dependency decision record](07_DEPENDENCY_DECISIONS.md).
