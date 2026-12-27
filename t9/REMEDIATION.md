# M1 remediation and requalification

**Release remains on hold.** The application scan is clear for the tested builds. Approval, infrastructure and capacity gates are independent. Keep real data out of this environment. The [original qualification](QUALIFICATION.md) is preserved as historical evidence.

## Requalification results

Nine of eleven suites passed their two latest attempts, including the browser and offline restore drill. Storage failed and capacity awaits host review. The [suite summary](requalification/summary.csv) uses the last two attempts per target. The [run index](requalification/results.csv) keeps earlier failures. The [application inventory](requalification/application-scan.csv), [credential check](requalification/secrets.json) and [hash manifest](requalification/sha256.txt) accompany these synthetic runs. No deployment or sign-off occurred.

Both delivery runs recovered dispatch in 31.00 and 31.18 seconds and expired leases in 121.32 and 122.26 seconds. The initial extraction reruns encountered a daemon shutdown timeout and a missing scanner socket during concurrent builds. With independent runs and a 90-second allowance for test process teardown, both extraction reruns passed using ClamAV signature snapshot 28222. The 30-second scan limit is unchanged.

Both [7.0.1](requalification/corpus/7.0.1.json) and [7.4.2](requalification/corpus/7.4.2.json) passed 44 of 44 cases on the rebuilt worker with networking disabled. The wheel pins, case names, input and output hashes where recorded, and pass flags matched the T7 reports. The corpus uses a controlled scanner. Live scanner checks run separately.

The original combined drill exposed excess signer authority. Its dedicated storage test initially failed to start MinIO through a scratch symlink. With a direct writable scratch directory the [probe](requalification/storage-check-b1247d0529614bcd9b4b3f3db8008476.json) confirmed that deleting or changing the version in a signed URL failed. Foreign reads, listing, writing and deletion were denied. The unversioned read with raw credentials succeeded, blocking the storage gate independently of the recovery drill.

## Application changes

The initial reports contained three critical and 32 high package findings on each of the workspace and worker images. A Debian 13 trial reduced critical findings to zero but returned 53 high findings. The deployed Python images now use a pinned Alpine Python 3.13 base, BusyBox family 1.38.0-r13 and sqlite-libs 3.54.1-r1. PyJWT 2.15.1, FastAPI 0.168.5, Starlette 1.11.2 and urllib3 2.8.1 replace the affected versions. [Constraints](constraints.txt) fix the dependency versions used by the service builds. Pip is removed after checking dependencies. The restricted worker installs HTTP and token dependencies and receives only the selected parser wheel. No database, workflow-candidate, scanner or object-store version from the v0.5 decision set was substituted.

[Trivy reports](requalification/scan-output) cover the workspace, extraction backend, worker, delivery backend, workflow proxy and npm lock. The [advisory list](requalification/advisories.json) is empty. This is a result for the recorded artifacts and database snapshot. It cannot guarantee absence of vulnerabilities. The older Debian-based disposable fixtures remain separate from the deployed Alpine images. They run the updated Python application versions on the PostgreSQL test host. Image builds check imports as non-root and run a confined worker smoke test. [Debian's zlib tracker](https://security-tracker.debian.org/tracker/CVE-2023-45853) distinguishes the MiniZip issue from Debian's packaged zlib. The baseline counts retain the original scanner classifications.

## Pinned infrastructure

The [service summary](requalification/service-scan.csv) and [package findings](requalification/service-findings.csv) report scanner matches across the separate pinned services. Rows can repeat across packages and services. These counts do not establish exploitability. Trivy warned about third-party software inventories while scanning n8n. The PostgreSQL check covers Debian packages on the pinned pgvector base. Application dependencies are covered separately. Keycloak includes the JAR and Red Hat scans.

| Candidate | Critical | High | Review action |
|---|---:|---:|---|
| MinIO | 7 | 75 | Reject for release pending a reviewed alternative or new build. Two critical matches are in MinIO itself with no scanner fix version. The rest include RabbitMQ client, gRPC and Go runtime findings. |
| PostgreSQL / pgvector base | 3 | 124 | Review Debian applicability for libsqlite3-0, libxml2 and zlib1g. Qualify a patched base with the required engine and extension versions. |
| n8n 3.7.6 | 0 | 9 | Review BusyBox, domutils, parse5 and promzard. Keep the candidate unselected. |
| n8n 2.50.20 | 0 | 11 | Review the same dependencies and axios. Keep the candidate unselected. |
| Keycloak | 0 | 1 | Review the Java runtime finding. |
| Mailpit and ClamAV | 0 each | 3 each | Review BusyBox family packages in both upstream images. |

The v0.5 milestone pins require recorded review when replacing releases. The application base image changes do not patch these independently distributed artifacts. Do not suppress scanner results to mark the deployment clear.

## Storage and restore

The original signed-request tests check the client's restricted URL. The additional [storage probe](drill.py) uses a separate, temporary STS credential restricted to one synthetic key. A GetObjectVersion-only policy allowed a read with no version supplied on that key. The pinned MinIO build rejected the s3:VersionId condition as invalid. An explicit GetObject deny blocked the intended exact read as well. Do not issue raw signer credentials to a user or worker. The backend must use a verified tuple and hand out only a signed exact-version URL. This provider limitation requires an infrastructure decision and a reviewed provider or configuration that can meet the guarantee. No automatic fallback to the latest object is permitted.

The offline cleanup drill checks a distinct property. It freezes new access, tears down one synthetic tenant's evidence, replays the restricted ledger on a database restored from a pre-deletion backup and checks the other tenant's retained generations. The privileged function audit now compares exact owners, fixed paths and explicit grantee sets for all 37 functions. See [operator procedure](RECOVERY.md) for scope and recovery steps. Scheduled per-item erasure, real hold management and restoration of object backups remain open.

## Capacity

The baseline stored PostgreSQL and up to 800 MiB of uploaded fixture bytes in the same in-memory filesystem while ClamAV and up to four workers were running. Docker reported allocation failure. This is a plausible contributor. The precise cause of each transient response was not established. The revised target uses a writable, disposable BuildKit mount for the test database and object store. Credentials remain on ephemeral storage. Writes to the mount do not enter the output image. The parser has no host mount. The test still requires 20 jobs per tenant at each of concurrency one and two, 10 MiB each, both tenants active, a 105-second publication limit and a 120-second lease. The verifier records host and Docker allocation before V7. It stops on failure.

After host review run the capacity command in the [runbook](README.md). Until two successful clean runs exist, the partial timings in the initial report are the only baseline and cannot close V7.

## Remaining review

T0 requires named founder and independent engineering/security dispositions for the current specification. T1 needs qualified credentials, reviewed advisories, attestation evidence and combined private-service qualification. The [dependency record](../docs/v0.5/07_DEPENDENCY_DECISIONS.md) still requires named, dated sign-off. Both workflow candidates need the full N8N-01–04 comparison, R1–R5 in their own deployments, restart and log/history evidence. T6 and T7 candidate tests and the isolated T9 delivery tests provide partial evidence only. No n8n candidate has been selected. Repeat the complete deployment from a clean environment twice after outstanding gates are resolved. No customer rollout is authorized.

