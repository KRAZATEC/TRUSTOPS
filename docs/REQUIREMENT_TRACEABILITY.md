# Requirement traceability

[Original PRD](v0.1/01_TRUSTOPS_PRD.md) with [v0.5 amendments](v0.5/README.md). M1 mappings indicate partial coverage. Follow the T references in the [source and evidence table](PROJECT_STATUS.md). Later milestones have no verified implementation, migration or test.

| ID | Requirement | Workstream | Acceptance |
|---|---|---|---|
| IAM-01 | Users authenticate through a supported OIDC provider or secure managed auth service | M1.2 · T2–3 | Backend validates issuer, audience, signature, expiry and subject; invalid tokens are rejected |
| IAM-02 | Users belong to one or more organisations through memberships | M1.2 · T2–3 | Every tenant operation is scoped to an active membership |
| IAM-03 | Roles govern permissions | M1.2 · T2–3 | Owner, Security Admin, Reviewer, Contributor and Viewer permissions are enforced server-side |
| IAM-04 | Users can be invited to an organisation | M1.2 · T2–3 | Invitation is time-limited, single-use, tied to the intended email and organisation |
| IAM-05 | Tenant context is established from authenticated membership, not trusted client-supplied organisation IDs | M1.2 · T2–3 | Forged or altered tenant IDs cannot grant access |
| IAM-06 | MFA policy can be enforced through the identity provider | M1.2 · T2–3 | Workspace policy and provider configuration are documented |
| EVD-01 | Upload supported evidence files | M1.3 · T4,6–8 | File type, size, checksum and malware-scan status are recorded; unsafe files are quarantined |
| EVD-02 | Store files in private object storage | M1.3 · T4,6–8 | No public bucket or permanent public URL; downloads require authorisation and short-lived access |
| EVD-03 | Maintain document versions | M1.3 · T4,6–8 | Updating a document creates a new immutable version; prior versions remain traceable until retention/deletion policy applies |
| EVD-04 | Extract text and locations | M1.3 · T4,6–8 | Extracted text is associated with page, sheet, row, heading or other available location metadata |
| EVD-05 | Maintain evidence metadata | M1.3 · T4,6–8 | Category, owner, sensitivity, status, effective date and review / expiry date are available |
| EVD-06 | Support review status | M1.3 · T4,6–8 | Uploaded, processing, needs-review, approved, rejected, superseded and quarantined states are distinguishable |
| EVD-07 | Search evidence within the current tenant | M3 | Search results are tenant-filtered before content is passed to an AI model |
| EVD-08 | Identify related evidence and duplicate documents | M3 | Similarity is a suggestion; a human can confirm or dismiss it |
| EVD-09 | Notify owners about review dates | M6 | Notifications are idempotent and respect configured schedules |
| QST-01 | Import XLSX and CSV questionnaires | M2 | Original file is preserved; supported question columns can be mapped by the user |
| QST-02 | Import text-searchable PDF questionnaires | M2 | Questions and page references are extracted; uncertain extraction is flagged for correction |
| QST-03 | Preserve original question text and source location | M2 | Original cell / row / sheet or PDF page metadata is retained where available |
| QST-04 | Categorise questions | M2 | Category suggestion is editable and never treated as evidence of compliance |
| QST-05 | Identify possible duplicate questions | M2 | Duplicate suggestions are reviewable; questions are not silently removed |
| QST-06 | Allow manual correction | M2 | Authorised users can edit question text, category and answer format with audit history |
| QST-07 | Support reusable customer-specific templates | M2 | Templates preserve mappings and can be versioned |
| ANS-01 | Retrieve evidence for each question | M3 | Retrieval is tenant-scoped, permission-aware and records the evidence version used |
| ANS-02 | Generate structured answer drafts | M4 | Model output conforms to a strict schema; invalid output is rejected or retried safely |
| ANS-03 | Use only provided sources for factual claims | M4 | Model instructions require abstention when evidence is insufficient; application independently validates cited IDs |
| ANS-04 | Assign support status | M4 | Each draft receives supported, partially_supported, unsupported, conflicting or needs_review status |
| ANS-05 | Store source citations | M4 | Each citation points to an existing evidence chunk and its immutable document version / location |
| ANS-06 | Detect source conflicts | M4 | Contradictions are raised for review; the system does not silently choose one source |
| ANS-07 | Preserve answer history | M4 | Revisions create new draft versions; prior versions and reviewer actions remain traceable |
| ANS-08 | Require human approval before external use | M5 | Only approved answer versions can be included in the approved export |
| ANS-09 | Reuse approved answers | M6 | Reuse is blocked or flagged if source evidence is stale, superseded or materially changed |
| ANS-10 | Provide a concise explanation of support status | M4 | Explanation cites source facts and limitations; no hidden chain-of-thought is stored or exposed |
| REV-01 | Reviewer can approve, reject, edit or request evidence | M5 | Action is permission-checked and audit logged with actor and timestamp |
| REV-02 | Reviewer can inspect supporting evidence | M5 | UI links to authorised source location and version |
| REV-03 | Exports contain only approved answer versions by default | M5 | Drafts are excluded unless explicitly exported as clearly marked drafts by an authorised user |
| REV-04 | Export supported XLSX format | M5 | Question ordering and mapped columns are preserved; export is downloadable through authorised access |
| OPS-01 | Track background jobs | M1.4 · T5 | Jobs have states, attempt count, correlation ID and safe retry behaviour |
| OPS-02 | Record security-relevant audit events | M1.4 · T5 | Audit records identify actor / service, organisation, action, target and time |
| OPS-03 | Handle workflow failures | M1.4 · T5 | Failed jobs are visible to operators; retry does not duplicate business records |
| OPS-04 | Provide dashboard analytics | M6 | Counts are labelled clearly and distinguish drafts from approved results |

