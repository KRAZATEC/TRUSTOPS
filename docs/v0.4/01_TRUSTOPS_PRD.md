# TRUSTOPS-PRD-001 · v0.4 · Product requirements

[Baseline](../v0.1/01_TRUSTOPS_PRD.md) · Amends §§5–7, 9–12. [Decision record](README.md)

## M1 user journey

Use two synthetic organisations A and B, distinct owners and contributors, separate reviewers and a member with different roles across A and B. The fixture count imposes no product-wide tenant limit. An owner invites a contributor. The contributor uploads a PDF, tracks its outcome and can request that an Owner or Security Admin submit a replacement. An independent reviewer inspects page-linked extraction and the authorised clean source, then approves or rejects the exact evidence item. An operator can diagnose and recover eligible failures. Every material transition is attributable.

M1 covers IAM-01–05, the PDF subset of EVD-01–06 and OPS-01–03. Capture title, category, owner, sensitivity, effective date, review due date and optional expiry. Keep original filename as protected metadata. Evidence approval signifies acceptance of the source for its stated purpose. Technical implementation claims require evidence of implementation. Defer automated classification, indexing, questionnaire intake, AI, answer approval and export to subsequent milestones.

## PDF contract and outcomes

For the synthetic profile accept 1 byte through 10 MiB inclusive, 1–100 pages, up to 50 MiB decompressed and 2 million extracted characters. Verify the PDF signature after transport checks. Run structural inspection and extraction only after a clean scan. Reject malformed, encrypted, unsafe or over-limit PDFs as specified below. A structurally valid, clean, in-limit PDF qualifies for classification regardless of text presence. M1 performs no OCR.

Classify a page as blank when its extracted text is empty or consists entirely of Unicode White_Space characters. A PDF is searchable when at least one page is nonblank. Publish original page records with one-based locations for every page in a searchable PDF. Keep blank-page markers at their original positions, including scanned pages, and generate chunks only from nonblank pages. A PDF with all blank pages enters NO_TEXT. Store safe metadata and replacement guidance only. Publish zero page or chunk records and keep the original private under the lifecycle policy.

| Condition | Outcome and permitted action |
|---|---|
| Empty, oversized or forbidden declared type | Reject invalid reservation. Quarantine actual length mismatches. |
| Digest, object identity or actual length mismatch | Quarantine, security audit, fresh upload required. |
| Malware or prohibited active/embedded content | Quarantine, block extraction publication and access. |
| Scanner unavailable or inconclusive | Keep isolated, retry transient errors within budget, then fail closed. |
| Disguised, malformed, encrypted, over page/decompression/resource limit | Reject with specific code. Require corrected input. |
| Clean and structurally valid, all pages blank or whitespace-only | Job succeeded, scan clean, extraction no_text, item needs_review with NO_TEXT, review blocked. Permit authorised metadata inspection only. Disable download, approval, indexing and retrieval. Request a searchable replacement. |
| Clean, valid, searchable | Publish ordered chunks for the single item. Enable review and authorised source access. |
| New confirmed version | Supersede old eligibility immediately. A rejected replacement requires another version. |

## M1 normative lifecycle · B1, B4, R6

The state below is authoritative for all chapters. Document current_version points to the last confirmed version even when unusable. Content is immutable. Processing, currency, review and retention are separate attributes. Each confirmed version has exactly one item. Only listed transitions are permitted. All changes use locked rows, actor and expected-state checks and an audit event in one backend transaction per row below. Storage I/O occurs outside database transactions. A stale command has zero domain side effects. Idempotent retries return the original receipt.

