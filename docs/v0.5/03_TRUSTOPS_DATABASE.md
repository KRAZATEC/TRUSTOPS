# TRUSTOPS-DATA-001 · v0.5 · Database invariants

[Baseline](../v0.1/03_TRUSTOPS_DATABASE.md) · Amends §§4–10. The illustrative SQL is historical design input. [Decision record](README.md)

## M1 migration specification

Use UUID primary keys and UTC timestamps. Give every tenant table a mandatory organisation FK and unique (organisation, id). Include organisation in every tenant-to-tenant FK. The tenant root uses its own ID. Global users are unique by verified issuer and subject. Platform-only security events use a separate restricted store. Use bounded enums, nonnegative counters and explicit state checks. Restrict destructive cascades. Lifecycle deletion uses a separate audited role.

| Record | Required integrity beyond baseline |
|---|---|
| Memberships, invitations | Unique membership per organisation/user, revision for optimistic concurrency, historical rows retained. Invitation token hash globally unique, one pending per tenant/normalised email, intended role and expiry required. Lock organisation before owner-count changes. Consume invitation and activate membership atomically. |
| Documents | Owner and creator reference same-tenant memberships. Current version FK includes organisation, document ID and version ID. Allow null until confirmation. Lock document during confirmation. |
| Upload sessions | Unique reserved version and storage key, expected length and digest, uploader, expiry, predecessor and state. One confirmed result per session. Conditional predecessor comparison prevents competing sessions replacing one another. |
| Document versions | Unique tenant/document/version number and tenant/document/id. Unique bucket/key/generation. Positive length, exactly 32 digest bytes, immutable original metadata and confirming actor. Detect MIME and record parser details in processing records. |
| Evidence items | Shared primary identifier with version. Enforce tenant/version FK in both directions with deferred checks at commit for exactly one item per version. A pending item is ineligible. |
| Version state and observations | One state row per tenant/version with monotonic revision, processing, scan, supersession and review fields. Append observations per attempt and stage. Publication requires clean scan and all three digest/length pairs equal. |
| Chunks and reviews | Mandatory tenant/item FK and matching version ID. Unique tenant/version/chunk index, positive page, content hash and stable locator. One final decision per tenant/item, reviewer membership, reason, timestamp and expected revision. No direct edits to published chunks or decisions. |
| Outbox and workflow runs | Envelope fields from chapter 04, unique tenant/type/version for upload events. Unique tenant/event/workflow/execution for run references. Durable acceptance references a job in the same tenant. |
| Jobs and attempts | Unique tenant/type/version and tenant/type/idempotency key. FK to version and trigger event with matching resource. Store correlation, availability, state, attempt count, retry budget, monotonic fence, worker and lease deadline. Unique tenant/job/attempt. Only running jobs have live lease fields. |
| Request keys and audit | Unique principal/scope/operation/target/key with explicit bootstrap scope and non-null target sentinel for creates. Persist request digest and safe result reference. Tenant audit stores actor, action, typed target, result, time and correlation. Append only. |

Index active membership by user, documents by tenant/created/id, chunks by tenant/version/index, audit by tenant/time/id, pending delivery and ready jobs by due time, and running leases by deadline. Validate plans on synthetic data. Use Alembic with tested forward and reversible paths where feasible.

## RLS and trusted entry points

Enable and force RLS on all tenant tables, including auxiliary state, attempts, keys and audit. Require matching transaction-local tenant context for visibility and writes. Check active actor membership for user paths and the scoped binding for service paths. Missing, empty, malformed or mismatched context fails closed. The tenant setting alone confers no membership. Runtime roles cannot own tables, bypass RLS, assume migration roles, truncate tables or modify policies.

