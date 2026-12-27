# TRUSTOPS · v0.5 · Milestone 1 delivery and acceptance

[ADR-001](README.md) · **Planning only. T0 is pending.** No implementation task starts before review of the decision record and all revised specifications.

## Dependency order

| Task | Depends on | Work and exit evidence |
|---|---|---|
| T0 Review | — | Founder and engineering/security reviewers record disposition for ADR-001 and 01–10. Review the entire v0.5 pack, resolve blocking findings and record explicit founder and independent approval to start M1. |
| T1 Environment | T0 | Qualify local storage and the stable n8n comparison candidates, resolve official image digests and record provenance and attestation evidence, and configure test identity, scanner, PostgreSQL/pgvector and secrets. Demonstrate repeatable clean start, private networks and synthetic-only inputs. |
| T2 Identity and tenancy | T1 | Migrate users, memberships, invitation, key and audit records. Add bootstrap routines, RLS and grants. Exercise D1–D6 on introduced tables. |
| T3 Workspace API and UI | T2 | Deliver login, creation, switching, invites, member controls and access checks. Pass S1 and applicable S2 cases. |
| T4 Evidence persistence | T2 | Migrate sessions, immutable versions, one-to-one items, observations, chunks and decisions. Validate composite references, state transitions, concurrency and rollback. |
| T5 Delivery foundation | T4 | Migrate event, job, workflow and attempt records. Establish scoped service auth, claim/retry contracts, operator view and WF-16 first. Exercise retry budgets and lease expiry on synthetic records. |
| T6 Intake | T3, T4, T5 | Build constrained upload, digest verification, confirmation transaction and WF-01. Pass R1, R2 and invalid binding tests. |
| T7 Extraction | T5, T6 | Qualify both parser candidates on the full PDF corpus before selecting the M1 parser. Connect WF-02, restricted worker, scan, isolated parser and atomic publication after selection. Pass S3, S5 and R3–R5. |
| T8 Review | T3, T7 | Expose current and prior metadata, page inspection, download, replacement, independent decisions and audit. Pass S2 and S4. |
| T9 Release evidence | T8 | Run cleanup and restore drill, complete D1–D6, S1–S7, R1–R5 and V1–V7 on final schema. Record scans, results, exceptions and operator recovery procedure. |

## M1 service pins · R5

These are local qualification inputs for T0 review. The workflow and parser entries are comparison candidates. Record resolved artifact digests, source build inputs, architecture and scan results at T1 before qualification. Do not float tags or silently substitute releases.

