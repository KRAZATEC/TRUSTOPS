# T5 synthetic qualification · 26 December 2026

The [runbook](README.md) includes both BuildKit commands. Final real-time build 2ojhrbvocad75cq9zd4jde6mi ran the isolated PostgreSQL 18.7 test step in 170.1 seconds. It used two synthetic organizations, distinct RSA keys and four restricted backend logins. No external network was available during execution.

| Test | Observed |
|---|---|
| Migration | Upgrade through 004_delivery, downgrade to 003_evidence, then clean upgrade passed. |
| Confirmation and duplicate delivery | Rollback left zero events. Twenty simultaneous confirmations and twenty acceptance calls produced one event, one workflow receipt and one logical job. A subsequent dispatch failure did not regress acceptance. |
| Abandoned dispatcher | Detected after 31.51 seconds against a 35-second limit, before retry backoff. |
| Worker expiry | Detected after 120.31 seconds against a 125-second limit. A separate earlier run measured 30.70 and 121.23 seconds respectively. Both used actual 30/120-second deadlines and a two-second sweep interval. |
| Lease validation | Wrong worker, organization, job, fence, generation and expired assignment rejected. Reassignment increased attempt and fence. One chunk set and one success audit survived duplicate completion, changed content and delayed failure. A successful receipt remained recoverable after replacement. |
| WF-16 | Separate budgets exhausted on attempt four. Verified 5/15/45-second delays with jitter, a 20-second longer delay and a 121-second operator pause. Resume preserved the cycle counter. Two concurrent job replay requests produced one replay and success on lifetime attempt five. |
| Permanent failures | Permission denial entered dead letter. Malware entered quarantine. Neither could be replayed. |
| Tenant scope | Supersession cancelled unaccepted and leased work. Three parallel claims admitted two running jobs. Five forced-RLS relations, composite references, restricted grants and privileged function checks passed. |
| Operator and transport | Missing MFA, wrong scope, stale revision, expired or wrong-audience credentials denied. Signed dispatch was visible in a separate transaction before network I/O. Oversized, compressed and duplicate-key requests rejected. Safe alert projection discarded test canaries. |
| Regression | T3 API and Chromium build wyjvu5um1alpvq85o6s38dsh3 and T4 evidence build x46vsu3t3ob9uictwkeqtcrbj passed. The standalone delivery-runtime image target built. |

The controlled FastAPI client supplied signed credentials over an in-process HTTPS test origin. The dispatcher used HTTPX mock transport. The workflow projection was executed under Node with controlled input. Actual n8n import, service-to-service TLS deployment, external alert delivery, storage grants, full scanner/parser execution, recovery during actual process restarts and sustained capacity remain unqualified. This does not close the full R1–R5, S5–S6, V6–V7 or N8N acceptance gates. T0 and T1 exceptions remain open.

## Input SHA-256

- 004_delivery.sql · `C41A287BB260C2B39E27CDF1A3273632E1B28A27C023A2E5E9206C6A4D729EF0`
- test_delivery.py · `597F51CCB1700DEEEF35D0585829552A8EA1B92DF1DC869093A42EF03A2BEBF0`
- WF-16.json · `C3DFBD645980932C1E99468E29F5BDABC87C46A422590684BF2B01B22E3A348D`
