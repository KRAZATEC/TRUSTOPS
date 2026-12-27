# ADR 003 · Synthetic questionnaire boundary

Following the request for approval of v0.1 at f8301f8, the founder replied “go ahead”. This authorizes the written contract for synthetic persistence. The founder then explicitly authorized M2.3–M2.8 for local synthetic development after M2.2 passes.

The founder authorized M2.1 and M2.2 synthetic development in this conversation. Approval of the [written proposal](v0.1.md) is tracked separately. The later [synthetic development authorization](../SYNTHETIC_ASSURANCE.md) extends through M6. Production and customer processing remain prohibited. No independent sign-off is recorded.

## Contract review

| Source | Resolution for the local experiment | Verification |
|---|---|---|
| [Original database §4.3](../v0.1/03_TRUSTOPS_DATABASE.md) | Use the detailed M2.1 states. The old imported state spans uploaded and mapping_required. Processing and completed split into explicit downstream stages. There are no existing questionnaire rows to convert. | Reject unknown and out-of-order states. |
| [Original security matrix](../v0.1/05_TRUSTOPS_SECURITY.md) | Reviewer and Contributor are future import roles. No public import exists in M2.2. Scope the isolated persistence harness to Owner and Security Admin until finer permissions are reviewed. | Deny all three other roles and revoked memberships. |
| [v0.5 PRD](../v0.5/01_TRUSTOPS_PRD.md) and [database](../v0.5/03_TRUSTOPS_DATABASE.md) | Retain source identity and order, append mapping and correction revisions, order duplicate IDs and cap a synthetic result at 100 positions. | Check foreign references, concurrent revision claims and duplicate decisions. |
| [v0.5 architecture](../v0.5/02_TRUSTOPS_ARCHITECTURE.md) and brief §16 | Public routes stay under /api/v1. Future service writes under /internal/v1 require audience, operation, organization and resource binding. Use UUIDs, UTC ISO-8601 times, opaque cursors, stable error codes, request IDs and v1 event envelopes with immutable event IDs. Breaking changes require a parallel version and migration window. | No deployed route, worker grant or event consumer in this slice. |

The numeric format limits are proposals for fixture design. The lab only records metadata. File validation, actual object preservation and scanner integration need later tests. The earlier evidence review rules cannot authorize an answer or questionnaire export.
