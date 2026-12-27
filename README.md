# TRUSTOPS

[Project audit](docs/PROJECT_STATUS.md) · [Full roadmap](docs/PRODUCT_ROADMAP.md) · [Implementation backlog](docs/IMPLEMENTATION_BACKLOG.md)

[Synthetic questionnaire lab](docs/m2/STAGE_REPORT.md) · [M2.1 contract](docs/m2/v0.1.md) · [Exception scope](docs/m2/REVIEW.md)

**Release on hold** · Synthetic development through M6 · [Rehearsal results and gaps](docs/ASSURANCE_REPORT.md)

<details>
<summary>Run the questionnaire and assurance rehearsal</summary>

From the repository root with Linux amd64 Docker and BuildKit, run the following targets. Dependencies may need downloading. Each test step runs with networking disabled.

```sh
docker build --target questionnaire-check --progress plain --output type=cacheonly -f t3/Dockerfile .
docker build --target questionnaire-formats --progress plain --output type=cacheonly -f t3/Dockerfile .
docker build --target questionnaire-browser --progress plain --output type=cacheonly -f t3/Dockerfile .
```

The final target drives Chromium against a temporary FastAPI and PostgreSQL instance. It imports generated files, validates citations, separates author and reviewer, checks an XLSX download, then changes a source and checks both questionnaires. It exits without exposing a port. Add `--no-cache-filter questionnaire-browser` to the final build to repeat a cached rehearsal.

[Session and data boundaries](docs/SYNTHETIC_ASSURANCE.md) · [Browser scenarios](m2/browser.cjs) · [Review commands](m2/workflow.py) · [Daily worker](m2/jobs.py)

</details>

**Private PDF evidence intake and review** · Milestone 1

[Run the workspace](#run-the-workspace) · [Follow a PDF](#follow-a-pdf) · [Explore the code](#explore-the-code) · [Review the evidence](#review-the-evidence)

TRUSTOPS lets a contributor submit a PDF, lets a reviewer inspect its extracted pages, and records which version was approved or rejected. Each organization has its own membership, permissions and evidence history. This milestone uses synthetic data only.

## Follow a PDF

```mermaid
flowchart LR
  A[Contributor] --> B[Reserve upload]
  B --> C[Private object store]
  C --> D[Confirm version and SHA-256]
  D --> E[Transactional outbox]
  E --> F[Backend job]
  F --> G{Scan and parse}
  G -->|Clean text| H[Review pages]
  G -->|No text| I[Metadata only]
  G -->|Unsafe| J[Quarantine]
  H --> K[Approve or reject version]
```

<details>
<summary><strong>Try the two-organization walkthrough</strong></summary>

Open the [recorded demonstration](t9/QUALIFICATION.md#clean-demonstration). Organization A approves version 1, then uploads a replacement that a reviewer rejects. Organization B approves its own version 1. Before expanding the answer, decide which sources a reviewer should be able to download.

<details>
<summary>Reveal the expected outcome</summary>

Only B’s authorized reviewer can download B’s current approved source in this scenario. A’s first version has been superseded and its replacement rejected. Both A versions keep their decision history. Inspect the [review rules](t8/README.md) and [browser and recovery transcript](t9/candidate/release-check-03cc170a47a44e9788aec5e20dcfd2c0.json).

</details>
</details>

## Run the workspace

Use Docker Desktop in Linux mode and PowerShell 7. From the repository root, start the workspace lab.

```powershell
docker compose -f t3/compose.yaml up -d --build
docker compose -f t3/compose.yaml ps -a
```

Once initialization and migrations exit successfully, open the [workspace](https://localhost:8443) and [local mailbox](http://localhost:8025). Follow the [sign-in guide](t3/README.md) for the local certificate, synthetic registration and OTP setup. The workspace lab covers identity and membership. The PDF flow runs in isolated fixtures.

<details>
<summary>Stop the workspace</summary>

```powershell
docker compose -f t3/compose.yaml down
```

</details>

<details>
<summary>Reproduce the candidate checks</summary>

Read the [infrastructure runbook](t9/INFRASTRUCTURE.md#reproduction) first. Use a fresh checkout because the report commands regenerate evidence. Docker needs network access to retrieve dependencies and signatures. Run the jobs sequentially.

```powershell
.\t9\BuildCandidates.ps1
.\t9\Verify.ps1 -ReviewMinio -Targets storage-check,provider-check,release-check
.\t9\Verify.ps1 -ReviewMinio -Targets extraction-check -Refresh
.\t9\Scan.ps1 -SecretsOnly -Candidate
.\t9\CandidateReport.ps1
```

The final command writes the reports and returns an error while infrastructure findings remain open. See [requalification](t9/README.md) for the separate capacity procedure.

</details>

## Explore the code

| Area | Entry points |
|---|---|
| Infrastructure and identity | [T1 lab](t1/README.md) · [T2 migrations](t2/README.md) · [T3 workspace](t3/README.md) |
| Evidence and delivery | [T4 persistence](t4/README.md) · [T5 delivery](t5/README.md) · [T6 intake](t6/README.md) |
| Processing and decisions | [T7 extraction](t7/README.md) · [T8 review](t8/README.md) |
| Operations | [T9 release evidence](t9/README.md) · [Recovery](t9/RECOVERY.md) |

## Review the evidence

The latest synthetic candidate passed storage, browser upload, extraction and recovery twice each. [Inspect the runs](t9/candidate/results.csv) or [compare the service scans](t9/candidate/summary.csv).

<details>
<summary><strong>What still blocks release?</strong></summary>

- [ ] Resolve the six remaining MinIO advisory matches and the Keycloak findings.
- [ ] Complete the official n8n comparison and [signed dependency decisions](docs/v0.5/07_DEPENDENCY_DECISIONS.md).
- [ ] Complete T0 review, T1 qualification and the combined private deployment checks.
- [ ] Repeat V7 on a reviewed host and complete two clean deployment rehearsals.

The PostgreSQL candidate passed its standalone check. The integration fixtures used the reference database. See the [infrastructure report](t9/INFRASTRUCTURE.md) for the exact scope.

</details>

Start with the [v0.5 specification](docs/v0.5/README.md), [milestone requirements](docs/v0.5/06_MILESTONE_1.md) and [acceptance matrix](docs/v0.5/08_ACCEPTANCE_MATRIX.md). The [original plan](TRUSTOPS_MILESTONE_1_PLAN.md) records earlier decisions. Customer onboarding, questionnaire automation, retrieval and exports belong to the wider pilot scope.
