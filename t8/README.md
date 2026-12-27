# T8 · Evidence review

Use synthetic documents only. The default T3 workspace keeps storage capabilities disabled. T0 approval and T1 environment qualification remain open.

## Running the checks

From the repository root with Docker Desktop in Linux container mode, run `.\t8\Verify.ps1`. Add `-Regression` to run the T3 workspace, T4 evidence, T5 delivery and T6 provider suites afterwards. The script builds the pinned T1 MinIO source, then uses the T3 Dockerfile. Dependency builds need network access. The test stage runs with external networking disabled, disposable PostgreSQL and MinIO, self-signed HTTPS and a controlled scanner verdict.

## Workspace

Open **Evidence** and choose **Inspect**. Select a version to see its state, dates and decision summary. Eligible sources show ordered text with page positions, blank pages, chunk offsets and page digests. **Download PDF** requests an attachment for that version. Owners and security admins can choose **Replace PDF** and acknowledge immediate invalidation. An independent reviewer, owner or security admin can submit one final decision with a reason. **Audit log** lets owners and security admins filter by action or identifier and inspect safe trace fields.

## API

Apply Alembic head `007_review` with the workspace migration image. Use the existing session and X-Organization-ID under `/api/v1`. POST requests also require the permitted origin, CSRF header, JSON and a UUID Idempotency-Key.

| Request | Result |
| --- | --- |
| GET /documents/{doc} | Current metadata and a cursor page of version summaries |
| GET /documents/{doc}/versions/{v} | Version and item, decision summary, eligibility and permitted page and chunk data. Use page_number for one page and cursor for continuation |
| POST /documents/{doc}/review | Send version_id, item_id, expected_revision, outcome (approved or rejected) and reason. Returns the decision ID, state and time |
| POST /documents/{doc}/versions/{v}/download | Send an empty JSON object. Returns get_url and expires_at for the verified generation |
| GET /audit-events | Use target to select a resource or trace a version across services |

A missing review due date defaults to 90 UTC calendar days after confirmation. At the review or expiry boundary access ends. Replacement and rejection stop new grants immediately. Already issued links can remain usable until their original deadline, at most 60 seconds. A replay cannot extend it. Audit records issuance only. Keep signed URLs out of logs and telemetry.

## Storage configuration

In a qualified synthetic environment use the T6 HTTPS endpoint, region and versioned bucket settings. Mount separate read-only credentials as `/run/secrets/download_access` and `/run/secrets/download_secret` for the API user with GetObjectVersion permission limited to the evidence prefix. Keep upload and worker credentials separate. Browsers must trust and reach the storage HTTPS origin. Signing requires INTAKE_QUALIFIED=yes. The fixture uses the same disposable MinIO account for both secret pairs. Deployed IAM policy qualification remains open.

The review migration adds two forced-RLS tables for grant deadlines and issuance events. Raw URLs and storage keys are excluded from these tables. Downgrading removes their records. Use the disposable verification database for round trips.
