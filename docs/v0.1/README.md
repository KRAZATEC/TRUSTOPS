# TRUSTOPS — Specification Pack

**Version:** 0.1  
**Prepared:** 26 December 2026  
**Purpose:** Source-of-truth documents for the first implementation cycle.

## Documents

1. `01_TRUSTOPS_PRD.md` — Product requirements, personas, MVP scope, business rules and acceptance criteria.
2. `02_TRUSTOPS_ARCHITECTURE.md` — System components, data flows, API catalogue, deployment and architectural decisions.
3. `03_TRUSTOPS_DATABASE.md` — Entity model, core tables, tenant isolation, RLS and migration guidance.
4. `04_TRUSTOPS_AUTOMATION.md` — n8n workflow catalogue, event contracts, retry/idempotency and operational requirements.
5. `05_TRUSTOPS_SECURITY.md` — Threat model, privacy, security controls, testing scenarios and production release gates.

## Recommended use with GPT-6.3 Astra / Codex

1. Create a private repository named `trustops-platform`.
2. Copy these five Markdown files and this README into a top-level `/docs` directory.
3. Ask Astra to read all five documents before proposing or changing architecture.
4. Ask Astra to identify contradictions, ambiguities, missing decisions and implementation risks. Do not ask it to start coding until these have been reviewed.
5. Resolve the open decisions listed in the documents, especially authentication, hosting region, data retention, AI provider terms, n8n licensing and file-processing controls.
6. Implement one milestone at a time with tests and a written change summary.

## Master instruction for Astra

You are the principal engineer for TRUSTOPS. The files in `/docs` are the current product and architecture source of truth. Read all five documents before making implementation changes. First produce a consistency review that identifies contradictions, missing requirements, risky assumptions and decisions that need founder approval. Do not silently change the product scope, security model, database tenancy model, API contracts or workflow responsibilities. Keep FastAPI/PostgreSQL as the source of truth and n8n as orchestration only. Treat model outputs and uploaded documents as untrusted. Preserve human approval before external use. After the review, propose a small, testable implementation plan for Milestone 1. Do not implement the whole product in one change.

## Status and limitations

These are draft engineering specifications, not a certified security design, legal opinion, final cloud architecture or proof of regulatory compliance. Confirm current provider terms, licensing, privacy obligations, security requirements and infrastructure availability before production use. Resolve all TODOs and open decisions with the founder and qualified professionals where required.