| Component | Local version | Qualification |
|---|---|---|
| Database | [PostgreSQL 18.7](https://www.postgresql.org/support/versioning/) with [pgvector 0.8.7](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md) | Verify extension load, grants and actual pool behaviour |
| Private storage | [MinIO RELEASE.2025-10-15T17-29-55Z](https://github.com/minio/minio/releases) source build | Archived upstream. Synthetic isolated use only, subject to V5 and dependency review |
| Scanner | [ClamAV 1.5.5](https://github.com/Cisco-Talos/clamav/releases) | Separate signature updater, record signature version and date |
| Identity | [Keycloak 26.8.4](https://github.com/keycloak/keycloak/releases) | Synthetic realm, MFA and issuer checks |
| Mail | [Mailpit 1.35.1](https://github.com/axllent/mailpit/releases) | Captured local mail only, relay disabled |
| Workflows | n8n 3.7.6 stable v3 and 2.50.20 maintenance v2 | Qualify both official images by digest, pass N8N-01–04 and R1–R5, then record selection under the [dependency record](07_DEPENDENCY_DECISIONS.md) |
| Parser | pypdf 7.4.2 and 7.0.1 | Compare wheel hashes on the full PDF corpus under the [dependency record](07_DEPENDENCY_DECISIONS.md) |

## M1 acceptance

Use exactly two synthetic organisations. Each source is a distinct two-page confidential searchable PDF effective immediately, with a unique short marker on each page. Provision these active memberships explicitly. Use the same immutable OIDC subject for Shared-Contributor-Viewer in both tenants. All other identifiers represent separate principals. Run the three-version demonstration sequentially.

| Role | Organisation A | Organisation B |
|---|---|---|
| Owner | A-Owner | B-Owner |
| Security Admin | A-Security-Admin | B-Security-Admin |
| Reviewer | A-Reviewer | B-Reviewer |
| Contributor | Shared-Contributor-Viewer | B-Contributor |
| Viewer | A-Viewer | Shared-Contributor-Viewer |

Use B-Owner for setup. Apply the full S2 matrix to each tenant separately. Seed role/action scenarios independently from the three-version demonstration. Reset fixture state between scenarios without changing any principal's assigned role.

| Step | Action | Expected state |
|---|---|---|
| 1 | Shared-Contributor-Viewer acting in A uploads and confirms A v1. A-Reviewer approves after clean extraction. | A points to approved v1. |
| 2 | B-Contributor uploads and confirms B v1. B-Reviewer approves after clean extraction. | B points to approved v1. |
| 3 | A-Owner reserves and confirms A v2 with acknowledgement. A-Reviewer rejects after clean extraction. | A points to rejected v2. A v1 remains historically approved and superseded. B stays on approved v1. |

Require two approvals and one rejection. Authorised tenant readers retain version metadata, predecessor links and decision summaries. Only tenant Owner/Admin see full audit. Neither A source is downloadable. B-Reviewer can download B v1. No cross-tenant source access. Trace each confirmation through event, job, attempt, scan, extraction and review using safe identifiers.

- Require three committed versions and three evidence items in the clean demonstration, one successful logical job per version, matching SHA-256 and byte counts at all three stages, and correct page markers on every extracted page. Run failure fixtures separately.
- Require 100% pass of [D1–D6](03_TRUSTOPS_DATABASE.md), [S1–S7](05_TRUSTOPS_SECURITY.md), V1–V7 and [R1–R5](04_TRUSTOPS_AUTOMATION.md). Require zero tenant leaks, duplicate publications, unresolved integrity mismatches or leaked secrets. Verify no external AI calls or questionnaire submissions. Require passing M1 rows from the [additional acceptance matrix](08_ACCEPTANCE_MATRIX.md) and signed dependency selection records.
- Repeat from a clean environment twice. Record exact commands, versions, fixture hashes, expected and actual counts, timing, redacted traces, migration and restore evidence, secret/dependency/container scan results and remaining risks. Any failed mandatory case blocks M1 acceptance. These are future tests.

## Additional M1 tests

| ID | Exercise | Pass criterion |
|---|---|---|
| V1 | Try first upload and replacement with each role, omitted warning, lost privileges between reservation and confirmation, and stale predecessor. | Exactly the matrix permissions. Denied requests leave pointer and prior eligibility intact. Every successful replacement has an acknowledgement audit. |
| V2 | Supply forged, stale and foreign generation fields. Omit generation on a valid confirmation. Simulate absent provider ID, delete marker, competing generations, swapped object, checksum or size mismatch. | Unknown fields rejected. Valid omission pins only the independently resolved generation. Zero incorrect pins or jobs. |
| V3 | Test every byte, scalar, page, metadata and chunk boundary, multibyte text, duplicate keys, gaps and blank pages. Include 2,001 scalar page and 100 pages of 20,000 scalars. | Two chunks of 2,000 and 1 for first example, 1,000 chunks for second. Exact reconstruction for nonblank pages. Invalid or over-limit input publishes zero partial records. Reject worker-supplied chunk arrays. |
| V4 | Exercise each lifecycle row, both sides of date boundaries and forbidden transitions including approval after supersession and download of NO_TEXT. | Every state, audit and action predicate matches chapter 01. Zero stale/blocked grants or approvals. |
| V5 | Test private access, parallel conditional PUTs, checksum metadata, version-specific reads and exact deletion retaining an unrelated generation. Refresh scanner via isolated updater, then disconnect it. | One successful create, zero public reads, verified digest and exact cleanup. Scanner has verified signatures updated within 24 hours. Missing/stale definitions fail closed. Parser has zero egress. Any unsupported guarantee blocks intake. |
| V6 | Exercise each transport limit at and above cap, delayed responses and trace canaries including credentials, email, filename, page results and grants. | All caps and deadlines enforced. No partial publications, duplicate effects or leaked markers. |
| V7 | Run 20 jobs each at concurrency one and two per tenant using maximum-size valid fixtures, both tenants active, including scheduling jitter. Simulate expired leases separately. | Record stage timings, p95 and maximum. Every healthy attempt commits within 105 seconds, zero unintended expiry, zero stale writes. Block acceptance on breach. |

## Pilot carry-forward tests

| ID | Required before customer pilot |
|---|---|
| P1 | Exercise question correction, mapping change, edited answers, stale sources, missing decisions and mixed revision exports. Zero draft or stale answers released. Each exported row resolves to an exact active approval. Verify authorised download and literal spreadsheet cells. |
| P2 | Use two-tenant keyword/vector fixtures with stale, unapproved, narrower, conflicting, injected and fabricated citation cases. Zero cross-tenant results and zero unsupported affirmative answers in the controlled set. Every citation resolves to the authorised retrieved version and every revision has a support reason. |
| P3 | Exercise PDF, DOCX, XLSX and CSV evidence plus XLSX, CSV and searchable PDF questionnaires under the carried-forward pilot scope. Verify rejection boundaries, mapping, order, duplicate disposition and source provenance for every fixture. |
| P4 | Exercise disabled sole owner, single-operator attempt, expired approval, identity mismatch and valid dual-control recovery. Only the authorised case succeeds once with notifications, immutable audit and access review. |
| P5 | Test non-owner closure, replay, hold/release, downstream failure, backup restoration and completion. No premature purge or false completion. Verify every receipt and customer confirmation. |

Record hardware model, memory, OS, Docker CPU/RAM allocation, storage medium, service versions and background load before V7. Keep the approved 105-second target. If local capacity is insufficient, document the cause and repeat on a reviewed environment.

Pilot Amazon S3 qualification requires STOR-01–13 in the approved configuration, including the React browser path. These pilot-specific tests are separate from the synthetic MinIO gate. Pilot readiness additionally requires the original PRD end-to-end test, all P0 workflows and Security gates A–D. M1 completion authorises no customer processing.
