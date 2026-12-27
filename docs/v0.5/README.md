# TRUSTOPS v0.5 · Architecture decision record ADR-001

**Review required before implementation.** The founder decisions below are recorded as accepted. The detailed resolutions, limits and contracts are the architect’s proposed baseline awaiting review. No approval of the full revision has been recorded.

This pack versions the [original five specifications](../v0.1/README.md) by amendment. Read each v0.5 chapter together with its linked v0.1 baseline. The corresponding v0.5 clauses replace conflicting text, examples, diagrams and open questions. Other requirements carry forward. This record supersedes the recommendations in the [original review](../v0.1/ARCHITECTURE_REVIEW.md). All sections apply to M1 unless marked later or pilot.

## Accepted direction

- Use PDF-only M1 intake, with searchable PDFs eligible for review and clean textless PDFs retained as metadata-only NO_TEXT outcomes and exactly two synthetic organisations for validation. Each immutable document version has one evidence item. SHA-256 binds uploaded, scanned and parsed bytes.
- The FastAPI backend owns documents, jobs, authorisation and evidence in PostgreSQL. n8n receives IDs and workflow metadata only. Use a transactional outbox, idempotent operations and recoverable retries.
- Enforce application permissions, PostgreSQL row-level security and tenant-aware constraints together. Workers require explicit restricted tenant context.
- Questionnaire exports contain approved answers only.

## Decisions resolving the original review

| Gap | Resolution and consequence | Specification | Verification |
|---|---|---|---|
| C1 Draft export | Remove draft mode entirely. A missing or stale approval blocks the workbook. | [Product](01_TRUSTOPS_PRD.md) | P1 |
| C2 Review target | Create the item with the version. Review that pair, with a single final decision per version. | [Data](03_TRUSTOPS_DATABASE.md) | S4 |
| C3 Index order | Extraction produces private chunks. Approval precedes embedding. Eligibility is checked again at use. | [Product](01_TRUSTOPS_PRD.md) | P2 |
| C4 Confidential workflow content | Keep classification, retrieval, prompts, snippets and model responses in backend-controlled execution. | [Automation](04_TRUSTOPS_AUTOMATION.md) | S6 |
| C5 Access | Use five roles, verified invitations, explicit workspace selection and independent review. | [Security](05_TRUSTOPS_SECURITY.md) | S1–S2 |
| C6 Pending uploads | Reserve identity in a session. Pin bytes before confirmation and keep detected metadata separately. | [Architecture](02_TRUSTOPS_ARCHITECTURE.md) | S3–S4 |
| C7 Immutable history | Separate content, decisions and mutable processing state. A replacement invalidates prior eligibility. | [Data](03_TRUSTOPS_DATABASE.md) | S4, P1 |
| C8 Delivery | Durable backend job acceptance completes the event. Lease expiry recovers interrupted work. | [Automation](04_TRUSTOPS_AUTOMATION.md) | R1–R5 |
| C9 Missing P0 records | Persist workflow identities and later pilot mapping, duplicate, provenance, verification and export records. | [Data](03_TRUSTOPS_DATABASE.md) | R1, P1–P3 |
| C10 Freshness and erasure | Default a bounded review period, block stale use and reconcile purges after restore. | [Security](05_TRUSTOPS_SECURITY.md) | S7, P2 |
| C11 Support | Store concise reasons at P0. Require claim-level support and a human decision. | [Product](01_TRUSTOPS_PRD.md) | P2 |
| C12 File outcomes | Use explicit PDF limits and terminal outcomes. Keep separate pilot coverage by format. | [Product](01_TRUSTOPS_PRD.md) | S3, P3 |

## Earlier review decisions carried forward

The following findings were addressed by v0.3 and carry forward. Earlier C1–C12 IDs and recovery tests R1–R5 retain their original meanings. Review recommendations below use the prefix Review to disambiguate them.

