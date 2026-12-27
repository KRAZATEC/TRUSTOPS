# Synthetic operator recovery

This runbook applies to the disposable TRUSTOPS lab only. Keep uploads, signer credentials, worker claims and dispatch disabled until the relevant gates pass. Never point the test scripts at a shared database or an existing bucket. The release target creates a private cluster and MinIO server on a BuildKit temporary filesystem.

## Containment and triage

1. Stop admissions and dispatch for the affected tenant. On a capacity failure stop new claims. Do not extend grants or leases. Keep the isolated scanner updater separate from application traffic.
2. Record UTC time, affected build digest, tenant ID, request or correlation ID, event ID, job ID, attempt, fence and safe code. Exclude bodies, keys, URLs, tokens, invitation addresses and page text. Check the tenant-scoped operator view described in [T5](../t5/README.md) using the separate MFA operator identity. Workspace roles confer no replay authority.
3. Investigate the cause. For signature failures verify a signed daily database no older than 24 hours and a fresh private INSTREAM check before admitting scans. For integrity mismatches isolate the affected session and verify the exact tuple and digest privately. Never choose the latest generation. Malware, permanent format errors and permission denials require disposition. Do not automatically replay them.
4. For a lost response, look up the existing receipt and retry only with the original binding and idempotency key. Let the reaper recover an abandoned dispatch within 35 seconds or a worker lease within 125 seconds. Reject late results. Use a new attempt and fence. For exhausted retryable cases verify the dependency is healthy and use the scoped operator replay with the current revision, reason and a unique request key. Verify one logical job, one successful publication and matching observations. A rejected or superseded version stays unavailable.

## Deletion and recovery drill

Run `.\t9\Verify.ps1 -Targets release-check` in PowerShell. A successful build must include the orphan sweep and the final restore receipt. The fixture creates its own secrets, database, local service accounts and bucket. PostgreSQL accepts local socket access only inside this disposable test. Retain only the redacted JSON.

- The sweep tests a pending reservation, an expired reservation under a fixture hold, a locked confirmation, a released orphan and an idempotent second sweep. It checks for references and verifies size and SHA-256 before deleting the exact generation.
- The teardown takes a custom-format PostgreSQL backup before deletion. The drill records the teardown tenant outside the backup in a permission-restricted, flushed file. The lab closes database access to new public clients and uses a non-login role limited to the 18 evidence, review, intake and delivery tables. A held version aborts teardown. The drill deletes synthetic A evidence and dependent records, then verifies a second pass has nothing left to remove.
- Restore into a separate database with public connection access revoked. Keep application traffic disconnected. Validate that the snapshot contains the previously deleted content. Apply the independent ledger before opening access. Reapply it to prove idempotence. Verify the absence of all A evidence rows and storage versions and compare every retained B generation and SHA-256. Verify the role policies and privileged function inventory again. The drill destroys the restored database and backup, then discards the temporary cluster.
- If any assertion fails, keep access closed. Preserve the restricted ledger outside the failed recovery environment. Resolve the discrepancy, reapply the same deletion set and restart verification from a known backup. Do not restore permissions by hand to bypass a failed check.

## Operational limits

This is an offline tenant evidence teardown. It does not qualify online per-item deletion, a durable hold service, independent ledger replication, object backup restoration or scheduled cleanup. Before release verify the 15-minute orphan sweep, 24-hour quarantine purge, seven-day workflow telemetry and backup expiry, and teardown or 30-day maximum for synthetic content and logs. Reconcile caches, downstream copies and holds. Keep minimal deletion receipts until the last affected backup expires. Require a clean repeat and independent review before reopening. A passed drill alone does not authorise customer data.
