# TRUSTOPS-ARCH-001 · v0.5 · Architecture and API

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
| POST /documents/{doc}/confirm-upload | session_id, version_id and replacement acknowledgement when applicable | 202 version ID, evidence ID, event ID and status |
| GET /documents or /documents/{doc} | cursor or exact document | 200 permitted metadata, current version, processing and review state |
| GET /documents/{doc}/versions/{v} | exact pair | 200 version metadata, item ID, safe outcome, paginated authorised chunks and page locators when available |
| POST /documents/{doc}/review | version ID, item ID, expected state revision, approved or rejected, reason | 201 decision ID, state and timestamp |
| POST /documents/{doc}/versions/{v}/download | exact pair | 200 private GET URL bound to generation, expires_at |
| GET /audit-events | cursor, optional target filter | 200 tenant-scoped redacted events |

Session starts through GET /auth/login and GET /auth/callback using OIDC code flow with PKCE, state and nonce. Redirect to an allowlisted local route on success. POST /auth/logout invalidates the session and returns 204. Protect cookie mutations against CSRF. Reject unknown body fields. Errors use the baseline error envelope with stable code, safe message and request_id. Use 400 malformed, 401 invalid identity, 403 forbidden action within visible scope, indistinguishable 404 absent/inaccessible target, 409 stale state/key conflict, 410 expired visible session, 413 too large, 415 unsupported type, 422 invalid content, 429 quota and 503 dependency unavailable. Keep async failure codes on status resources.

## Byte identity and publication

1. Reserve a unique immutable version ID and fresh quarantine key. Bind expected byte count and 64 lowercase hexadecimal SHA-256 to the session. The private PUT must enforce length, checksum and create-only writes. Reject storage configurations without equivalent protection.
2. Resolve the exact server-owned key and generation under B2 below. Stream the pinned bytes through backend SHA-256 verification before confirming. Compare with declared digest and length. On mismatch isolate the session and audit without creating a version or job. On success lock the session and document, recheck membership, expiry and predecessor, then commit the [confirmation transaction](04_TRUSTOPS_AUTOMATION.md). The pinned generation remains private for its lifetime.
3. Backend grants the leased worker read access to that generation only. Stage once in a sealed read-only file. Hash the complete scanner input and parser input independently against the confirmed digest. Scan before parsing. Record both observations, engine versions, lengths and verdict. The backend checks all observations and lease identity before publication. Discard output on any mismatch. The trusted worker supervisor owns the file and measurements. The parser receives no credentials or network.
4. Authorise downloads only for the verified generation with clean, successful extraction and [permitted state](05_TRUSTOPS_SECURITY.md). Issue a 60-second URL. Record issuance. Expire abandoned sessions after 15 minutes and reconcile unreferenced objects before deletion.

## Private contract

All routes below use /internal/v1 and authenticated service scopes. Bind each call to a persisted event or current lease. Apply the same error envelope and domain mutation keys. Tenant fields are checked against the binding. Never return capabilities to n8n.

| Caller and operation | Request → response |
|---|---|
| n8n POST /jobs/document-processing | event_id, workflow name/version, execution ID → 201 job ID and status, 200 on replay. This operation acknowledges acceptance atomically. |
| n8n GET /jobs/{job} | bound event → 200 job ID, status, attempt, correlation ID and safe code |
| Worker POST /jobs/claim | worker identity and supported job type → 200 one scoped lease with tenant, job, version, generation, digest, attempt, deadline and read grant, or 204 |
| Worker POST /jobs/{job}/complete | lease ID, attempt, version, digest observations, lengths, scan/parser metadata and ordered pages under B3 below → 200 persisted outcome |
| Worker POST /jobs/{job}/fail | lease ID, attempt, stage, allowlisted code and available observations → 200 backend-selected state |
| Operator GET /jobs or /outbox | granted tenant, state and cursor → 200 safe diagnostic metadata |
| Operator POST /jobs/{job}/retry or /outbox/{event}/retry | approved tenant scope, reason and expected state → 202 same resource scheduled, 409 if ineligible |

For M1 retire the separate pre-job acknowledgement step. Later questionnaire endpoints inherit these conventions. Require expected revision IDs on edits and approvals, retrieval-set ID on generation results and a manifest on export. Reject draft-mode input. No later routes are enabled by M1.

On first creation the session reserves the document ID and creates a pending document with null current version. Only its uploader can confirm. Expose the expected state revision in detail responses. Replaying an already confirmed session returns the original receipt even after expiry, subject to current access. Apply storage cleanup only to unconfirmed, unreferenced generations.

## M1 confirmation and storage · B1–B2

