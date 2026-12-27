# M1 infrastructure review builds

**Release on hold.** These Linux amd64 candidates are separate from the reference images. Keep them confined to synthetic testing. No T1 Compose pin, official n8n image, customer environment or dependency approval has changed.

The [comparison](candidate/summary.csv) marks each row as a candidate or a carried-forward reference. See [package findings](candidate/findings.csv), [test runs](candidate/results.csv), [checksums](candidate/sha256.txt) and [reference scans](requalification/service-scan.csv). Counts are Trivy matches. Different scanner databases, software inventories and operating systems limit direct comparisons. Zero matches do not establish security or support status. In particular the PostgreSQL package scan does not independently audit compiled PostgreSQL and pgvector source.

## Storage

The two latest [storage](candidate/storage-check-2aa7cdfcf6c74b9ca8e2542bc6d53189.json), [provider](candidate/provider-check-b274c64f2d60408080338bf9886f97a4.json) and [recovery](candidate/release-check-03cc170a47a44e9788aec5e20dcfd2c0.json) attempts per suite passed on image 0b3a27eb44ce1f9966fccc759ec79b694f81606e5d03bda2d3c4f2927362bba3. Dispatcher recovery took 30.45 and 30.60 seconds. Both offline restores replayed the restricted ledger. These tests use the PostgreSQL fixture from T9. The Alpine database is a separate candidate with a narrower standalone check.

The [build recipe](../t1/Remediation.Dockerfile) starts from the original MinIO tag and verifies commit 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a. The result is a local derivative of the archived source. Do not present it as an official release. Preserve the source changes and license obligations with any reviewed distribution.

The server rejects object GET, HEAD and attribute reads unless they include exactly one syntactically valid MinIO generation UUID. The UUID constraint is local to this synthetic provider. The application continues to treat S3 version identifiers as opaque values. The test creates another generation on the same key before reading the confirmed one. It checks bytes, generation, missing and invalid versions, signed URL changes, foreign keys, listing, writes and deletion. The temporary signer still has version-read authority on its assigned key. Only the signed URL binds the caller to the exact approved generation. Keep raw credentials private. Separate production identities and policies remain mandatory.

The [first trial](candidate/trial/storage.json) used Go 1.27.4. It yielded 24 findings, including two critical and eleven high. Storage and browser checks passed twice for image 42a04c68aca1b6220626a26dff303bba3cfb843fbb9d6e5433a1398f904cf0c8. The original failing provider remains in [the baseline](requalification/summary.csv).

The [second trial](candidate/trial2/storage.json) upgraded Go and additional modules. It returned seven matches. Its first storage run denied the privileged test writer because the SDK defaulted to a streaming checksum. The fixture now sends the length and SHA-256 as headers for both the authorized write and the denial test. That rerun passed. Go module tidy encountered a test-only dependency conflict. The build resolves the production dependency graph, verifies downloaded modules and compiles with a read-only module file. No upstream unit-test pass is claimed.

The [final scan](candidate/services/storage.json) covers the Go 1.27.5 build with yamlutils 0.27.1. The [build log](candidate/minio-build.log) records module, checksum file and binary hashes. The binary SHA-256 is de13b9730ec330dd3fbdcb0977cfdc7d8e147ec5352fdc26cca9d08e7ee7002f. The [image ID](candidate/storage-image.txt) distinguishes the current tests from earlier experiments.

All six remaining matches concern MinIO itself. The review build disables the external STS identity exchange handlers and S3 Select, and rejects replication headers and streaming trailers. It keeps ordinary signed AssumeRole for the private scope test. These restrictions reduce available functionality. They do not establish that all advisory paths have been fixed. Two critical and four high matches have no scanner-listed fixed version. Keep the image out of release pending independent review of the controls and source or a reviewed replacement. Do not use it for customer data.

## Other infrastructure

* PostgreSQL 18.7 uses an Alpine base and pgvector 0.8.7 built from verified commit f37c13f68b57d2c3472b2214fbcff699d6d34876. It runs as postgres with no root switching helper and requires a writable data directory owned by that user. The isolated entrypoint initialized an empty cluster, loaded the extension and returned distance 5 for the test vectors. The scan found zero matches. Use logical migration and a clean restore rehearsal before any change of distribution. Do not reuse an existing data volume for this test.
* Mailpit 1.35.1 and ClamAV 1.5.5 retain the pinned upstream binaries. The BusyBox packages are 1.38.0-r13 and ClamAV also uses libcurl 8.24.0-r0. The offline Mailpit readiness check and both ClamAV executable checks passed. Neither package inventory returned a match. The isolated [updater](candidate/fresh.log) verified daily 28222, main 63 and bytecode 339. Daily 28222 subsequently exceeded the 24-hour limit. A [refresh](candidate/refresh.log) still offered that revision and was stopped. Do not run extraction with stale definitions. The [subsequent update](candidate/update.log) verified daily 28223, main 63 and bytecode 339. The [offline extraction run](candidate/extraction-check-3be3122b069a441bba9599d82f905a8b.json) used the new snapshot and the patched MinIO and ClamAV images. The [second run](candidate/extraction-check-dd737cd3c1ae49fa9b64514aba1fec6a.json) also passed. The two private INSTREAM checks took 1.884 and 2.054 seconds.
* Keycloak 26.8.4 carries the OpenJDK trust-chain advisory CVE-2026-91403. Its report lists no fixed RPM. Require a reviewed JRE update and recheck issuer, MFA and trust configuration. Neither official n8n candidate is cleared. Preserve both required digests for N8N-01 through N8N-04. Changes to the embedded dependencies would create unofficial artifacts. Review upstream releases and any new comparison set before adoption.

## Reproduction

Archive prior candidate evidence before regenerating reports. From the repository root, use PowerShell 7 and Docker Desktop in Linux mode. Run sequentially. Dependency retrieval uses the network. Functional tests and vulnerability analysis run with external networking disabled.

```powershell
.\t9\BuildCandidates.ps1
.\t9\Verify.ps1 -ReviewMinio -Targets storage-check,provider-check,release-check
.\t9\Verify.ps1 -ReviewMinio -Targets extraction-check -Refresh
.\t9\Scan.ps1 -SecretsOnly -Candidate
.\t9\CandidateReport.ps1
```

The report writes evidence before failing on outstanding findings, missing builds or incomplete repeat checks. The baseline requalification script has its own results directory. No automatic promotion is available. Before acceptance, resolve the remaining findings, obtain T0 and T1 decisions, qualify live integrations and restore, repeat V7 on a reviewed host and run the two clean combined rehearsals.


