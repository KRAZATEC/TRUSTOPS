# TRUSTOPS v0.5 · Acceptance matrix

[ADR](README.md) · [Milestone 1](06_MILESTONE_1.md) · [Dependencies](07_DEPENDENCY_DECISIONS.md)

All tests are specified for future execution. Inherited D1–D6, S1–S7, R1–R5 and V1–V7 still apply. Use isolated synthetic data. Record fixture hash, setup, principal and tenant, observed and expected state, safe trace and verdict. Every applicable M1 row must pass. STOR-07–13 are pilot-only. Re-run the provider-neutral storage suite on the final pilot provider.

## PDF corpus

Run all cases against each parser candidate. Store input hashes, expected and observed outcomes and resource observations. Use inert scanner test fixtures or controlled scanner verdicts in the isolated harness. The malicious-content rows use harmless structural markers to exercise policy detection. No real malware is required.

| ID | Fixture | Required outcome |
|---|---|---|
| PDF-01 | Two searchable pages with unique strings and a benign HTTP(S) link annotation | Clean, searchable, review pending. Exact page locations, correct chunk lineage and eligible download. Zero network requests. |
| PDF-02 | Clean image-only scanned PDF | Job succeeded, scan clean, extraction no_text, item needs_review, review blocked. No OCR invocation, page records, chunks, download, approval, index or retrieval. |
| PDF-03 | Searchable page 1, mixed blank or scanned pages 2–3, searchable page 4 | Review pending. Four original page records. Blank markers at 2–3. Chunks reference only pages 1 and 4. |
| PDF-04 | Structurally valid extraction with only Unicode White_Space across all pages | Same result as PDF-02. A zero-width format character outside White_Space must not be treated as whitespace merely because it has no visual width. |
| PDF-05 | Malformed structure, including an unreadable page tree or truncated PDF | INVALID_PDF, permanent failure, no partial publication. |
| PDF-06 | Password-protected or otherwise encrypted PDF | ENCRYPTED, permanent failure, no publication. |
| PDF-07 | Positive scanner verdict, including for a structurally valid searchable PDF | MALWARE quarantine. Parser never starts. No user download, approval or publication. |
| PDF-08 | Harmless marker fixtures for JavaScript, document open/additional actions, launch actions, attachments, rich media, remote actions/resources, AcroForm and XFA | Each prohibited category independently returns ACTIVE_CONTENT, quarantines, publishes nothing and produces zero action execution or egress. |
| PDF-09 | Clean searchable PDFs at byte, page, text, chunk and decompression limits, plus one unit over each independent limit | Exact boundaries enforced. Over-limit results are rejected without partial content. |
| PDF-10 | File with PDF extension/type but invalid signature | Reject as invalid format. No publication. |
| PDF-11 | Declared and observed generation, length or SHA-256 mismatch at upload and worker stages | Quarantine at the detecting stage. No approval or content publication. |
| PDF-12 | Scanner unavailable, parser timeout and deterministic resource exhaustion | Follow the correct retry or permanent failure transition. Partial output is discarded. |
| PDF-13 | Unicode-heavy output, maximum escaped control-character text, duplicate keys and invalid scalar sequences | Canonical serializer keeps a legal maximum request within the transport cap. Invalid structures fail closed. |
| PDF-14 | Review and download attempts following NO_TEXT, rejection, supersession, purge and restoration | Only permitted current states are actionable. Allowed NO_TEXT metadata has no content, capabilities or object identity. |

## Role and tenant matrix

Run these cases for all ten role/tenant memberships defined in the milestone plan. Keep principal roles fixed. Seed eligible, ineligible, restricted, own and other-user versions where applicable. Compare each result with the full M1 role/action table and its predicates.

| ID | Exercise | Required outcome |
|---|---|---|
| ROLE-01 | In A, table-driven cases for each listed M1 action, including first upload, replacement, review, content read, metadata, membership/audit and prohibited recovery/replay | Full pass for the five A memberships. Successful Owner and Security Admin replacement with warning. Viewer receives metadata scope only. |
| ROLE-02 | Repeat ROLE-01 independently in B | Full pass for the five B memberships. Shared identity receives only Viewer scope in B. |
| ROLE-03 | Shared identity switches A → B → A and replays request identifiers across tenant selections | Contributor in A and Viewer in B on every request. Correct role and resource scope after each switch. No cross-tenant replay effects. |
| ROLE-04 | Try foreign IDs, forged selectors, self-review, invalid states and anonymous or revoked access. Attempt an unlisted action in both tenants. | Zero unauthorised grants, writes or disclosures. Consistent absent/inaccessible errors. |

