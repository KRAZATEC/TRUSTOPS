# T4 · Evidence persistence

[Milestone 1](../docs/v0.5/06_MILESTONE_1.md) · [Lifecycle](../docs/v0.5/01_TRUSTOPS_PRD.md) · [Database rules](../docs/v0.5/03_TRUSTOPS_DATABASE.md) · [Test evidence](QUALIFICATION.md)

Revision `003_evidence` follows `002_workspace` in the shared [T3 migration image](../t3/Dockerfile). It creates an evidence schema alongside trust. The new tables inherit no runtime write grants. All ten force row-level security. The API gets role-filtered reads of safe metadata, authorized pages and chunks, decision summaries and administrative history. The original filename, storage identifiers, stage observations and decision reasons have no direct API read grant.

## Reproduce

From the workspace root run `./t4/Verify.ps1` or its equivalent Docker command.

    docker build --progress=plain --target evidence-check --no-cache-filter evidence-check --output=type=cacheonly -f t3/Dockerfile .

This starts PostgreSQL in an isolated build step with temporary credentials and a memory-backed database. It applies the complete migration chain, downgrades to T3, upgrades again, and runs [verify.py](verify.py). The checks do not require a running Compose stack. The workspace regression command is

    docker build --progress=plain --target verify --no-cache-filter verify --output=type=cacheonly -f t3/Dockerfile .

The test database is discarded. Rebuilding the T3 migrate service includes the new revision on its next migration run. Downgrading discards the evidence schema and its data. Use only in a dedicated synthetic lab.

## Integration contract

- Reuse T2 transaction-local identity settings and the verified organization selector. Use READ COMMITTED. For user mutations the lock order is organization, active member, document, reservation when relevant, then version state. Processing and review serialize with replacements on the document.
- `reserve` takes a server-generated session UUID and binds it to the normalized typed arguments, including declared length and binary SHA-256. It returns the document, reserved version and 15-minute deadline. Initial documents are pending while their pointer is null. A replacement must retain document metadata and supply the current predecessor. A new random storage key is allocated once. A replay returns the original reservation and never extends its life.
- `confirm` takes server-verified observations. Only the active original uploader can confirm. A replacement requires Owner or Security Admin access and the v1 warning acknowledgement. Confirmed receipts resolve through the session and candidate. Commit terminal stale, expired, cancelled and quarantined outcomes before returning an HTTP error. A temporary provider outage should leave the reservation untouched.
- `start_processing`, `publish` and `fail` require the expected revision. Each processing start advances the attempt. Successful publication accepts an ordered one-based array of original text after validation. The database independently calculates blankness, UTF-8 hashes, page-local half-open scalar offsets and contiguous global chunk indices. Content visibility uses UTC calendar days, inclusive effective dates and exclusive review and expiry dates. Blank-only results retain the page count and NO_TEXT status without materializing text.
- `decide` takes the shared version/item UUID, expected revision, stable decision UUID, result, reason and correlation UUID. It rejects self-review, obsolete revisions and inaccessible evidence. Prior decisions remain historical. A rejected replacement never restores the previous pointer. `history` stores append-only user or service transitions. T8 can combine this with the existing workspace audit feed.

## Handoff

Only the disposable verifier grants the five internal intake and processing functions to a synthetic fixture role. There is no backend login for those operations yet. Keep worker and n8n without SQL credentials.

T5 must bind attempt observations to durable jobs and leases, enforce retry budgets, and fence obsolete work. T6 must bind canonical request keys, resolve a single verified provider generation outside the transaction and commit the upload event in the same transaction as confirmation. T7 must check worker identity, parser and scanner versions, the complete wire envelope and lease before calling publication in the job transaction. T8 owns evidence HTTP/UI and download authorization. Cleanup, holds, purge and restore require separate lifecycle routines and reconciliation. T4 retains terminal reservations for that work and permits no retention-state changes yet.
