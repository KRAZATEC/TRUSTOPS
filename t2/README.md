# T2 identity and tenancy

This synthetic implementation follows [v0.5](../docs/v0.5/06_MILESTONE_1.md). The owner's request to proceed covers local T2 work. [T1 qualification](../t1/QUALIFICATION.md) and T0 review remain open. No customer data, pilot authorization or permanent database deployment.

## Reproduce

From the workspace root run `./t2/Verify.ps1` in PowerShell with Docker Desktop running. The equivalent command is `docker build --progress=plain --no-cache-filter verify t2`. Dependency installation requires network access. The verification step has no external network, uses a fresh PostgreSQL cluster on tmpfs and generates its own temporary password. The final build image is only a test artifact. Do not deploy it.

The migration runner uses a cluster administrator to create isolated roles and switches to non-login owners for schema and routine creation. Alembic downgrade destroys the trust schema and drops its roles. Use only on a dedicated disposable cluster.

## Backend contract for T3

- Use a dedicated login with only the trust_api role. The administrator session in verify.py is for fixtures and testing only. Never expose SQL or setting names to clients. The database trusts the backend to validate OIDC, MFA and email verification.
- Start a READ COMMITTED transaction per request. Set trust.issuer and trust.subject using parameterized set_config with is_local true. On verified login also set trust.verified_email and trust.display_name and call trust.identify(). Never bind an unverified email. Call trust.discover() for active memberships. Set trust.org only after validating the selector. Always end the transaction before returning the connection.
- Use trust.mutate with create, invite, accept or change. Pass a UUID request key and correlation ID. For change supply target_id, expected revision and one role or state. For invite pass normalized address, role and the SHA-256 digest of a fresh random token. Deliver the raw token separately only after successful creation. Its digest is excluded from the invite request fingerprint because it is server-generated. Acceptance binds the digest and needs the current verified email. Existing memberships require explicit management.
- Translate SQLSTATE 42501 to a generic denial and 22023 conflicts to HTTP 409 after request validation. Log denied security events separately after rollback. Platform events are reserved for a future restricted writer. API response projection, mail delivery and HTTP session checks belong to T3.
- Runtime reads use forced RLS. The non-login trust_entry owner has an explicit internal policy for bootstrap and role lookup. No runtime role may inherit it. Dispatch, worker backend and lifecycle roles start without application grants.

## Evidence scope

The harness runs upgrade, downgrade and upgrade, then checks PostgreSQL 18.7 with vector 0.8.7. It seeds B then A with nine principals and ten memberships. Failure fixtures run separately after bootstrap. D1 exercises the six forced-RLS relations. D2 reuses one physical connection for 100 A/B/missing cycles with commits, rollbacks, errors and cancellations. D3 checks tenant references. D4 checks scope and revocation. D5 races eight invitation pairs and two owner removals and checks audit protection and escalation. D6 inspects routine metadata, wrong-role execution and temporary relation collisions.

These checks cover T2 only. Repeat on the application pool and extend D3–D6 as evidence, jobs and lease routines arrive. No claim of full milestone acceptance.
