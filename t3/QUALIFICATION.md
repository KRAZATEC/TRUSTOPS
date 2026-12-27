# T3 verification · 26 December 2026

The [runbook](README.md) lists the Docker commands. The synthetic lab uses the T1 pins for Keycloak 26.8.4, PostgreSQL 18.7 with pgvector and Mailpit 1.35.1. The test harness uses a dedicated database and workspace_login. All test service traffic stays inside a network-isolated build step.

| Exercise | Observed |
|---|---|
| Build and migration | Strict TypeScript check, React bundle and Tailwind build completed. Alembic upgraded, reversed 002_workspace and upgraded again. |
| S1 authentication | Invalid state, nonce, issuer, audience, signature, algorithm, expiry, unverified email and callback replay rejected. PKCE S256 verified. CSRF and origin checks, idle expiry, absolute expiry and logout passed. |
| S1 invitations | Wrong email, replaced code, expiry and replay denied. Eight concurrent redemption pairs each produced one activation. Reusing an invite request key preserved the original result and sent no second code. |
| S1 revocation | Shared user lost access to A on the next request while retaining B. Disabling the local identity denied subsequent access. Stale member revision rejected. |
| S2 workspace subset | Two organizations, nine distinct principals and ten memberships. All five roles in each tenant received the expected profile, roster and audit access. Forged and conflicting selectors denied. Shared user switched Contributor → Viewer → Contributor. |
| Browser | Chromium used HTTPS, actual session cookies and the compiled UI. Desktop invite, audit and switching, mobile navigation, join dialog and logout passed. |
| Live services | In a separate fresh cluster two preverified synthetic accounts completed Keycloak OTP enrollment and OIDC callback. The owner created Atlas Labs and sent a Contributor invite. The second account redeemed the captured Mailpit message in a distinct browser context and saw Contributor access. |

## Reproduction details

The initial successful verify build was 53sa5lwpwcswr40z2r18ntt8s. The successful live build was 4gukt13t6vfv9ldtujz08afox. Input SHA-256 values follow. Random credentials, tokens and UUIDs are regenerated per run.

| Fixture | SHA-256 |
|---|---|
| verify.py | F1E14F425DB384C618B2235206D1C1E8B3605370D1050A8258F607CC0C02744C |
| browser.cjs | 05759F1454226BEB6224829ADF12300D12F3A2D52CDDCD8F2EF6849D9270FD11 |
| live.cjs | 167BB5338F85032DF2D0C8345897280E5DA7A39552CCA08BF4EC0BD457A37AF1 |

## Open items

Compose configuration validated and all images built. Docker Desktop stalled starting the initializer and Mailpit. The attempted Compose lab was taken down. No persistent UI was left running. The live test used local service addresses and the pinned Keycloak distribution on a separate Java 21 runtime. Persistent Compose startup, self-registration and initial email verification still need a successful lab run.

The local Windows PowerShell policy blocked direct script execution. Verification used the equivalent Docker commands. No policy setting was changed.

This is a synthetic implementation. T0 review and the T1 qualification exceptions remain open. S2 document, review, job and signed-link checks depend on later tasks. External identity disablement synchronization, production TLS, durable security monitoring, delivery recovery and multi-process session storage are outside the demonstrated lab scope.
