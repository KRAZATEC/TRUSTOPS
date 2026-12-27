# TRUSTOPS v0.5 · T9 release decision

**HOLD — synthetic M1 acceptance is blocked.** No selected n8n runtime, signed component disposition or founder and independent T0 approval is recorded. T1 remains open. Do not enable live intake or extraction or admit customer documents. The technical results below are evidence for review. They do not replace sign-off.

## Reproduction and provenance

See [commands](README.md), [host inventory](environment.json), [run log](results.csv), [SHA-256 inventory](sha256.txt) and [recovery procedure](RECOVERY.md). Each test record names the Docker command, stage, timestamp, elapsed seconds and redacted observations. Docker 29.10.2 reported 12 CPUs and 2,057,359,360 bytes of memory on the Windows 11 SSD host. The test lab uses PostgreSQL 18.7 with pgvector 0.8.7, pinned MinIO source, Python 3.13, ClamAV 1.5.5 and the T7 pypdf 7.4.2 candidate. Images and application dependency versions are in the [build definition](../t3/Dockerfile). The runs use isolated BuildKit fixtures. There was no external AI call or questionnaire submission in these tests. This does not establish egress controls for a combined live deployment.

## Clean demonstration

[First drill](release-check-6d8ce0ebbe6948858cc9f4bd26d18f67.json) and [second drill](release-check-a23f97fc745a45f9bcc47e7e48bc6b15.json) each started with an empty database. Two organizations, nine synthetic identities, ten memberships. The shared subject contributes in A and views metadata in B. These are the results before independent negative and race fixtures.

| Assertion | Required | Observed per run |
|---|---:|---:|
| Committed versions, items, successful logical jobs | 3 each | 3 each |
| Matching size and digest observations | 9 | 9 |
| Correct unique page markers | 6 | 6 |
| Approvals and rejections | 2 and 1 | 2 and 1 |
| Downloadable current versions after replacement | 1 | B v1 only |

The runs checked approved A v1, approved B v1, then rejected A v2 after acknowledged replacement. Original bytes and page digests of A v1 were stable. The tests checked the audit chain using safe IDs and withheld storage coordinates. Both transcripts contain the same three PDF hashes. The review fixture uses a controlled clean scan verdict. The separate extraction suite uses real private ClamAV and tests blocked outcomes.

## Verification matrix

“Covered” means the indicated local checks passed. “Partial” leaves a required exercise or independent review open. See the individual transcripts for timings and exceptions.

| ID | Local evidence and boundaries |
|---|---|
| D1–D2 | Covered by identity and persistence checks, including a 100-cycle single connection test. The second drill also checked seven runtime roles across 18 evidence and service tables for direct access without an actor using absent, empty, malformed, A and B contexts. It inspected 23 org-column tables for forced RLS. The organization root is checked separately in identity. |
| D3–D5 | Covered by composite-reference and publication checks, stale and foreign lease denials, audit privileges, owner and invitation races, revocation and role escalation tests. |
| D6 | Partial. The restored and original catalogs each yielded 37 privileged functions. The transcript records owner, search path and grantees. Role and temporary-object tests cover identity, evidence and delivery. A complete independent review of qualified references and grants remains open. |
| S1–S2, ROLE-01–04 | Workspace, intake, review and delivery suites cover both five-role sets, shared identity switching, sensitivity, independent decisions, signed links, missing and foreign IDs, lost authority and operator separation. Synthetic sessions are used. Live OIDC and operator MFA verification remain with T1. |
| S3, V3, PDF-01–13 | T7 [candidate reports](../t7/QUALIFICATION.md) recorded 44 cases per parser, limits, hashes and controlled scanner positives. T9 repeated boundary publication tests and real clean scanner integration. Full corpus evidence is carried forward. |
| S4, V1 | Covered. One concurrent decision and one replacement won, with one item per committed version. Owner and admin paths, stale pointers, notice acknowledgement, replay and source history checked. |
| S5 | Covered by signed worker, delivery binding and permission tests. Full deployed network separation remains unverified. |
| S6 | Partial. Filtered build output and safe audit projections passed targeted marker checks. An end-to-end inspection of every n8n editor, history, alert and deployed log sink remains open. |
| S7, V4, PDF-14 | Partial. Date and grant checks, denied states and actual restricted restore passed. No online scheduled per-item purge, durable hold management, backup rotation or object backup restore has been qualified. |
| R1–R2 | Twenty concurrent confirmations and duplicate deliveries produced one logical job. Provider checks measured recovery at 30.05 and 30.21 seconds. The test reuses a Node process for its workflow pipe. A lost response and re-delivery preserved acceptance. |
| R3–R5 | Delivery checks measured lease recovery at 121.97 and 120.27 seconds against 125 seconds. Late results, failures, replay, permission, malware, obsolete and foreign bindings were exercised. Full repetition on both deployed n8n candidates is open. |
| V2, V5, STOR-01–06 | Partial. T1 provider probes, T6 integrity cases and T9 exact-generation cleanup covered conditional writes, checksum, anonymous reads, generation identity and orphan races. Both drills verified pending, protected, locked and expired reservations. Protected IDs were fixture inputs. Separate signer IAM enforcement, integrated scheduled cleanup and independent artifact review remain open. FreshClam verified snapshot 28222 and the scanner enforced a 24-hour limit at run time. |
| V6 | Middleware tests exercised exact and one-over request and response caps for confirmation, job acceptance, claim, completion, failure, retry and GET, plus delayed handlers. The WF-01 webhook test exercised both size boundaries and a delayed input. Public confirmation now checks the 4 KiB response cap. End-to-end deployed log review remains open under S6. |
| V7 | Failed at two jobs per tenant. Stop claims until reviewed capacity is available. |
| N8N-01–04 | Partial for both 3.7.6 and 2.50.20. [T1 digests](../t1/QUALIFICATION.md), [WF-01 tests](../t6/QUALIFICATION.md) and [WF-02 tests](../t7/QUALIFICATION.md) cover pinned images, authenticated callbacks and status projection. Full R1–R5, advisories, support, provenance, attestations, startup recovery and signed selection are outstanding. |

