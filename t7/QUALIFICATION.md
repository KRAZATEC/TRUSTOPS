# T7 · Synthetic extraction qualification

## Decision

Use **pypdf 7.4.2** for the synthetic M1 worker. Both hash-locked candidates returned the expected outcomes and identical text hashes on the shared corpus. Both passed the PDF-14 database exercise before selection. The newer candidate follows the preference in the [dependency record](../docs/v0.5/07_DEPENDENCY_DECISIONS.md). This is a local engineering choice. Security review, vendor support and pilot approval remain separate.

| Candidate | PDF-01–13 checks | PDF-14 | Longest measured fixture | Peak child RSS |
|---|---|---|---|---|
| [7.0.1](results/7.0.1.json) | 44/44 | Passed | 6.0361 s | 138,808 KiB |
| [7.4.2](results/7.4.2.json) | 44/44 | Passed | 4.7165 s | 138,808 KiB |

Python 3.13.18, Linux amd64, controlled scanner snapshot-1, identical runner and sandbox. Timings include child launch and vary with Docker load. The high-water mark includes process startup. The [generator](fixtures.py) produces synthetic inputs in memory. The JSON reports contain input and output hashes, byte counts, page markers, scalar counts and resource observations. All generated inputs stayed local.

## Evidence

- **Corpus and S3.** Build qfqt9bpxapkr3k79cbodb9vgf exercised searchable, image-only, mixed and Unicode whitespace pages, a nonblank format character, encryption, damaged structure, benign links, separate prohibited feature markers, integrity changes, scanner outage, timeout and hard limits. The controlled infected case never invoked the parser. The external network was disabled. The confined parser probed socket creation, file reading and file creation and required denial.
- **V3.** Verified 10 MiB input, 50 MiB decoded streams, 100 pages, 100,000 scalars per page and 2,000,000 per document, each with a case one unit over. A 2,001-scalar page yields two chunks. A hundred 20,000-scalar pages yield 1,000 chunks. The maximum attainable count is 1,099 under the other limits. Reaching 1,100 chunks on 100 pages needs at least 2,000,100 scalars. The 1,100 and 1,101 fixtures correctly failed the scalar limit. The maximum escaped-control completion was 12,004,488 bytes and the four-byte Unicode case was 8,004,488 bytes. Both fit within 16 MiB.
- **V4 and PDF-14.** Builds ppvxycypyqkhutp5nwjj51doo and x2x8pfvsigs5x5f5xh9rryajy exercised real PostgreSQL authorization, publication and decision predicates. Both candidates preserved mixed page numbers 1 and 4. NO_TEXT, rejected, superseded, deletion-pending, deleted and restoring versions denied content access and approval. Deletion and restoration were injected in rollback-only database transactions. This verifies read and decision gates, not physical erasure or backup restoration.
- **ClamAV.** The Compose updater stalled in Created. Its temporary container was removed and the pinned FreshClam stage verified daily 28222, main 63 and bytecode 339. Daily signatures dated 26 December 2026 at 06:27:06 UTC were within the 24-hour limit during testing. Cold clamscan took 86.5 seconds. The preloaded 1.5.5 daemon scanned over its private Unix socket in 0.369 seconds in build 3nsykdov7ooxyev6h76jxou0a. Recheck freshness at each scan. An old report is never a grant to use stale signatures.
- **S5.** Signed worker checks rejected wrong tenants, workers, jobs, generations, stale leases and fences. The integration exercised a real private GET and denied altered key and generation URLs. The worker receives no database login. T5 database tests deny raw table access by each service login. Compose isolates the worker from the database network.
- **R3–R5.** Build 3rqipmsq28xqi2qi3uksf86h3 measured expired lease recovery after 120.12 seconds within the 125-second bound. Build i7yfp7u0k4pukkxybr1704qqe covered reclaims, late results, lost receipts, four attempts, concurrent operator replay, permanent failures, supersession before and after acceptance, and a delayed event against an injected deleted version. A single successful publication and audit survived replay.
- **Integration.** Builds u7cb1g60zv5ulxffpyqkexyzr and h9hjt9wqegjiwizqhxsets5ri exercised T6 upload and confirmation, T5 dispatch and acceptance, a scoped read, preloaded scanning, isolated extraction, atomic publication and WF-02 status projection. They used MinIO over TLS, real PostgreSQL, signed FastAPI test clients and the actual n8n Code node under Node. Searchable input produced two chunks. NO_TEXT, active content and malformed input produced zero chunks. The second run also verified that a completed clean scan stays recorded when parsing fails.

- **WF-02.** The authenticated webhook passed on n8n 2.50.20 (auydk378km6n2ile3t3czz9ch) and 3.7.6 (uis2nlil1ibbmgebjgar3zgh7). Both rejected the wrong header, projected success and retry as observe, and returned WF-16 for failure and quarantine. A prior 3.7.6 import raced SQLite initialization. The harness now waits for readiness before import. The tests used temporary credentials and isolated loopback. No n8n release was selected.

## Evidence hashes

SHA-256 of the reports and workflow tested in this run

```
ECA4690EF67FBA021777B2D79726CD230E66DFB88093A8F99D7A4265212FB2A6  results/7.0.1.json
26824B595744A2AD28980649AD84CE8C33FD9ED22DD2AD252BE470F43E432583  results/7.4.2.json
38606F8827E24B77FC8E5332A8B6FAFCCE52293357E8AFB4C0E28679286C4D44  WF-02.json
```

Regenerating the reports changes their timing and memory fields. Compare input and output hashes within each report for repeatability.

## Scope and open checks

The Compose configuration was validated and the service targets built. Verification used isolated BuildKit steps. The combined long-running Compose deployment, direct network reachability checks from that deployment, physical lifecycle drills, sustained capacity and independent security review remain unqualified. WF-02 returns a routing label. WF-16 remains responsible for operator alert delivery. Scanner positives were controlled. No real malware, customer evidence, OCR or model calls were used. Existing T0 and T1 exceptions remain open. Extraction and storage signing stay disabled by default.