The upload session records tenant, document, uploader, reserved version, expected predecessor (null initially), random never-reused key, private bucket, byte length, digest and expiry. Sign a single PUT for that key with If-None-Match: *, exact Content-Length and provider SHA-256 checksum header in base64 derived from the declared digest. Set the upload capability expiry at or before the persisted session expiry, also bounded by signing credential expiry. Reissuing a capability cannot extend the session or change its key. Require private versioning enabled. Deny uploader list, overwrite, multipart, ACL changes, reads and deletes.

Confirm accepts exactly session_id and version_id UUIDs for an initial upload. Replacement additionally requires expected_current_version_id and acknowledge_immediate_invalidation=true. Display “Confirming this replacement immediately disables the current evidence, even if processing fails or review rejects it. There is no automatic rollback.” Record actor, predecessor, candidate, warning revision and acknowledgement. Recheck privileged role, session ownership and pointer under lock. Missing acknowledgement or stale pointer returns 409. Reject unexpected fields including any generation, URL, bucket or key with 400.

Backend obtains metadata from authenticated storage for the reserved key. Require exactly one live data generation, no delete marker or overwrite history, nonempty immutable provider version ID, expected size and full-object SHA-256. Compare provider checksum decoded to 32 bytes. ETags cannot substitute. Read using explicit bucket/key/version ID and verify returned identity, byte count and streaming digest. Recheck reservation and metadata before commit. Absent object returns 409 pending upload, temporary provider failure 503. Missing or ambiguous integrity metadata after upload fails closed and isolates the session. Persist bucket/key/version ID as one immutable unique tuple with verified size and SHA-256. Scope scanner input, parser source, downloads and deletion to that tuple. Never fall back to latest. Cleanup targets only verified unreferenced generations after locking the reservation and ruling out an in-flight confirmation.

## B7 · Pilot Amazon S3 storage contract

Apply these controls to the pilot candidate. The provider-neutral confirmation and integrity requirements above remain applicable to isolated M1 storage.