- Narrow protected routines perform own-identity lookup, own-membership discovery, initial organisation/owner creation and verified invitation consumption. Restrict execution grants, pin object resolution and return minimal fields. Avoid recursive membership policies. Establish tenant context only after verification, then recheck privileges in the mutation transaction.
- Dedicated claim routines can select due outbox IDs or lease a single eligible job across tenants. Expose neither general cross-tenant reads nor arbitrary tenant setters. Validate service identity and job binding before establishing scoped backend context. Separate ordinary API, dispatch, worker-facing backend, migration and lifecycle privileges.
- For worker calls bind authenticated worker, tenant, job, version, operation, attempt and deadline. Derive these from the durable lease. Limit backend access to the bound resource and permitted transition even within one tenant. Clear transaction-local scope at commit or rollback. Worker and n8n have zero direct SQL access.

## Required database tests

| ID | Exercise against actual PostgreSQL runtime roles | Pass condition |
|---|---|---|
| D1 | Inspect every tenant table and role. Run read, insert, update and delete with absent, empty, malformed, A and B scopes. | All applicable policies forced. Zero foreign rows returned or changed. Invalid contexts expose nothing. |
| D2 | Alternate A, B and missing scope on a pool of one for 100 cycles including rollback, cancellation and exception. | Zero inherited access or stale actor privileges. |
| D3 | Attempt cross-tenant parent links, same-tenant wrong document pointers, orphan versions, duplicate items, mixed chunk/version, mismatched job/event and duplicate decisions. | Every invalid transaction fails by commit. Valid pair commits once. |
| D4 | Exercise bootstrap, revoked membership, forged selector, tenant-setting change with mismatched actor, worker access to a second job, stale lease and dispatcher enumeration. | Only intended identity, claim or bound target accessible. |
| D5 | Attempt audit update/delete/truncate, immutable content change and role escalation. Race last-owner removals and invitation consumption. | Zero unauthorised changes, at least one owner and one activation. |

## M1 lifecycle integrity and privileged routines · R8

Persist chapter 01 states separately with checked values, transitions and version revision. Store confirmation acknowledgement and warning revision alongside predecessor and uploader. Require both for every replacement. Lock membership, document, session and version in consistent order. Supersession and publication serialise against the same document lock. Store immutable page text separately from chunks, unique by tenant/version/page. Require composite chunk-to-page FK, ordered offsets within page, exact substring and hash, and chapter 02 count limits verified in the publication transaction. Restrict page reads like chunk reads.

For all SECURITY DEFINER entry points including bootstrap, claim and lifecycle operations use dedicated minimal non-login owners, fixed search_path of pg_catalog then pg_temp, fully schema-qualified references, static SQL and typed parameters. Revoke PUBLIC execution in the creation transaction, grant execute only to the named caller role, deny schema creation to callers and audit grants on migration. Keep service and actor lookup behind verified bindings.

RLS is defence in depth. A fully compromised trusted backend able to forge actor and tenant context can subvert context-based policies. Limit that trust through separate credentials, narrow capabilities, protected audit and revocation procedures. [PostgreSQL privileged function guidance](https://www.postgresql.org/docs/current/sql-createfunction.html)

**D6** Inventory all privileged functions after migration. Check owner, path, PUBLIC privileges, qualified references and execution grants. Under actual runtime roles exercise permitted calls, wrong-role calls and caller-controlled temporary name collisions. Require zero unexpected grants, resolutions or data access.

## Later pilot migrations

Require tenant-aware mappings from questionnaire to source and mapping revision, original questions with append-only edits, and duplicate pairs unique by ordered question IDs with reviewer disposition. Store embedding model/version/dimension per chunk and index generation. Persist retrieval sets bound to question revision, requester and job, with unique authorised chunk members. Require citation membership by composite FK through the draft’s exact set. Persist verification findings, reasons and claim references per revision, using a non-null claim index for uniqueness. Append approvals against exact revisions. Freeze export manifests with mapping, question, answer, approval and source versions plus output checksum and private generation. Test tenant isolation of vectors, tasks, citations and exports before pilot.

## B7 · Pilot storage identity persistence

Persist only qualified S3 bucket/key/VersionId tuples. The database invariant for this adapter excludes absent, empty and literal null generation IDs. Apply the application's live bucket-status gate in addition to the stored identity constraint. Store session expiry with the allocated key and retain sufficient key provenance across cleanup and recovery to preserve the no-reuse invariant. Confirmation rechecks current session state under lock before committing any domain or outbox rows.
