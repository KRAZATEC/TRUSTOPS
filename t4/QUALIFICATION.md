# T4 synthetic verification

The [Docker checks](README.md) ran on the pinned PostgreSQL 18.7 image. The final isolated evidence step completed in 15.2 seconds. The two tenants had ten active memberships across nine identities before revocation testing.

| Scenario | Observed |
|---|---|
| Migration | Upgrade to 003, downgrade to 002 and re-upgrade passed. The T3 API and desktop/mobile Chromium regression stage also passed with 003 installed. |
| Atomicity | Forced confirmation rollback left a reserved session and zero versions. Forced publication rollback left zero pages and only the confirmation observation. |
| Concurrent confirmation | Twenty requests for one session returned confirmed. Exactly one version, item, state, confirmation observation and confirmation audit were present. |
| Composite references | Foreign owner, wrong document pointers within and across tenants, missing item/state at commit, duplicate item, mismatched chunk and duplicate decision were rejected. |
| Replacement and review | One winner in each decision and replacement race. The other reservation became stale. A v1 and B v1 were approved. A v2 was rejected. Only B v1 remained readable. |
| Processing | Stale attempt, late publication, permanent failure retry and an attempted transition without observations failed. A concurrent publication could not leave a superseded version readable. |
| Content | 2,001 scalars split into 2,000 and 1 with exact SHA-256. Mixed blank pages retained positions. 100 pages of 20,000 scalars produced 1,000 chunks. Over-limit and null inputs were rejected. All-blank, infected and mismatched inputs published zero pages. |
| Access | Ten forced-RLS tables, five selector cases, 100 single-connection reuse cycles including rollback, exceptions and cancellation, restricted metadata, denied private fields, suspended uploader, role isolation and temporary-name collision checks passed. |
| Integrity | Invalid date access, expired/cancelled sessions, missing warning, wrong uploader, null generation, revision regression, pointer rollback and reopening a confirmed session were blocked. Append-only writes were checked under API and routine-owner privileges. |
| Catalog | Ten new security-definer routines checked for owner, pinned search path and execution grants. Document and chunk index paths checked with sequential scans disabled. This is an index availability check, not a performance benchmark. |

Input SHA-256 values

- [003_evidence.sql](003_evidence.sql) · `EA8E1577C9FDB0C75A0F4D493E86C2EC6FC428CA0A4420CDA1211E24B6B6FA8D`
- [verify.py](verify.py) · `1CBBC58D5DD2D38D239A8F2EAED8D483719ED82B5FA16FD31AE596A4A760222C`

These are T4 database checks with synthetic byte observations and page arrays. They do not qualify actual PDF intake, object storage, scanners, parsing, event delivery or worker leases. Full R1–R5 and later milestone checks remain open along with T0 review and T1 qualification exceptions. No persistent user database was modified.
