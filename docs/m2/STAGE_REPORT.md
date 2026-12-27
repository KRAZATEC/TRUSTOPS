STAGE: M2.1 Questionnaire contracts

STATUS: COMPLETE for the synthetic contract

CHANGES:
- [Versioned product, lifecycle, API and schema contract](v0.1.md) and [scope review](REVIEW.md).

MIGRATIONS:
- None. The baseline ends at 007_review.

TESTS RUN:
- `docker build --target identity-check --no-cache-filter identity-check --progress plain --output type=cacheonly -f t3/Dockerfile .` — PASS for inherited migrations and identity scope.
- M2.2 migration and persistence tests — NOT RUN.

SECURITY / DATA NOTES:
- Isolated PostgreSQL 18.7 and pgvector 0.8.7 fixture. Two synthetic organizations, nine identities, ten memberships, eight invitation races and 100 context cycles. T2 D1–D6 passed. These results do not qualify questionnaire persistence.

OPEN ISSUES:
- The founder authorized the M2.1–2 synthetic exception. Approval of v0.1 was received before migration work. Production and customer processing remain blocked.

EVIDENCE:
- Commit f8301f8. SHA-256 of the reviewed working copy of v0.1.md is F2EFC26E72088295D5B721AC4E5A5966BDB5486E80C89F75CDC1A78292FC9E17. All 13 required state names were present.

NEXT STAGE:
- M2.2 after contract approval. Exercise migration rollback, isolation, immutable history, replay, transitions and audit in a disposable cluster.


STAGE: M2.2 Synthetic questionnaire persistence
STATUS: COMPLETE for the isolated database fixture
CHANGES:
- Ten forced-RLS tables, scoped mutation function, immutable history, operation receipts and audit.
MIGRATIONS:
- 008_questionnaire only in questionnaire-check. Empty rollback to 007 passed. Populated rollback refused.
TESTS RUN:
- docker build --target questionnaire-check --progress plain --output type=cacheonly -f t3/Dockerfile . — first blocked by stopped engine, then FAIL InvalidForeignKey. Corrected events actor FK to memberships(org,id). Same command PASS.
SECURITY / DATA NOTES:
- No deployed grants. The lab uses synthetic metadata references.
OPEN ISSUES:
- Physical object retention and production identity qualification remain gated.
EVIDENCE:
- m2/check.py passed import/job replay and rollback, concurrent corrections, duplicate decisions, archive and restore, role and isolation checks, empty and populated downgrade cases.
NEXT STAGE:
- M2.3 synthetic XLSX preview under the expanded exception.
