# TRUSTOPS-SEC-001 · v0.5 · Security and verification

[Baseline](../v0.1/05_TRUSTOPS_SECURITY.md) · Amends §§5–12, 15–17. [Decision record](README.md)

## Authorisation policy

Use managed OIDC with issuer/subject identity, pinned audience and algorithms, signature, expiry, nonce and issuer validation. Use Secure, HttpOnly, SameSite cookies, 30-minute idle and eight-hour absolute limits. Require operator MFA and customer owner/admin MFA in this profile. Validate active user, organisation and current membership per request and before each sensitive commit. Never trust role claims from workspace selectors. Deny unlisted actions.

| Action | Owner | Security Admin | Reviewer | Contributor | Viewer |
|---|---|---|---|---|---|
| Workspace and ordinary metadata | Yes | Yes | Yes | Yes | Yes |
| Members and tenant audit | Yes | Yes | No | No | No |
| Invite, change or remove members | All roles | Lower three only | No | No | No |
| Reserve and confirm first version of new document | Yes | Yes | Yes | Yes | No |
| Reserve and confirm replacement, including unapproved predecessor | Yes | Yes | No | No | No |
| Inspect NO_TEXT metadata within visibility policy | Yes | Yes | Yes | Yes | Yes |
| Download, approve, index or retrieve NO_TEXT | No | No | No | No | No |
| Read clean ordinary source and chunks | Yes | Yes | Yes | Own uploads | No |
| Review evidence | Yes | Yes | Yes | No | No |
| Owner recovery or operational replay as tenant | No | No | No | No | No |

Only the session creator may confirm. Recheck action, scope and current membership on reservation and confirmation. Replacement means any new version of an existing confirmed document, even by its original creator. Require the chapter 02 warning. No actor may change the current pointer via metadata edits. Record a denied attempt without exposing the target.

NO_TEXT responses expose authorised document/version identifiers, safe document metadata including page count, outcome code and replacement guidance. They expose no source bytes, extracted text, chunks, object identities or signed links. Enforce the deny rule at API, worker publication, indexing and retrieval boundaries. Run the complete M1 permission suite independently for both tenants using the explicit [fixture memberships](06_MILESTONE_1.md). Apply the listed role baseline, then tenant, sensitivity, ownership, independence and lifecycle predicates to each action.

Use confidential and restricted sensitivity. Restricted documents and derivatives are visible only to Owner, Security Admin and Reviewer. Require these roles for restricted uploads. An uploader cannot decide their own version. An answer editor cannot approve their own revision. Apply source access to every derivative. Permit exact-version downloads only for current, clean, successfully parsed, in-date items awaiting review or approved. Historical metadata and decision logs remain available within policy. Block rejected and superseded content. Reauthorise every grant. Previously issued download grants expire within 60 seconds.

Owner transfer requires promotion of another active owner before demotion. Serialise owner changes. Admin can manage only Reviewer, Contributor and Viewer, including both old and new role. Require verified matching normalised email, one-time hashed invitation, 24-hour expiry and active issuer authority on acceptance. Resending invalidates the old invitation. An invite cannot reactivate a suspended membership or grant an existing member a higher role.

## Isolation and synthetic operating limits

- Separate service identities and TLS for dispatcher, backend, n8n and worker. Require short-lived service credentials with explicit audience, operation and expiry. Keep credentials outside workflow payloads. Worker input grant expires with its lease. Require separate MFA-protected operator authorisation for tenant-scoped diagnostics/replay. Tenant roles convey no operational access.
- Limit each tenant to 10 upload sessions per minute, two running jobs and 100 MiB staged bytes. Reserve quota atomically. Bound scanner and parser to 30 seconds each. Parser gets one CPU, 512 MiB RAM, 100 MiB ephemeral scratch, unprivileged execution, read-only input, no host mounts, outbound network or embedded execution. Stop on resource exhaustion. Dispose of scratch at exit.
- Require encrypted storage and transport, isolated secrets, redacted errors, append-only audit and protected security logs. Alert on denials across tenants, credential failures, integrity mismatches, exhausted jobs and missed cleanup. Operator views exclude raw materials.

## Freshness, deletion and restore

Use UTC. Default effective time to confirmation and review due time to 90 days after confirmation. Reject invalid date ranges. The earlier of review due and optional expiry ends eligibility, including at equality. No expiry never overrides review due. A replacement immediately invalidates prior use. Recheck on generation, approval and export including just before download issuance.

For synthetic M1 sweep every 15 minutes. Delete unreferenced abandoned objects within one sweep after session expiry. Purge quarantined bytes within 24 hours, workflow telemetry within seven days, and remaining synthetic content, records and logs at test teardown or after 30 days, whichever comes first. Revoke access immediately on deletion request. Record a restricted purge ledger, reconcile storage generations, chunks, caches and downstream copies, then remove content under the lifecycle role. Keep minimal deletion IDs until the last affected backup expires. Synthetic backups expire after seven days. Reapply the ledger and verify object bindings before restored data becomes accessible. Authorised holds suspend physical purge and record scope and release. Set customer schedules separately before customer use.