| Review | Disposition and change from v0.2 | Evidence required |
|---|---|---|
| B1 | M1 option (a). Immediate invalidation requires a separate privileged action. Only Owner or Security Admin can stage and confirm a replacement. Reviewer and Contributor retain new-document intake. This avoids delegated handoff of another user’s session. | [Matrix](05_TRUSTOPS_SECURITY.md), V1 |
| B2 | M1 removes the client generation field. Resolve immutable storage identity independently. | [API](02_TRUSTOPS_ARCHITECTURE.md), V2 |
| B3 | M1 specifies a bounded worker page envelope and deterministic backend chunking. | [API](02_TRUSTOPS_ARCHITECTURE.md), V3 |
| B4 | M1 centralises all state transitions and access predicates. | [Lifecycle](01_TRUSTOPS_PRD.md), V4 |
| Review R5 | M1 pins synthetic service versions. Qualify storage and scanner before intake. | [Plan](06_MILESTONE_1.md), V5 |
| Review R6 | M1 NO_TEXT permits metadata inspection only. | [Product](01_TRUSTOPS_PRD.md), V4 |
| Review R7 | Pilot dual-control owner recovery. M1 resets synthetic fixtures. | [Security](05_TRUSTOPS_SECURITY.md), P4 |
| Review R8 | M1 hardens every privileged routine and records the trusted-backend boundary. | [Database](03_TRUSTOPS_DATABASE.md), D6 |
| Review R9 | M1 caps requests, responses and deadlines and expands telemetry tests. | [API](02_TRUSTOPS_ARCHITECTURE.md), V6 |
| Review R10 | M1 fixes three decisions and final pointers. | [Plan](06_MILESTONE_1.md), fixture |
| Review R11 | M1 measures end-to-end lease capacity with reserve. No implicit extension. | [Recovery](04_TRUSTOPS_AUTOMATION.md), V7 |
| Review R12 | Pilot adds verified closure, holds, purge receipts and backup reconciliation. | [Security](05_TRUSTOPS_SECURITY.md), P5 |

## Review decisions carried forward

| Finding | Disposition | Evidence |
|---|---|---|
| B5 | Structural and safety checks determine acceptance. The backend classifies accepted extraction as searchable or NO_TEXT. NO_TEXT exposes allowed metadata only. | [Product](01_TRUSTOPS_PRD.md), PDF-01–08 |
| B6 | Instantiate every tenant-role pair. The same principal is Contributor in A and Viewer in B. | [Milestone plan](06_MILESTONE_1.md), ROLE-01–04 |
| Review D1 | Keep the pinned MinIO build for isolated synthetic qualification. Propose managed Amazon S3 general purpose buckets for pilot qualification. | [Dependencies](07_DEPENDENCY_DECISIONS.md), STOR-01–07 |
| Review D3 | Compare pypdf 7.4.2 and 7.0.1 on the same full PDF corpus before selecting either. | [Dependencies](07_DEPENDENCY_DECISIONS.md), PDF-01–14 |

## v0.5 decisions

The [v0.4 specification pack](../v0.4/README.md) remains the archived review record. The v0.4 review confirmed the B5 and B6 resolutions and left T0 open. Its B7 and D2 findings are addressed in this revision for approval.

| Finding | Resolution proposed for approval | Required qualification |
|---|---|---|
| B7 · Pilot storage immutability | Require S3 bucket versioning Enabled and a real non-null object VersionId. Restrict versioning administration, monitor drift, and fail closed. Enforce conditional PUT at the bucket and tie signed capabilities to session expiry and never-reused keys. | [Architecture contract](02_TRUSTOPS_ARCHITECTURE.md), [storage tests](08_ACCEPTANCE_MATRIX.md) STOR-01–13 before pilot approval |
| D2 · n8n comparison | Compare stable v3 3.7.6 with maintenance v2 2.50.20. Resolve both official image digests and provenance during T1. Selection depends on passing qualification. | [Dependency record](07_DEPENDENCY_DECISIONS.md), [workflow tests](08_ACCEPTANCE_MATRIX.md) N8N-01–04 and inherited recovery tests |

The [changelog](09_CHANGELOG.md) records the v0.4-to-v0.5 changes. The [acceptance matrix](08_ACCEPTANCE_MATRIX.md) defines required evidence. Track open items in the [risk register](10_REMAINING_RISKS.md).

## T0 approval record

**T0 is open.** The founder and an independent engineering/security reviewer must explicitly approve this revision before implementation. Record reviewer name, date, exact revision, exceptions and disposition. The conditional review of v0.4 leaves v0.5 approval pending. Dependency selections require compatibility, regression and security evidence during qualification after T0. Pilot processing requires separate release approval.

| Reviewer | Date | Revision | Exceptions | Disposition |
|---|---|---|---|---|
| Founder | — | v0.5 | Pending review | Open |
| Independent engineering/security reviewer | — | v0.5 | Pending review | Open |
