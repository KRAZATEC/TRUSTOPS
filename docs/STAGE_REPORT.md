# Engineering record

STAGE: M0.1 Repository audit

STATUS: PARTIAL

CHANGES:
- Indexed tracked files and source declarations. Mapped 40 original PRD rows and 49 stages. Added four n8n references after the initial inventory.

MIGRATIONS:
- None.

TESTS RUN:
- `git status -sb` — PASS on initial main.
- `git diff --check` — PASS for the tracked changes inspected.
- Full clean deployment and manual clause review — NOT RUN.

SECURITY / DATA NOTES:
- The inventory used tracked files. No private directory or operational volume was copied.

OPEN ISSUES:
- Manual review of unused paths, duplicate logic, route bounds and historical amendments remains open.

EVIDENCE:
- [Snapshot](PROJECT_STATUS.md), audit commit 19a38fa. In-memory Node inspection parsed 102 JSON files and matched 53 manifest hashes.

NEXT STAGE:
- M0.2 scope reconciliation and independent review.

---

STAGE: M1.1 Storage policy checks in the synthetic development environment

STATUS: PARTIAL

CHANGES:
- Added startup and request-time versioning and policy checks. Restricted the fixture exemption to the named loopback lab.

MIGRATIONS:
- None. Existing enabled environments need the [profile and policy fingerprint](../t6/README.md#verification). Disable intake before rollback.

TESTS RUN:
- `docker build --target policy-check --progress plain --output type=cacheonly -f t3/Dockerfile .` — PASS
- `docker build --target intake-check --no-cache-filter intake-check --progress plain --output type=cacheonly -f t3/Dockerfile .` — PASS

SECURITY / DATA NOTES:
- The first check mocks policy responses. The second uses an empty PostgreSQL cluster and a synthetic store. No cloud resource or customer document was used.

OPEN ISSUES:
- No live S3 qualification. Policy semantics, separate identities, drift alert and recovery, cleanup freeze and pilot browser coverage remain open. Earlier T9 runs predate this change.

EVIDENCE:
- [Policy assertions](../t9/policy_check.py) passed startup, versioning and drift checks. [Intake assertions](../t6/test_intake.py) passed generation, integrity, revocation and retry checks.

NEXT STAGE:
- Exercise the approved synthetic provider configuration and record STOR evidence before selection.
