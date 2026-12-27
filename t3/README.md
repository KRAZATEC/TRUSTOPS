# T3 · Workspace API and UI

The local synthetic lab implements the workspace subset of [v0.5](../docs/v0.5/06_MILESTONE_1.md). It builds on revision 001_identity in T2. Revision 002_workspace adds four protected projections for workspace discovery, roster, invitation receipt and active account checks. The API login inherits only trust_api. The initializer and migration runner have separate access to the database administrator secret.

## Local lab

From the repository root with Docker Desktop and Compose, run

    docker compose -f t3/compose.yaml up -d --build
    docker compose -f t3/compose.yaml ps -a

The initializer and migrator should exit with code 0. Wait for Keycloak, PostgreSQL, Mailpit and workspace to be running. Only loopback ports are published. Use [TrustOps](https://localhost:8443) with the generated localhost certificate and [Mailpit](http://localhost:8025). The certificate is self-signed and valid for 30 days. The Keycloak development endpoint uses [localhost](http://localhost:8180). Use localhost consistently for the redirect URI.

1. Choose **Sign in with Keycloak** and register a synthetic account such as owner@example.com. Complete OTP setup and follow the verification email in Mailpit. If enrollment takes over five minutes, start a new login.
2. Create a workspace with a lowercase slug and an IANA timezone. Invite guest@example.com as Contributor. Copy the code from the captured message.
3. Sign in as the guest in a separate browser profile. Complete enrollment and use **Join workspace**. The guest receives ordinary workspace access. Owner and Security Admin see the roster and audit log.
4. Use the workspace selector to switch. Use the settings icon on a member row to change role, suspend, remove or restore access. Promote another owner before removing or demoting the last active owner.

Stop the lab with `docker compose -f t3/compose.yaml down`. Named volumes retain lab data and credentials. Keep Mailpit private. All local users with access to it can see invitation codes and verification links. Never use real customer data or production credentials.

## Request contract

All routes start with `/api/v1`. Browser navigation to GET /auth/login starts authorization code flow with S256 PKCE. GET /auth/callback verifies the transaction, issuer, RS256 signature, audience, nonce, timestamps and verified email, then redirects to the local root. The synthetic Keycloak realm enforces OTP enrollment. GET /auth/session returns display_name and csrf. POST /auth/logout clears the session. Session cookies are Secure, HttpOnly and SameSite=Lax. A single Uvicorn process owns the in-memory sessions with a 30-minute idle limit and eight-hour absolute limit. A restart signs everyone out.

Send same-origin requests with X-CSRF-Token for mutations. Use JSON and a UUID Idempotency-Key on domain mutations. Retry the same operation with the same key. Organization routes carry the tenant ID. GET /audit-events requires X-Organization-ID and accepts an optional target UUID. List endpoints accept limit (1–100, default 25) and cursor, and return items and next_cursor. Errors include a safe code, message and request_id matching X-Request-ID.

| Method and path | Inputs |
|---|---|
| GET /organizations | Active workspaces and current roles |
| POST /organizations | name, slug, timezone |
| GET /organizations/{org} | Selected profile |
| GET /organizations/{org}/members | Owner or Security Admin |
| PATCH /organizations/{org}/members/{id} | expected_revision and exactly one of role or status |
| POST /organizations/{org}/invitations | email and role |
| POST /invitations/accept | token from captured mail |
| GET /audit-events | Owner or Security Admin |

Each request gets its own database transaction. No browser role claim is trusted. Session identity is checked against the local active user record and current membership. External IdP deactivation still requires local synchronization or session invalidation. Mail sends synchronously inside the transaction. A mail failure rolls back the invitation. A commit failure after SMTP delivery can leave an unusable code, so resend with a new request key. Codes expire after 24 hours. The API stores only the digest in PostgreSQL.

## Verification

Run `./t3/Verify.ps1` from PowerShell. Both test stages disable external networking during execution. The API suite uses generated RSA keys, a controlled OIDC exchange, in-memory mail capture and a disposable PostgreSQL cluster. Chromium drives the compiled React UI with real API sessions. The live stage starts the pinned Keycloak and Mailpit binaries, PostgreSQL, Uvicorn and Chromium on local loopback inside BuildKit. It uses synthetic preverified accounts and the same realm settings with local service addresses. Neither stage uses the persistent Compose data.

If local script execution is disabled, run the same Docker checks directly from the repository root. No system policy change is needed.

    docker compose -f t3/compose.yaml config --quiet
    docker build --progress=plain --target verify --no-cache-filter verify --output=type=cacheonly -f t3/Dockerfile .
    docker build --progress=plain --target live --no-cache-filter live --output=type=cacheonly -f t3/Dockerfile .

See [qualification and limitations](QUALIFICATION.md).
