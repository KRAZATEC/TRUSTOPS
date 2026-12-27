# T1 qualification record · TRUSTOPS v0.5

Owner exception dated 26 December 2026 permits synthetic T1 progression only. GPT-6 supplied a conditional AI recommendation. Founder approval of this exception leaves T0 open. Independent human security review remains mandatory before pilot deployment.

## Host and scope

Windows PowerShell 7.7, Docker Desktop Linux x86_64, Docker Engine 29.7.2, Compose 5.4.0. Docker reports 12 logical CPUs and 3,941,814,272 bytes of memory. Run resource-intensive profiles sequentially. The Compose project is trustops-t1. Network trustops-t1_lab was verified internal through docker network inspect. The update service uses a separate outbound network. No host ports are published.

## Provenance

The Compose file records exact registry index digests. The Dockerfile binds the Go 1.24.8 build environment and checks upstream MinIO tag RELEASE.2025-10-15T17-29-55Z against Git commit 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a. The cached September MinIO build was excluded.

| Official n8n tag | Index SHA-256 | linux/amd64 manifest SHA-256 |
|---|---|---|
| 3.7.6 | 159f0a34add1ebc16dfc788997f2c2d7efafc505527ce735564245520df7d7b4 | ff18419c60e40a4c4d74b17118d767619678f3f7b273ed99e66fc2b4307f1e1d |
| 2.50.20 | 3c9a1d50887db9e6b4ba90cc68528c92ec0bf13527be0ad9ef3220434e456899 | d4b2b985a3eda8e9766a4157094ddcd66043bb93619584ac585cb75d31f92e35 |

Both docker.n8n.io/n8nio/n8n indexes reported amd64 and arm64 image descriptors only. Separate signatures, attestations and vulnerability disposition require independent verification. A tag lookup alone cannot close N8N-04.

## Observations

- PostgreSQL 18.7 started. A transaction in the disposable synthetic database loaded vector 0.8.7 and queried the installed version before rolling back. Initial startup raced database creation. The health check now executes SELECT 1 in the target database.
- Mailpit reported healthy on the internal network. Keycloak 26.8.4 logged successful start in development mode. The realm uses an internal synthetic issuer, PKCE, required OTP enrollment and captured invitation mail.
- STOR-06 requires application reservation and hold state. Integrated N8N-01–03 and R1–R5 require the backend job, retry, authentication and intake paths defined for T5–T7. These later tasks exceed the T1 exception. Record the unresolved test dependency explicitly before declaring qualification or selecting a runtime.

## T1 smoke checks on 26 December 2026

- The local Docker engine pulled both official n8n images using the recorded index digests. Both images reported amd64 and the expected version labels. Each candidate started separately and returned HTTP success on /healthz/readiness before being stopped. The 2.50.20 instance logged a failed external api.n8n.io MCP registry refresh on the isolated network. No product workflows were imported.
- The synthetic SMTP transaction succeeded. Keycloak imported the synthetic realm and returned issuer http://identity:8080/realms/synthetic with S256 advertised. Full login and MFA lifecycle tests depend on the later identity work.
- The separate ClamAV updater validated daily 28221, main 63 and bytecode 339. It ran separately from clamd as intended. A signature snapshot is time-sensitive. Recheck freshness before each run.
- The container profiles use secret files generated locally by Initialize.ps1. No secret values belong in qualification evidence.

## Storage, scanner and disposition

The second startup passed Verify.ps1 after waiting for the real issuer. The local MinIO build reported DEVELOPMENT.2025-10-15T17-29-55Z, commit 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a with Go 1.24.8. The exported local image index was sha256:210faaed340196dd5d5cd2f9a56dffddb060387de8e07bb37f728ae5cefbd803.

The disposable provider probe passed concurrent conditional PUT, full SHA-256 mismatch rejection, exact-generation reads, exact deletion with unrelated bytes preserved, anonymous GET/list rejection and denied signed-URL method/key changes, missing header, overwrite and expiry. The test uses dedicated lab administrator credentials only inside its runner to provision disposable data and generate grants. A separate STS attempt rejected the s3:if-none-match condition as unsupported. The passed signed-header cases do not demonstrate bucket-level enforcement. Scope policy qualification, STOR-06 and pilot STOR-07–13 remain open.

The isolated ClamAV 1.5.5 updater twice reported the same daily 28221 snapshot. The signed database header dated 24 December exceeded the 24-hour threshold. The scanner refused the synthetic input at 174,786 seconds of age. V5 freshness and the fresh-signature path remain blocked pending a newer verified database.

All T1 containers were stopped after checks. Keycloak and both n8n instances reported exit 137 during requested shutdown, with Docker OOMKilled false. A 90-second stop grace period was added for subsequent runs. Graceful shutdown under this revised limit requires rechecking. Docker Desktop and downloaded images remain available. Host free space fell to approximately 2.7 GB. No unrelated Docker resources were removed.

T1 remains incomplete. Outstanding evidence includes fresh-signature scanning, artifact advisory and attestation review, least-privilege policy tests, full integrated workflow and storage scenarios, clean shutdown and explicit candidate disposition. No n8n runtime selected. Independent human review is required before pilot.