For scheduled deletion, mark bytes inaccessible immediately at the deadline and schedule physical cleanup early enough to meet the stated bound. After purge retain only the permitted audit tombstone. For synthetic identity tests use a controlled MFA-capable OIDC tenant. Limit raw authentication and invitation data to the identity flow and captured test mailbox.

## Security acceptance suite

| ID | Required exercise | Pass threshold |
|---|---|---|
| S1 | Invalid issuer, signature, algorithm, audience, expiry, CSRF, disabled identity, removed member, expired/reused/wrong-email invitation and concurrent redemption | Zero invalid successes, exactly one valid activation. Revocation effective on next request. |
| S2 | Exercise each M1 action for five roles in A and B, multi-membership switch, forged tenant and document IDs, restricted records, self-review, cross-tenant jobs, audit and signed links | All matrix cases match. Foreign and missing IDs have same public error. Zero unauthorised grants. |
| S3 | Test every PDF outcome in chapter 01, exact limits and one unit over, changed generation, altered scan or parser bytes, scan outage, parser timeout and prohibited network access | Every expected status matches. Zero unsafe published chunks, approvals, grants or outbound parser requests. |
| S4 | Confirm two competing sessions, review concurrently, replace an approved version, inspect old digest and page lineage | One winner per predecessor and decision. Exactly one item per committed version. Historical bytes and provenance stable until purge. |
| S5 | Exercise forged, expired, wrong-worker, wrong-tenant and wrong-job leases. Attempt direct SQL and unrelated object access. | Zero unauthorised reads or writes. All denied transitions recorded safely. |
| S6 | Seed unique synthetic text, filename, email and credential markers. Inspect dispatcher, n8n, alerts and application logs. Inspect audit privileges. | Zero marker leaks or raw grants. Every material action traceable by correlation ID. |
| S7 | Advance clock through effective, review, grant and purge boundaries. Restore a synthetic snapshot containing a deleted object. | No stale grants, missed purge deadlines or resurrected data. |

## Pilot only · permissions and recovery

| Additional action | Owner | Security Admin | Reviewer | Contributor | Viewer |
|---|---|---|---|---|---|
| Import and correct questions | Yes | Yes | Yes | Yes | No |
| Generate, independently approve and export approved answers | Yes | Yes | Yes | No | No |
| Request organisation closure | Yes | No | No | No | No |
| Execute break-glass recovery | No | No | No | No | No |

**R7 · Sole-owner recovery.** M1 uses an audited synthetic reset only. Before pilot provide a private recovery case for lost, disabled or compromised sole owners. Require two distinct named operators with fresh MFA, one requester and one independent approver, verified customer identity and authority via pre-registered contacts, reason and expiry. Suspend compromised access and revoke sessions. Notify verified contacts before and after recovery. Bind a single-use 15-minute authorisation to the case, tenant and verified replacement member. Promote atomically under the owner lock, require MFA and audit the identities, evidence references, approvals, notification receipts and outcome in immutable storage. Expire unused grants. Require post-event access review. Deny recovery if authority is unverified.

**R12 · Closure.** Before pilot implement POST /api/v1/organizations/{org}/deletion-requests with idempotency key, expected organisation revision, explicit confirmation and recent owner MFA. Verify active ownership and independently confirm through the contractual contact. Return 202 with request ID and status. GET on the request ID requires verified owner access until suspension. After suspension provide updates through the verified support channel. Reject unapproved callers and conflicting revisions. On confirmation freeze access and dispatch, revoke sessions and grants where possible, inventory all originals and generations, derivatives, search rows, caches, exports, workflow logs and processors. Record holds with scope, authority, release date or review date. Resume erasure after release. Reconcile downstream receipts, backup expiry and restore suppression against the customer-approved schedule. Send interim confirmation listing retained categories and deadlines, then final confirmation only after verified completion. Retain a minimal protected purge receipt under the agreed audit schedule.

Require approved pilot storage qualification and documented n8n and pypdf selections under the [dependency decision record](07_DEPENDENCY_DECISIONS.md). All baseline production gates A–D remain mandatory for real customer data. Require named operators, incident and restore exercises, approved RPO/RTO, identity, hosting, storage, scanning and provider choices, written n8n licensing fit, privacy and customer terms review and independent assessment scope before pilot.

## B7 · Pilot S3 administration and drift response

Grant s3:PutBucketVersioning only to the controlled infrastructure role under audited change control. Deny it to the application, upload, worker and cleanup roles. Keep upload-prefix policy changes under the same controlled process. Monitor versioning and policy changes through the S3 control plane and reconcile actual settings at least every five minutes. Alert on deviations or unavailable checks. The live application gate in [Architecture/API](02_TRUSTOPS_ARCHITECTURE.md) blocks grant issuance and confirmation independently of the monitoring interval.

On drift, disable the prefix upload path at the bucket policy layer to block outstanding capabilities where applicable, stop automated cleanup, and isolate suspect uploads. Account for requests already admitted by S3. Reconcile affected sessions, generations and hashes. Resume only after infrastructure restores and verifies the approved configuration and records the incident disposition. Scope these requirements to pilot S3 qualification. [S3 versioning API](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetBucketVersioning.html)