1. **Bucket qualification and live gate.** Before enabling the upload prefix, the backend verifies from authenticated GetBucketVersioning that Status is Enabled. Treat Suspended, absent, unknown and unreadable status as unavailable. Check again before issuing or reissuing a PUT capability and immediately before confirming a version. A failed check denies new grants and confirmation with 503, without publishing a version, job or outbox event. A confirmed-session receipt replay has no new storage effects. [S3 versioning workflows](https://docs.aws.amazon.com/AmazonS3/latest/userguide/versioning-workflows.html)
2. **Immutable identity.** Reject absent, empty, JSON null or literal string null VersionId on metadata resolution or exact-generation reads. Require the returned opaque ID to match the pinned ID byte for byte. Continue to reject delete markers and multiple or historical generations on the reserved key at confirmation. A null ID or ambiguous object history isolates the session and preserves diagnostic evidence without publication. Exact-version reads and deletes always carry the qualifying ID. When S3 versioning is suspended, a subsequent write can overwrite the null version. [Suspended S3 buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/AddingObjectstoVersionSuspendedBuckets.html)
3. **Bucket enforcement.** Deny PutObject under the reserved upload prefix when If-None-Match is absent or its value is anything other than *. Enforce independently of SigV4 signing. Sign the same header and full-object SHA-256 header into the PUT for the reserved key. The presigning role has only required PUT access in the prefix and any narrowly scoped encryption permissions. Keep copy, multipart, reads, listing, ACLs and deletion outside the upload role. Verify enforcement with an independently signed noncompliant request in the test environment, so a signature mismatch alone cannot satisfy the bucket-policy test. [Enforcing S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html)
4. **Expiry and cleanup.** The key is permanently ineligible for reuse after allocation, including after expiry, deletion or restore. Never reclaim its identifier for another session. No cleanup of a reserved key while an upload grant could admit a new request or confirmation is in flight. Once the session expires, reject confirmation and deny new capability issuance. Delete orphan versions by exact ID, with repeated reconciliation for writes accepted before expiry that finish late. Keep expired-key provenance available to cleanup until reconciliation closes, with inventory reconciliation for any subsequently observed orphan. Under invalid versioning, suspend automated cleanup and isolate affected objects for infrastructure-led remediation. A delete marker can allow a later conditional create in S3, so the expiry and key-retirement controls remain necessary. [S3 conditional write behaviour](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html), [S3 presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)
5. **React upload.** Qualify the actual browser against the scoped CORS configuration, exact signed conditional and checksum headers, and browser-managed Content-Length. The configured browser and provider must deliver the declared length. A signature or preflight mismatch blocks rollout. Supply the exact provider checksum header and observe expiry and cleanup from the browser flow. STOR-13 records this evidence.

## M1 worker results · B3

Use uncompressed UTF-8 JSON, unique keys, no unknown fields or nulls. UUID fields are canonical strings. Successful POST /jobs/{job}/complete takes exactly lease_id, organization_id, version_id (UUIDs), attempt and fence (positive integers), generation (opaque provider ID, 1–1024 UTF-8 bytes), scan, extraction and pages. Bind every ID to the authenticated live claim. Claim returns those binding fields plus job_id, deadline, sha256, size_bytes and a scoped read grant.

- scan contains engine, engine_version, signature_version (each 1–128 printable ASCII characters), verdict equal to clean, sha256 (64 lowercase hex) and size_bytes (positive integer).
- extraction contains parser, parser_version (same string bounds), sha256 and size_bytes of the sealed input, and page_count (1–100). Require matching observations and approved engine versions. Recompute page blankness and document text classification server-side after validating the complete clean result. NO_TEXT commits only safe metadata, state and audit. Persist no page text or chunks.
- pages is a contiguous array of page_count objects, each containing only page_number (integer from 1 in order) and text (valid Unicode string, empty allowed, no NUL or unpaired surrogate). Page metadata consists solely of page_number, at most 32 bytes as compact JSON without text. Bound text to 100,000 Unicode scalar values per page and 2,000,000 total. Preserve decoded text exactly, including whitespace. Define blank as empty after removing Unicode White_Space characters for classification only.
- Backend splits each nonblank page independently from offset zero at intervals of 2,000 scalar values. Half-open offsets, zero overlap, final remainder included. No tokenisation. Maximum 50 chunks per page and 1,100 per document. Assign zero-based document chunk indices in page order. Hash UTF-8 text for pages and chunks separately. Keep all original one-based page positions and explicit blank markers on mixed documents. Persist no chunks for blank pages. Never accept worker-supplied chunks.
- Validate bounded streams before publication. Reject over-limit content in full, never truncate. Return 413 for transport overflow or 422 for invalid structure/observations. On rejected result the supervisor reports RESULT_LIMIT, INVALID_RESULT or DIGEST_MISMATCH via fail. Integrity mismatch detected by backend immediately quarantines the bound attempt. No unauthenticated or stale failure may change state.
- POST /jobs/{job}/fail requires the same six binding fields (lease_id, organization_id, version_id, attempt, fence, generation), stage (read, scan, parse or publish), code and completed observations only. Allowed codes are STORAGE_UNAVAILABLE, SCANNER_UNAVAILABLE, PARSER_TIMEOUT, MALWARE, ACTIVE_CONTENT, DIGEST_MISMATCH, INVALID_PDF, ENCRYPTED, RESOURCE_LIMIT, RESULT_LIMIT and INVALID_RESULT. Allow infected verdict for MALWARE. Include scan when measured and extraction when complete. No raw errors or pages. Both result routes return job_id, status, attempt and correlation_id on success.

## M1 transport limits · R9

Enforce at ingress and application, including streamed bodies. Reject compression. Limits apply to encoded JSON bytes including escaping. Use 413 on request overflow. Abort oversized responses without partial publication. Deadlines cover body transfer and backend commit. Resolve ambiguous outcomes by key and durable state.

| Operation | Request cap | Response cap | Deadline |
|---|---:|---:|---:|
| Public confirm-upload | 4 KiB | 4 KiB | 30 s |
| Dispatcher webhook and document-processing | 4 KiB | 4 KiB | 10 s each |
| Claim | 2 KiB | 8 KiB | 5 s |
| Complete | 16 MiB | 4 KiB | 20 s |
| Fail | 8 KiB | 4 KiB | 5 s |
| Operator retry, job or event | 4 KiB | 4 KiB | 5 s |
| Internal status and diagnostic lists | 0 GET body | 64 KiB | 5 s |

Paginate diagnostics to fit. Logs, traces, proxies and n8n use allowlisted IDs, durations and safe codes only. Exclude request/response bodies, URL query strings, read grants, signed URLs, filenames, emails, credentials, tokens, extracted text and page results.

## PDF active-content and result encoding

Use a restrictive PDF policy for M1. Reject JavaScript, document open and additional actions, launch actions, file attachments and embedded files, rich media, remote actions or resources, AcroForm and XFA. Permit ordinary HTTP(S) URI link annotations as inert references only. The parser never follows links, executes actions or fetches external resources. Any prohibited feature detected in the document, including referenced objects, returns ACTIVE_CONTENT before publication. Treat unreadable or uninspectable structure as INVALID_PDF. See the corpus cases in the [acceptance matrix](08_ACCEPTANCE_MATRIX.md).

Encode completion JSON as strict UTF-8 without a byte-order mark. Emit non-ASCII scalar values directly, with JSON-required escaping of quotation marks, reverse solidus and control characters. ASCII controls may use six-byte escapes. A maximal legal 2,000,000-scalar result thus needs at most 12,000,000 encoded text bytes plus bounded envelope and page overhead. Verify against the existing 16 MiB cap using the production serializer. Preserve decoded text exactly.