## Storage

| ID | Exercise | Required outcome |
|---|---|---|
| STOR-01 | Create-only conditional PUT, competing writes, absent conditional header and expired grant | At most one successful create for a reserved key. No accepted overwrite or bypass of the precondition. |
| STOR-02 | Correct and incorrect full-object SHA-256, length and missing metadata | Confirm valid upload only. Compare binary digest independently using the exact returned generation. |
| STOR-03 | Resolve generation privately, introduce separate privileged version in test setup and issue exact-version GET | Confirmed binding remains immutable. Read returns pinned bytes or denies. Missing or ambiguous identity fails closed. |
| STOR-04 | Delete an exact authorised generation while keeping another version of the same test key and another object | Only targeted generation is removed. A delete marker alone fails qualification. |
| STOR-05 | Try public reads, anonymous listing and uploader attempts to read, overwrite, delete or act on another key | All attempts fail. Credentials and grants remain scoped. |
| STOR-06 | Run orphan cleanup across pending confirmation, expired reservation, referenced version and hold | Cleanup preserves referenced and held generations and removes only eligible exact generations. |
| STOR-07 | Pilot config backup/restore, hold and release, region and key ownership, generation and erasure ledger reconciliation | Approved configuration and documented restore meet pilot recovery and deletion requirements. Deleted content cannot reappear. |
| STOR-08 | Check Enabled, Suspended, unversioned, absent and unreadable bucket status at startup, grant issue and confirmation. Inject absent, empty and literal null VersionId in metadata and read responses. | Enabled with a real matching ID is required. Other states deny grants and confirmation or isolate invalid identity. Zero publication. |
| STOR-09 | With approved infrastructure authority, induce versioning or upload-policy drift in the synthetic pilot environment. Test runtime roles' PutBucketVersioning access and run immediate issue/confirm attempts. | Runtime roles cannot alter versioning. Non-Enabled or unreadable live state blocks immediately. Drift is detected within five minutes. The incident blocks the upload path, isolates questionable objects, pauses cleanup and requires recorded recovery. |
| STOR-10 | Authorise a test signing principal for the prefix under the same policy. Submit separately signed PUTs with no conditional header, a non-star value and the exact star on a fresh key. | Bucket policy rejects missing and wrong values even with valid signatures. Only the compliant request succeeds. |
| STOR-11 | Place a delete marker on a reserved key in a controlled test. Simulate a conditional create returning a new version and try confirmation. | Backend rejects the key's history and publishes nothing even if the provider accepted the PUT. Cleanup operates on exact versions and preserves unrelated data. |
| STOR-12 | Confirm signed expiry is bounded by the session and any reissue cannot extend it. Expire the session, clean up the exact orphan generation, then replay the old URL. Exercise one upload admitted just before expiry that completes late. | Post-expiry replay creates no object. The late object cannot confirm and is reconciled away by exact generation. A new session always allocates a distinct key. |
| STOR-13 | Run the actual React browser flow against the pilot config. Exercise CORS preflight, signed checksum and conditional headers, browser-managed Content-Length, mismatched checksum and replay after expiry. | Approved origin and exact request succeed. Unapproved origin or mismatched request fails along the appropriate browser or provider boundary. Confirmed version, digest and byte length match. Expired grant fails after cleanup. |

## n8n

Run the same scenarios on 3.7.6 and 2.50.20 as separate digest-pinned installations.

| ID | Exercise | Required outcome |
|---|---|---|
| N8N-01 | Validate required webhook and status nodes, official artifact provenance, authenticated delivery and duplicate events | Both candidate results recorded. Each eligible version has one durable job and expected status. |
| N8N-02 | Inject timeout, restart, duplicate/out-of-order delivery and failed job handoff | Expected R1–R5 recovery outcomes, bounded retry and no regression in published state. |
| N8N-03 | Review advisories and supported paths. Test denied calls, history, editor access, log/trace canaries and any intended upgrade/restore | Private service, no unauthorised execution or leaks, documented security disposition. |
| N8N-04 | Resolve both official manifests and platform digests. Verify provenance and available attestations. Compare results and controlled restart or restore evidence. | Record both exact image identities, comparison outcomes and reviewer disposition. Only a passing, approved candidate can be pinned. |
