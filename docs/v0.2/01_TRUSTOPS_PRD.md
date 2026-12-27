# TRUSTOPS-PRD-001 · v0.2 · Product requirements

[Baseline](../v0.1/01_TRUSTOPS_PRD.md) · Amends §§5–7, 9–12. [Decision record](README.md)

## M1 user journey

Use two synthetic organisations A and B, distinct owners and contributors, separate reviewers and a member with different roles across A and B. The fixture count imposes no product-wide tenant limit. An owner invites a contributor. The contributor uploads a text-searchable PDF, tracks its outcome and can submit a replacement. An independent reviewer inspects page-linked extraction and the authorised clean source, then approves or rejects the exact evidence item. An operator can diagnose and recover eligible failures. Every material transition is attributable.

M1 covers IAM-01–05, the PDF subset of EVD-01–06 and OPS-01–03. Capture title, category, owner, sensitivity, effective date, review due date and optional expiry. Keep original filename as protected metadata. Evidence approval signifies acceptance of the source for its stated purpose. Technical implementation claims require evidence of implementation. Defer automated classification, indexing, questionnaire intake, AI, answer approval and export to subsequent milestones.

## PDF contract and outcomes

For the synthetic profile accept 1 byte through 10 MiB inclusive, 1–100 pages, up to 50 MiB decompressed and 2 million extracted characters. Require at least one page with non-whitespace text. Preserve one-based page locations and flag pages without text for reviewer inspection. No OCR. Verify PDF signature and structure after transport checks. Run full parser inspection only after clean scan.

| Condition | Outcome and permitted action |
|---|---|
| Empty, oversized or forbidden declared type | Reject session or confirmation. Expire staged bytes. |
| Digest, object identity or actual length mismatch | Quarantine, security audit, fresh upload required. |
| Malware or prohibited active/embedded content | Quarantine, block extraction publication and access. |
| Scanner unavailable or inconclusive | Keep isolated, retry transient errors within budget, then fail closed. |
| Disguised, malformed, encrypted, over page/decompression/resource limit | Reject with specific code. Require corrected input. |
| Scanned-only | Record needs_review with NO_TEXT. Request searchable replacement. Approval disabled. |
| Clean, valid, searchable | Publish ordered chunks for the single item. Enable review and authorised source access. |
| New confirmed version | Supersede old eligibility immediately. A rejected replacement requires another version. |

## Later pilot contract

- EVD-07 and WF-04 require a clean, current, approved and effective item with valid dates and completed indexing for retrieval. Start embedding only after approval and provider clearance. Repeat access and eligibility checks before model use, answer review, export generation and download.
- QST-01–06 preserve original question, location, order and mapping. Corrections append revisions. Duplicate suggestions support confirm/dismiss and preserve both questions. Only confirmed current question revisions can generate answers.
- ANS-01–08 and ANS-10 require a concise stored support reason at P0. Keep optional extended presentation at P1. Resolve citations against the exact authorised retrieval set. Require a reason per factual claim and referenced evidence or explicit lack of support. Missing, narrower, ambiguous or conflicting evidence blocks affirmative approval. Classify with the five existing support states. Require a corrected supported revision before export. Never store hidden reasoning.
- REV-01–04 require independent human approval of the latest revision for each confirmed question. Changes to questions, answers, mappings or source eligibility invalidate affected approvals for use. Preserve history. Block incomplete workbooks and return unresolved question IDs to authorised users. Generate approved-only XLSX in mapped order, rendering untrusted text as literal cells. No draft option, arbitrary formulas, external links or autonomous submission. Revalidate the frozen manifest before release. Regenerate after invalidation.
- Retain v0.1 pilot formats outside M1. Before pilot, specify per-format quantitative limits and supported workbook mappings, and evaluate every supported format. Proposed synthetic questionnaire cap is 100 confirmed questions per import.
