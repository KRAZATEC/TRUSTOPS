# TRUSTOPS-ARCH-001 · v0.2 · Architecture and API

[Baseline](../v0.1/02_TRUSTOPS_ARCHITECTURE.md) · Replaces conflicting flows in §§3–7 and local queue choice in §9. [Decision record](README.md)

Retain React/TypeScript/Tailwind, modular FastAPI, PostgreSQL/pgvector, isolated Python worker, private versioned object storage and private n8n. Use PostgreSQL jobs for durable M1 work. The worker has no product database credentials. It submits results to FastAPI. Only the backend can publish evidence or advance job state. Use local Compose with a synthetic OIDC test tenant, captured invitation mail, private scanner and isolated parser. No customer data or model access.

## Public contract

Under `/api/v1`, use JSON, UUIDs, UTC ISO 8601, opaque cursor pagination (default 25, maximum 100) and X-Request-ID on every response. Authenticate with the backend OIDC session. Require X-Organization-ID on tenant calls except when the organisation is in the route. Reject conflicting selectors. Derive authority from live membership. Organisation creation/list and invitation acceptance are bootstrap exceptions. Apply the [action matrix](05_TRUSTOPS_SECURITY.md).

Require Idempotency-Key on domain mutations. Bind to principal, organisation or bootstrap scope, operation, target and canonical input digest. Recheck permissions on replay. Return the original logical result for identical input, 409 for changed input, and serialise concurrent submissions. Never cache raw capabilities. Reissue only while still eligible, within the original session lifetime. Retain keys through the synthetic run. Business uniqueness also applies across keys.

| Method and path | Required input | Success |
|---|---|---|
| POST /organizations | name, slug, timezone | 201 organisation ID and owner membership ID atomically |
| GET /organizations or /organizations/{org} | current user or accessible org | 200 active memberships with role or selected profile |
| POST /organizations/{org}/invitations | email, permitted role | 201 invitation ID and expiry. Deliver token separately. |
| POST /invitations/accept | token in body, verified identity | 200 membership ID and organisation ID |
| GET /organizations/{org}/members | cursor optional | 200 membership IDs, display names, roles and states |
| PATCH /organizations/{org}/members/{id} | expected revision and role or status | 200 updated membership and revision |
| POST /documents/upload-sessions | title, category, owner membership, sensitivity, effective date, filename, application/pdf, size_bytes, sha256, optional review/expiry dates | 201 document, session and reserved version IDs, expiry, constrained PUT URL and required headers |
| POST /documents/{doc}/versions | same file fields, dates and expected current version ID | 201 same session response |
| POST /documents/{doc}/confirm-upload | session ID, reserved version ID, storage generation | 202 version ID, evidence ID, event ID and status |
| GET /documents or /documents/{doc} | cursor or exact document | 200 permitted metadata, current version, processing and review state |
| GET /documents/{doc}/versions/{v} | exact pair | 200 version metadata, item ID, safe outcome, paginated authorised chunks and page locators when available |
| POST /documents/{doc}/review | version ID, item ID, expected state revision, approved or rejected, reason | 201 decision ID, state and timestamp |
| POST /documents/{doc}/versions/{v}/download | exact pair | 200 private GET URL bound to generation, expires_at |
| GET /audit-events | cursor, optional target filter | 200 tenant-scoped redacted events |

Session starts through GET /auth/login and GET /auth/callback using OIDC code flow with PKCE, state and nonce. Redirect to an allowlisted local route on success. POST /auth/logout invalidates the session and returns 204. Protect cookie mutations against CSRF. Reject unknown body fields. Errors use the baseline error envelope with stable code, safe message and request_id. Use 400 malformed, 401 invalid identity, 403 forbidden action within visible scope, indistinguishable 404 absent/inaccessible target, 409 stale state/key conflict, 410 expired visible session, 413 too large, 415 unsupported type, 422 invalid content, 429 quota and 503 dependency unavailable. Keep async failure codes on status resources.

## Byte identity and publication

1. Reserve a unique immutable version ID and fresh quarantine key. Bind expected byte count and 64 lowercase hexadecimal SHA-256 to the session. The private PUT must enforce length, checksum and create-only writes. Reject storage configurations without equivalent protection.
2. Resolve the exact server-owned key and generation. Stream the pinned bytes through backend SHA-256 verification before confirming. Compare with declared digest and length. On mismatch isolate the session and audit without creating a version or job. On success lock the session and document, recheck membership, expiry and predecessor, then commit the [confirmation transaction](04_TRUSTOPS_AUTOMATION.md). The pinned generation remains private for its lifetime.
3. Backend grants the leased worker read access to that generation only. Stage once in a sealed read-only file. Hash the complete scanner input and parser input independently against the confirmed digest. Scan before parsing. Record both observations, engine versions, lengths and verdict. The backend checks all observations and lease identity before publication. Discard output on any mismatch. The trusted worker supervisor owns the file and measurements. The parser receives no credentials or network.
4. Authorise downloads only for the verified generation with clean, successful extraction and [permitted state](05_TRUSTOPS_SECURITY.md). Issue a 60-second URL. Record issuance. Expire abandoned sessions after 15 minutes and reconcile unreferenced objects before deletion.

## Private contract

All routes below use /internal/v1 and authenticated service scopes. Bind each call to a persisted event or current lease. Apply the same error envelope and domain mutation keys. Tenant fields are checked against the binding. Never return capabilities to n8n.

| Caller and operation | Request → response |
|---|---|
| n8n POST /jobs/document-processing | event_id, workflow name/version, execution ID → 201 job ID and status, 200 on replay. This operation acknowledges acceptance atomically. |
| n8n GET /jobs/{job} | bound event → 200 job ID, status, attempt, correlation ID and safe code |
| Worker POST /jobs/claim | worker identity and supported job type → 200 one scoped lease with tenant, job, version, generation, digest, attempt, deadline and read grant, or 204 |
| Worker POST /jobs/{job}/complete | lease ID, attempt, version, digest observations, lengths, scan/parser metadata and bounded ordered page results → 200 persisted outcome |
| Worker POST /jobs/{job}/fail | lease ID, attempt, stage, allowlisted code and available observations → 200 backend-selected state |
| Operator GET /jobs or /outbox | granted tenant, state and cursor → 200 safe diagnostic metadata |
| Operator POST /jobs/{job}/retry or /outbox/{event}/retry | approved tenant scope, reason and expected state → 202 same resource scheduled, 409 if ineligible |

For M1 retire the separate pre-job acknowledgement step. Later questionnaire endpoints inherit these conventions. Require expected revision IDs on edits and approvals, retrieval-set ID on generation results and a manifest on export. Reject draft-mode input. No later routes are enabled by M1.

On first creation the session reserves the document ID and creates a pending document with null current version. Only its uploader can confirm. Expose the expected state revision in detail responses. Replaying an already confirmed session returns the original receipt even after expiry, subject to current access. Apply storage cleanup only to unconfirmed, unreferenced generations.