| Actor and condition | Atomic change and side effects | Permitted next outcome |
|---|---|---|
| Authorised uploader reserves new document, or Owner/Admin reserves replacement against current predecessor | Session reserved, document pending if new. Reserve key, quota and candidate ID. Existing pointer stays intact. | Confirm, cancel, expire or isolate |
| Uploader cancels, deadline passes, or predecessor changed | Session cancelled, expired or stale. Release quota and schedule orphan cleanup. Remove empty pending shell after cleanup. | Terminal session |
| Backend cannot verify store temporarily | Keep reserved until expiry. Publish nothing. | Retry confirmation before expiry |
| Backend detects wrong identity, changed bytes, length or digest before confirmation | Session quarantined. Isolate bytes, release active slot, record incident. | Terminal session, fresh upload |
| Same active uploader confirms verified generation with matching predecessor and required warning acknowledgement | Session confirmed. Document active, version current, item pending, scan pending, extraction pending, review blocked, event pending. Apply supersession below in this same commit. | Dispatch |
| Backend confirms replacement | Mark predecessor superseded, revoke use and unpublished results, cancel open jobs/events, fence leases. Preserve prior decisions and provenance. | Historical until purge, no fallback |
| Dispatcher and WF-01 accept current event | Event accepted and job queued together. On dispatch failure follow chapter 04 retry_wait or dead_letter. | Claim or authorised transient replay |
| Backend leases eligible job | Job running, item processing, scan pending, extraction pending, review blocked. Record attempt and fence. Intermediate scan/parse progress stays worker-local. | Complete, fail, expire or cancel |
| Worker reports scanner unavailable, transient storage outage, parser timeout or lease expires | Backend records observed stage, scan error if unavailable, extraction timeout if reported, otherwise pending for uncompleted stages. Discard partial output. Job retry_wait, item pending. At budget exhaustion job failed and item failed. | Reclaim when due or audited transient replay after exhaustion |
| Worker reports malware, digest mismatch or active content | Job and item quarantined. Record infected, integrity_error or clean scan as observed, extraction blocked or discarded. Fence reads and suppress all output. | Terminal, fresh version only |
| Invalid format, encrypted, malformed, hard resource/output limit or invalid result | Job failed, item failed, scan as observed, extraction failed or blocked. No page publication. | Permanent, corrected version required |
| Clean searchable result validated | Job succeeded, scan clean, extraction succeeded, item needs_review, review pending. Commit pages and chunks together. | Independent approve or reject |
| Clean structurally valid result with every page blank | Job succeeded, scan clean, extraction no_text, item needs_review with NO_TEXT, review blocked. Show safe metadata and replacement guidance only. | Terminal for version. No download, approval, chunks, indexing or retrieval |
| Independent authorised reviewer decides current eligible item | Append one decision. Review and item become approved or rejected. Rejection revokes access to content. | Terminal decision, replacement or deletion |
| Date boundary reached | Derive inactive before effective time or stale at due/expiry on every access. Preserve decisions. | Wait for effective date or replace stale version |
| Lifecycle service starts deletion or test teardown | Mark deletion_pending, deny grants, cancel sessions and unfinished work, fence leases. Record hold if applicable. | Hold release or purge |
| Lifecycle service verifies hold release and purge receipts | Remove derived and original content by exact generation. Record tombstone and deleted state after reconciliation. | Terminal. Partial cleanup stays pending and retries |
| Restore operator loads isolated snapshot | Mark restoring, suspend dispatch and access, replay purge ledger, invalidate leases and verify every generation/hash and pointer. | Restore surviving state only after checks. Missing or mismatched content remains isolated. Deleted data stays deleted. |

Only current, effective, clean, successfully extracted items with pending review may be decided. Only those or approved equivalents may be downloaded under chapter 05. Partial-text PDFs expose empty-page markers for inspection. M1 publishes private review material only. Pilot retrieval also requires approval and completed indexing. A temporary failure cannot promote content. A replacement that fails never reactivates its predecessor.

## Later pilot contract

- EVD-07 and WF-04 require a clean, current, approved and effective item with valid dates and completed indexing for retrieval. Start embedding only after approval and provider clearance. Repeat access and eligibility checks before model use, answer review, export generation and download.
- QST-01–06 preserve original question, location, order and mapping. Corrections append revisions. Duplicate suggestions support confirm/dismiss and preserve both questions. Only confirmed current question revisions can generate answers.
- ANS-01–08 and ANS-10 require a concise stored support reason at P0. Keep optional extended presentation at P1. Resolve citations against the exact authorised retrieval set. Require a reason per factual claim and referenced evidence or explicit lack of support. Missing, narrower, ambiguous or conflicting evidence blocks affirmative approval. Classify with the five existing support states. Require a corrected supported revision before export. Never store hidden reasoning.
- REV-01–04 require independent human approval of the latest revision for each confirmed question. Changes to questions, answers, mappings or source eligibility invalidate affected approvals for use. Preserve history. Block incomplete workbooks and return unresolved question IDs to authorised users. Generate approved-only XLSX in mapped order, rendering untrusted text as literal cells. No draft option, arbitrary formulas, external links or autonomous submission. Revalidate the frozen manifest before release. Regenerate after invalidation.
- Retain v0.1 pilot formats outside M1. Before pilot, specify per-format quantitative limits and supported workbook mappings, and evaluate every supported format. Proposed synthetic questionnaire cap is 100 confirmed questions per import.
