# TRUSTOPS · v0.2 · Milestone 1 delivery and acceptance

[ADR-001](README.md) · **Planning only. T0 is pending.** No implementation task starts before review of the decision record and all revised specifications.

## Dependency order

| Task | Depends on | Work and exit evidence |
|---|---|---|
| T0 Review | — | Founder and engineering/security reviewers record disposition for ADR-001 and 01–06. Resolve requested changes and record release to start M1. |
| T1 Environment | T0 | Pin local services, test identity configuration, versioned private storage, scanner, n8n, PostgreSQL/pgvector and secrets. Demonstrate repeatable clean start, private networks and synthetic-only inputs. |
| T2 Identity and tenancy | T1 | Migrate users, memberships, invitation, key and audit records. Add bootstrap routines, RLS and grants. Exercise D1–D5 on introduced tables. |
| T3 Workspace API and UI | T2 | Deliver login, creation, switching, invites, member controls and access checks. Pass S1 and applicable S2 cases. |
| T4 Evidence persistence | T2 | Migrate sessions, immutable versions, one-to-one items, observations, chunks and decisions. Validate composite references, state transitions, concurrency and rollback. |
| T5 Delivery foundation | T4 | Migrate event, job, workflow and attempt records. Establish scoped service auth, claim/retry contracts, operator view and WF-16 first. Exercise retry budgets and lease expiry on synthetic records. |
| T6 Intake | T3, T4, T5 | Build constrained upload, digest verification, confirmation transaction and WF-01. Pass R1, R2 and invalid binding tests. |
| T7 Extraction | T5, T6 | Connect WF-02, restricted worker, scan, isolated PDF parser and atomic publication. Pass S3, S5 and R3–R5. |
| T8 Review | T3, T7 | Expose current and prior metadata, page inspection, download, replacement, independent decisions and audit. Pass S2 and S4. |
| T9 Release evidence | T8 | Run cleanup and restore drill, complete D1–D5, S1–S7 and R1–R5 on final schema. Record scans, results, exceptions and operator recovery procedure. |

## M1 acceptance

Use exactly two synthetic organisations. Create one valid two-page PDF per organisation with distinct page markers. Replace A’s version once. Demonstrate one approval and one rejection by independent reviewers. Trace each confirmation through event, job, attempt, scan, extraction and review using safe identifiers.

- Require three committed versions and three evidence items in the clean demonstration, one successful logical job per version, matching SHA-256 and byte counts at all three stages, and correct page markers on every extracted page. Run failure fixtures separately.
- Require 100% pass of [D1–D5](03_TRUSTOPS_DATABASE.md), [S1–S7](05_TRUSTOPS_SECURITY.md) and [R1–R5](04_TRUSTOPS_AUTOMATION.md). Require zero tenant leaks, duplicate publications, unresolved integrity mismatches or leaked secrets. Verify no external AI calls or questionnaire submissions.
- Repeat from a clean environment twice. Record exact commands, versions, fixture hashes, expected and actual counts, timing, redacted traces, migration and restore evidence, secret/dependency/container scan results and remaining risks. Any failed mandatory case blocks M1 acceptance. These are future tests.

## Pilot carry-forward tests

| ID | Required before customer pilot |
|---|---|
| P1 | Exercise question correction, mapping change, edited answers, stale sources, missing decisions and mixed revision exports. Zero draft or stale answers released. Each exported row resolves to an exact active approval. Verify authorised download and literal spreadsheet cells. |
| P2 | Use two-tenant keyword/vector fixtures with stale, unapproved, narrower, conflicting, injected and fabricated citation cases. Zero cross-tenant results and zero unsupported affirmative answers in the controlled set. Every citation resolves to the authorised retrieved version and every revision has a support reason. |
| P3 | Exercise PDF, DOCX, XLSX and CSV evidence plus XLSX, CSV and searchable PDF questionnaires under the carried-forward pilot scope. Verify rejection boundaries, mapping, order, duplicate disposition and source provenance for every fixture. |

Pilot readiness additionally requires the original PRD end-to-end test, all P0 workflows and Security gates A–D. M1 completion authorises no customer processing.