## Additional acceptance cases

- N8N-01 · [T6 candidate](../t6/candidate.cjs) and [T7 observer](../t7/observe.cjs). Combined webhook and status evidence pending.
- N8N-02 · [T5 retries](../t5/test_delivery.py). Reproduce R1–R5 across both deployed versions.
- N8N-03 · [Service scans](../t9/candidate/summary.csv). Editor, trace, upgrade and restore review open.
- N8N-04 · [T1 manifest record](../t1/QUALIFICATION.md). Attestation and signed disposition pending.

- PDF-01 · T7 and T8, retention open
- PDF-02 · T7 and T8, retention open
- PDF-03 · T7 and T8, retention open
- PDF-04 · T7 and T8, retention open
- PDF-05 · T7 and T8, retention open
- PDF-06 · T7 and T8, retention open
- PDF-07 · T7 and T8, retention open
- PDF-08 · T7 and T8, retention open
- PDF-09 · T7 and T8, retention open
- PDF-10 · T7 and T8, retention open
- PDF-11 · T7 and T8, retention open
- PDF-12 · T7 and T8, retention open
- PDF-13 · T7 and T8, retention open
- PDF-14 · T7 and T8, retention open
- ROLE-01 · T2, T3 and T8
- ROLE-02 · T2, T3 and T8
- ROLE-03 · T2, T3 and T8
- ROLE-04 · T2, T3 and T8
- STOR-01 · T6 and T9, pilot cases 07–13 open
- STOR-02 · T6 and T9, pilot cases 07–13 open
- STOR-03 · T6 and T9, pilot cases 07–13 open
- STOR-04 · T6 and T9, pilot cases 07–13 open
- STOR-05 · T6 and T9, pilot cases 07–13 open
- STOR-06 · T6 and T9, pilot cases 07–13 open
- STOR-07 · T6 and T9, pilot cases 07–13 open
- STOR-08 · T6 and T9, pilot cases 07–13 open
- STOR-09 · T6 and T9, pilot cases 07–13 open
- STOR-10 · T6 and T9, pilot cases 07–13 open
- STOR-11 · T6 and T9, pilot cases 07–13 open
- STOR-12 · T6 and T9, pilot cases 07–13 open
- STOR-13 · T6 and T9, pilot cases 07–13 open

[Case definitions](v0.5/08_ACCEPTANCE_MATRIX.md) · [D/S/R/V coverage and limitations](../t9/QUALIFICATION.md#verification-matrix) · [Source inventory](REPOSITORY_INVENTORY.md)
