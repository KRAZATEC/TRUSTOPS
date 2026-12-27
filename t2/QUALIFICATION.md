# T2 synthetic verification · 26 December 2026

Ran `docker build --progress=plain --no-cache-filter verify t2` from the workspace root. The isolated BuildKit test step took 10.9 seconds including startup and clean shutdown. Standalone Docker startup stalled in the initial harness. The final harness runs PostgreSQL directly inside the build step. It does not qualify Compose startup.

| Check | Expected and observed |
|---|---|
| Alembic 001_identity | Upgrade, downgrade to base and second upgrade succeeded |
| Database | PostgreSQL 18.7 and vector 0.8.7 |
| Bootstrap | Two organizations, nine identities, ten memberships before negative fixtures |
| D1 | Six tenant relations forced RLS, no unexpected reads or writes |
| D2 | 100 cycles on one connection, no inherited scope |
| D3 | All four foreign tenant reference updates rejected |
| D4 | Invalid selectors, anonymous creation, suspended access, disabled identity and expired invitation denied |
| D5 | One success per invitation race across eight races, one remaining active A owner, no API audit edits or privilege escalation |
| D6 | Five protected functions, expected grants, no temporary collision effects |

SHA-256 of verify.py including the fixture generator is `AE5296B1022C23B54F6836B020F3E0A9D81AF69311AE3F501992782B2A8F1A2C`. SHA-256 of 001_identity.sql is `18764A321C6685C6C5516860D92AA09F0B1F4C8E98C91FF3D5ACC30C4ADB08AA`. UUIDs and token digests are randomized each run. Only the T2 portions of D1–D6 were exercised. See the [handoff](README.md) for remaining integration and review work.
