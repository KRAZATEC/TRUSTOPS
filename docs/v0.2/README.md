# TRUSTOPS v0.2 · Architecture decision record ADR-001

**Review required before implementation.** The founder decisions below are recorded as accepted. The detailed resolutions, limits and contracts are the architect’s proposed baseline awaiting review. No approval of the full revision has been recorded.

This pack versions the [original five specifications](../v0.1/README.md) by amendment. Read each v0.2 chapter together with its linked v0.1 baseline. The corresponding v0.2 clauses replace conflicting text, examples, diagrams and open questions. Other requirements carry forward. This record supersedes the recommendations in the [original review](../v0.1/ARCHITECTURE_REVIEW.md). All sections apply to M1 unless marked later or pilot.

## Accepted direction

- Use text-searchable PDF only for M1 intake and exactly two synthetic organisations for validation. Each immutable document version has one evidence item. SHA-256 binds uploaded, scanned and parsed bytes.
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

## Review gate

Read the [task dependencies and acceptance plan](06_MILESTONE_1.md) last. Reviewers should record name, date, revision, exceptions and disposition for this record and chapters 01–06. Resolve requested changes in the affected contracts before starting implementation. Current disposition for all seven documents is **pending review**.

The PDF decision is interpreted in the context of the reviewed M1 proposal. The broader v0.1 pilot formats remain future scope. Independent review, complete-workbook export, freshness periods, local limits, service protocol and queue selection are design resolutions for review. The synthetic profile explicitly defers production vendor selection, commercial terms and customer retention schedules until their respective pilot gates.
