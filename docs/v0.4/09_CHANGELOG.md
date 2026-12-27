# TRUSTOPS · v0.3 to v0.4 changelog

[ADR](README.md) · [v0.3](../v0.3/README.md)

| Area | v0.4 change | Review source |
|---|---|---|
| PRD, API and Security | Accept structurally valid, clean, in-limit PDFs independently of text presence. Classify all-blank as metadata-only NO_TEXT and preserve original page positions on mixed documents. Extend deny checks to indexing and retrieval. | B5 |
| Milestone and acceptance | Explicit ten role memberships across nine principals. Independently test the complete action matrix in both organisations and verify switching with the shared subject. | B6 |
| Dependencies | Isolated MinIO only. Nominate versioned Amazon S3 for pilot. Specify provider behaviour tests and head-to-head n8n and pypdf qualification before selection. | Review D1–D3 |
| PDF safety | Enumerate prohibited active features and allow inert HTTP(S) link annotations. Add per-feature fixture expectations. | Review R1 |
| Replacement UX | Keep immediate supersession under privileged confirmation. Explain loss of eligible prior evidence and absence of automatic rollback in the acknowledgement. | Review R2 |
| Worker encoding | Define direct UTF-8 for non-ASCII scalars and test maximum legal escaping against the wire limit. | Review R3 |
| Capacity | Capture benchmark host, Docker allocation and workload conditions. Preserve approved commit target and document environment-specific failures. | Review R4 |
| Release governance | Require separate pilot provider, commercial, privacy, recovery and security evidence. T0 remains open. | Review R5 |

B1–B4 carry forward from v0.3, including privileged replacement, server-resolved generation identity, bounded worker results and a normative lifecycle. Database and Automation chapters carry their prior contracts forward. Earlier packs are archived unchanged.
