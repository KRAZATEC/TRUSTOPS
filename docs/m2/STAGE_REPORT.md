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

---

STAGE: M2.3–M2.5 Synthetic source previews

STATUS: PARTIAL

CHANGES:
- [Workbook restrictions](../../m2/workbook.py), [CSV reader](../../m2/tabular.py) and [sealed preview](../../m2/preview.py). The PDF preview preserves whole pages with uncertain boundaries. CSV requires UTF-8 and comma delimiters. The XLSX reader supports a narrow text-oriented subset.

MIGRATIONS:
- None.

TESTS RUN:
- `docker build --target questionnaire-formats --progress plain --output type=cacheonly -f t3/Dockerfile .` — PASS for all three fixture groups.

SECURITY / DATA NOTES:
- Controlled scan verdicts, sealed input, network disabled and restricted subprocesses. Synthetic fixtures only. The browser admits exact generated sample bytes. No arbitrary upload processing.

OPEN ISSUES:
- Actual scanner and private object retention integration, larger malformed workbook corpus and independent format review. Extended spreadsheet features and OCR are unsupported.

EVIDENCE:
- [Format checks](../../m2/formats_check.py) and [sample generators](../../m2/samples.py).

NEXT STAGE:
- Review mapping and source fidelity in the fixture UI.

---

STAGE: M2.6–M2.8 Mapping, corrections and browser rehearsal

STATUS: PARTIAL

CHANGES:
- [Fixture server](../../m2/lab.py) and [browser UI](../../m2/lab.html) support title and column selection, filtering, correction, add, split, merge, reorder, exclusion, duplicate disposition, taxonomy suggestions, options and history. Structural edits retain original question references. Import operation IDs are deterministic per form.

MIGRATIONS:
- Extended the unreleased fixture revision 008 with layout snapshots and decision reasons. Recreate the disposable database for this version. Never apply over a populated earlier trial.

TESTS RUN:
- `docker build --target questionnaire-check --progress plain --output type=cacheonly -f t3/Dockerfile .` — PASS with eleven forced RLS tables.
- `docker build --target questionnaire-browser --progress plain --output type=cacheonly -f t3/Dockerfile .` — first FAIL on the accessible Status label. Added explicit labels. Rerun PASS including the actual sample file controls for XLSX, CSV and PDF.

SECURITY / DATA NOTES:
- Run from repository root on Linux amd64 Docker. The target starts an ephemeral server inside the build, drives Chromium and exits. No host ports. Only a generated owner session is exercised through HTTP. This harness uses a privileged fixture connection with a local role switch. It is unsuitable for deployment. The ordinary migration target ends at 007.

OPEN ISSUES:
- Full workspace identity integration, multi-user UI checks, complete keyboard and assistive technology review, configurable tenant response policies, required flags and import options, multi-sheet consolidation, downstream answer invalidation and final M2 acceptance remain open. History shows successive layouts. Source bytes exist only for the life of the lab.

EVIDENCE:
- [Browser assertions](../../m2/browser.cjs) covered denied anonymous access, equivalent and changed import replays, stale edits, seven retained layout snapshots, duplicate reason, archive/restore and horizontal overflow at 375 px. [Database assertions](../../m2/check.py) cover separate tenant and concurrency cases.

NEXT STAGE:
- Close the remaining M2 integration and review gaps. The subsequent [assurance rehearsal](../ASSURANCE_REPORT.md) records the wider synthetic authorization through M6, the replacement of privileged HTTP database access and follow-up tests. Production processing remains prohibited.
