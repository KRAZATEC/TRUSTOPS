# TRUSTOPS status at 6d1a6bf

**Subsequent development** · [M2 stage report](m2/STAGE_REPORT.md). The founder approved the synthetic contract and expanded the exception through M6. See the [synthetic assurance report](ASSURANCE_REPORT.md). The snapshot below predates that work. M1 and customer release remain blocked.

The initial main branch was clean. The M0.1 inventory covered 307 tracked paths, parsed 102 JSON files and verified the 53 candidate SHA-256 entries. Private directories are ignored. [Inventory](REPOSITORY_INVENTORY.md) · [Requirements](REQUIREMENT_TRACEABILITY.md) · [Roadmap](PRODUCT_ROADMAP.md) · [Backlog](IMPLEMENTATION_BACKLOG.md) · [Decisions](OPEN_RISKS_AND_DECISIONS.md)

M0.1 is partial pending clean reproduction and manual review of reachability, duplicated logic, request bounds and all inherited clauses. M0.2–5 are open. M1 has synthetic integration evidence. No stage has recorded independent security qualification or pilot approval. At this baseline M2–6 had proposed requirements only.

| Stage | Implementation and migration | Verification and remaining gap |
|---|---|---|
| T0 | [v0.5](v0.5/README.md) | Detailed review pending |
| T1 | [Private lab](../t1/compose.yaml) | [Qualification](../t1/QUALIFICATION.md) pending provider and workflow decisions |
| T2 | [001 identity](../t2/migrations/versions/001_identity.sql) | [Tenant tests](../t2/verify.py) · live identity review open |
| T3 | [API](../t3/api.py), [002 workspace](../t3/002_workspace.py), [UI](../t3/app.tsx) | [Browser](../t3/browser.cjs) · combined MFA rehearsal open |
| T4 | [003 evidence](../t4/003_evidence.sql) | [Persistence](../t4/verify.py) · hold and deletion open |
| T5 | [004 delivery](../t5/004_delivery.sql), WF-16 | [Lease tests](../t5/test_delivery.py) · deployed restart tests open |
| T6 | [005 intake](../t6/005_intake.sql), [adapter](../t6/storage.py), WF-01 | [Intake](../t6/test_intake.py) · bucket policy and pilot IAM open |
| T7 | [006 extraction](../t7/006_extraction.sql), WF-02 | [Extraction](../t7/test_extraction.py) · parser selection pending |
| T8 | [007 review](../t8/007_review.sql) | [Review](../t8/test_review.py) · evidence decisions only |
| T9 | [Verifier](../t9/Verify.ps1) | [Reference](../t9/requalification/summary.csv) and [candidate](../t9/candidate/results.csv) runs · V7 and combined deployments open |

The original plan still names v0.3. Use v0.5 with inherited v0.1 clauses for review. T1's stale scanner observation predates the successful snapshot 28223 checks. The candidate storage runs used a patched derivative and a reference PostgreSQL fixture. Neither the separate Alpine database check nor the Node workflow fixtures prove a combined deployment.
