# TRUSTOPS v0.5 · Dependency decision record

[ADR](README.md) · [Acceptance matrix](08_ACCEPTANCE_MATRIX.md)

## Status and decision gates

| Dependency | M1 qualification input | Pilot disposition | Owner and status |
|---|---|---|---|
| Object storage | Isolated MinIO RELEASE.2025-10-15T17-29-55Z source build, synthetic data only | Amazon S3 general purpose bucket with versioning enabled is the maintained candidate | Infrastructure lead. Both qualifications pending |
| n8n | Compare 3.7.6 and 2.50.20 from official container images | Recheck selected release, support window, upgrade path and commercial licence before pilot | Workflow lead and security reviewer. Selection pending |
| pypdf | Compare 7.4.2 and 7.0.1 in identical isolated parser environments | Requalify approved version for pilot workload and patch posture | Parser lead and security reviewer. Selection pending |

The named roles own the decisions. T0 approvers assign individuals before qualification starts. A candidate version is distinct from an approved pin. Execute qualification after T0 and before adopting a runtime version. Record reviewer, date, environment and OS/architecture, exact artifact digest or wheel SHA-256, provenance, upstream support and advisory assessment, test evidence, residual risks and explicit selection. A failing or unresolved material security test disqualifies that candidate. If neither qualifies, retain pending status and submit any alternative for review. Keep these three decisions separately auditable.

## Storage

The archived MinIO build is permitted for isolated local synthetic qualification only. Record source tag and commit, toolchain, build image, artifact digest and vulnerability findings. Restrict it to the private lab network. Qualify the same observable adapter contract on each provider. Keep cloud credentials and IAM policies provider-specific. [MinIO releases](https://github.com/minio/minio/releases)

For pilot evaluation use a private, versioning-enabled Amazon S3 general purpose bucket, single-request PUT, signed checksum and conditional create. Evaluate a candidate region, encryption/key ownership, private access path, IAM roles for upload, confirmation, read and deletion, and approved lifecycle/hold rules. Store opaque S3 VersionId as the immutable generation. Provider documentation describes the relevant primitives. Actual qualification must prove they compose under the intended configuration. [Conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html), [SHA-256 object integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html), [Deleting exact object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html)

Run STOR-01–06 on both providers with synthetic bytes. Run STOR-07–13 on the pilot configuration, including live versioning checks, null-ID rejection, bucket-level conditional-write enforcement, drift response, expiry replay and the React upload path. The [B7 architecture contract](02_TRUSTOPS_ARCHITECTURE.md) and [security controls](05_TRUSTOPS_SECURITY.md) govern the pilot configuration. Only a passing, approved provider supports onboarding. If region, hold, deletion or provider support requirements cannot be met, reopen the candidate decision. Record the results and acceptance of region, costs, contracts and restore posture before pilot.

## D2 · n8n comparison

Compare 3.7.6 from the stable v3 line and 2.50.20 from the v2 maintenance line as recorded in the v0.4 review. The 3.8.0 prerelease and 2.50.19 are outside the runtime selection set. Use separately initialised instances at the same architecture and common configuration. During T1 resolve the exact official image manifest and platform digests, check provenance and available attestations against each release and record verification evidence or reviewed exceptions. Run by digest. Review release notes, security advisories, support status and required nodes. Validate private authenticated webhook delivery, backend status, retry and deduplication behaviour, safe failures and restart recovery. Exercise any proposed upgrade path on a disposable copy with a tested restore. Check that metadata remains bounded and payload canaries do not appear in editor, history, logs or traces. Run N8N-01–04 and inherited R1–R5 on both versions. Prefer the supported v3 line when both pass and no workflow constraint favours v2. A v2 selection requires an explicit compatibility or risk rationale, a named upgrade owner and migration deadline before its verified maintenance end. [n8n 3.7.6](https://github.com/n8n-io/n8n/releases/tag/n8n%403.7.6), [n8n 2.50.20](https://github.com/n8n-io/n8n/releases/tag/n8n%402.50.20), [v3 and v2 maintenance](https://blog.n8n.io/n8n-v3-is-here/)

## pypdf comparison

Use one hashed, synthetic corpus and one runner configuration. Hold scanner, signature snapshot, Python runtime, sandbox controls and limits constant. Test each wheel on every PDF-01–14 case and inherited S3, V3 and V4 under the same conditions. Capture classifications, page indices and markers, output hashes, wall time, memory, bytes and network/side-effect observations. Compare against the expected corpus manifest as well as between versions. Differences in extracted text require explicit disposition. Prefer the newer candidate when both pass and support and resource results justify it. A 7.0.1 selection requires a reason, an advisory watch owner and a requalification trigger. [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/), [pypdf 7.0.1](https://pypi.org/project/pypdf/7.0.1/)

## Qualification evidence record

| Component | Candidate results | Artifact identities | Selected version/provider | Reviewer and date |
|---|---|---|---|---|
| M1 MinIO | Pending | Pending | Pending qualification | Pending |
| Pilot storage | Pending | Configuration pending | Pending pilot qualification | Pending |
| n8n | Pending for both | Pending | Pending | Pending |
| pypdf | Pending for both | Pending | Pending | Pending |