## Capacity stop

The [V7 transcript](capacity-check-bc6e823506184d75a152b03f4b52125b.json) records a 10,485,760-byte PDF with 100 pages of 20,000 scalars and 1,000 chunks. SHA-256 was `584709dade6fbd27fd59623a42d47096dee21897369fcc62ec5712685302d51c`. Each tenant used an independently bound backend and worker. Signed claims and result submission used in-process HTTP test clients. Reads used TLS MinIO. ClamAV ran on a private socket and the parser ran in a confined subprocess. The monotonic interval starts before scheduler jitter and claim and ends after the publication response.

| Tenant | Concurrent jobs per tenant | Completed / planned | p95 seconds | Maximum seconds |
|---|---:|---:|---:|---:|
| A | 1 | 20 / 20 | 6.492 | 18.460 |
| B | 1 | 20 / 20 | 6.505 | 18.430 |
| A | 2 | 14 / 20 | 29.588 | 29.588 |
| B | 2 | 14 / 20 | 29.919 | 29.919 |

Only successful samples enter these statistics. The two-job rows are incomplete. The next four attempts entered retry_wait after their reads. BuildKit reported ResourceExhausted and could not allocate memory. The harness stopped with eight jobs unstarted. The exact origin of the four transient failures is unconfirmed. No higher lease or deadline was used. Repeat the entire test on a reviewed host with sufficient headroom. Do not extrapolate capacity from the successful subset.

[Individual timings](timings.csv) group scheduling jitter, byte checks and parsing together. The publication interval includes serialization, submission and the database commit. [Summary](capacity.csv) uses nearest-rank p95. Two B samples lost their prefix when concurrent output interleaved. The [supplement](capacity-check-bc6e823506184d75a152b03f4b52125b.log) contains those original lines from Docker build `mqp365bilcyevge4ae7j1trlp`. Subsequent runs serialize only the printing of results.

## Scans and release risks

[Trivy 0.69.3](Scan.ps1) examined two application root filesystems and the web lockfile. [Advisory list](advisories.json) records package, installed version, scanner classification and reported fix. Each of the [workspace](scan-output/runtime.json) and [worker](scan-output/worker.json) reports has 315 package findings, including 3 critical and 32 high. These counts overlap across shared dependencies. The [web lockfile](scan-output/web.json) had 107 packages and no reported vulnerabilities. This is a scoped scan, with outstanding coverage for the remaining service and provider images.

| Package | Installed | Critical scanner record | Scanner fix field |
|---|---|---|---|
| PyJWT | 2.10.1 | CVE-2026-102268 | 2.14.0 |
| libsqlite3-0 | 3.40.1-2+deb12u2 | CVE-2025-7458 | Empty |
| zlib1g | 1:1.2.13.dfsg-1+deb12u1 | CVE-2023-45853 | Empty |

These are scanner classifications. Applicability and exploitability have not been determined. Engineering and security reviewers must assess distro and upstream dispositions, update affected pins through review, retest and rescan or sign specific exceptions. No dependency was silently replaced. See the [secret pattern scan](secrets.json) for counts and scope. Neither a negative pattern result nor the absence of a listed fix is grounds for release.

## Exceptions

Two extraction attempts stopped after the T6 workflow subprocess exited before later T7 fixtures. The harness now launches an isolated workflow process when the old pipe is closed. The first release attempt lost Docker connectivity. The first capacity attempt failed before processing because both tenant applications lacked their configured signer. The fixture now checks each binding before claims. Failed transcripts are preserved. Scope is component-level clean runs on a shared Docker cache. A pair of approved full-environment release rehearsals and [signed decisions](../docs/v0.5/07_DEPENDENCY_DECISIONS.md) are still required.
