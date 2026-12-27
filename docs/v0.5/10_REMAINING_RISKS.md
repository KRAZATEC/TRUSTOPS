# TRUSTOPS v0.5 · Remaining risk register

[ADR](README.md) · [Acceptance matrix](08_ACCEPTANCE_MATRIX.md)

| Risk or open decision | Consequence | Accountable role | Evidence or action before closure | Gate and status |
|---|---|---|---|---|
| Independent approval of B7, D2 and the carried-forward specification | Unapproved contracts could be implemented prematurely | Founder and independent engineering/security reviewer | Record name, date, revision and explicitly approved disposition | T0 open |
| Archived MinIO build and provider-specific API semantics | Local runtime has maintenance exposure and may give misleading confidence in pilot behaviour | Infrastructure lead | Isolate, verify provenance, scan and pass STOR-01–06. Replace local candidate if guarantees fail. | M1 qualification pending |
| Pilot S3 versioning or upload-policy drift | Null versions could lose immutability, and reusable or late PUT requests could leave orphan data | Infrastructure lead | STOR-08–13 on final configuration. Verify live fail-closed checks, policy enforcement, expiry, alerting, exact cleanup and recovery. | Pre-pilot pending |
| Pilot S3 configuration and regional approval | Wrong grants, retention, or restore settings could expose or retain data | Infrastructure and privacy leads | STOR-01–13, region and key signoff, provider and customer terms | Pre-pilot pending |
| n8n release compatibility and patch posture | Workflow recovery regressions or unsupported release | Workflow lead | Compare 3.7.6 and 2.50.20 by official digest, record provenance and attestations, pass N8N-01–04 and R1–R5, approve maintenance rationale and migration plan where applicable | M1 selection pending |
| pypdf parsing differences and unsafe inputs | Lost provenance, incorrect NO_TEXT status, or resource exhaustion | Parser lead | Full corpus on both hashes, resolve output discrepancies, verify sandbox and scan | M1 selection pending |
| Privileged replacement causes an evidence availability gap | Organisation can have no approved downloadable version following confirmation | Product owner | Verify explicit warning, required acknowledgement, access denial and replacement recovery path | M1 residual accepted only at review |
| Capacity measurements depend on host and storage | Lease expires under concurrent valid workloads | Operations lead | Record environment and pass V7 with approved capacity. Escalate infrastructure or lease proposal if it fails. | M1 qualification pending |
| Provider contracts, n8n licensing, privacy, retention, incident response and recovery | Unqualified customer release | Founder, security and privacy leads | Release gates A–D, RPO/RTO, incident and restore exercises, independent assessment scope, customer terms and approval | Pre-pilot pending |

Record named owners and dated evidence during review and qualification. This register records design and verification work still open.
