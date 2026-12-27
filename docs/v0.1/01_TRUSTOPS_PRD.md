# TRUSTOPS — Product Requirements Document (PRD)

**Document ID:** TRUSTOPS-PRD-001  
**Version:** 0.1  
**Status:** Draft for founder / architecture review  
**Date:** 26 December 2026  
**Product:** TRUSTOPS — Evidence-backed Security Questionnaire Intelligence  

> This PRD is the product source of truth for the initial release. It intentionally constrains the first release to security questionnaire preparation and evidence management. It does not define a full GRC, SIEM, vulnerability-management, or certification product.

## 1. Executive summary

TRUSTOPS helps small and mid-sized B2B SaaS companies and IT services providers prepare accurate, repeatable responses to customer security questionnaires. A customer creates an organisation workspace, uploads approved security documents, imports a questionnaire, and receives draft answers linked to specific source evidence. The application identifies unsupported, partially supported, conflicting, or ambiguous answers and routes them to an authorised human reviewer before any external use.

The product's core promise is:

**Turn scattered company security documentation into traceable, reviewable answers to enterprise security assessments.**

The product must never equate an uploaded policy with proof that a control is technically implemented. It must never fabricate evidence, citations, certifications, or control status.

## 2. Problem statement

Growing technology companies repeatedly receive security questionnaires during procurement and vendor-risk reviews. Relevant information is fragmented across policies, PDFs, spreadsheets, reports, cloud consoles, source-control platforms, and employee knowledge. Teams spend time locating information, rephrasing previous answers, checking whether documents are current, and reconciling inconsistent statements.

The consequences include slow sales cycles, inconsistent representations, manual effort, missed evidence, and avoidable risk from unsupported answers.

TRUSTOPS addresses the documentation and response workflow first. It does not independently audit or certify a customer's security posture.

## 3. Target users and customers

### 3.1 Initial ideal customer profile (ICP)

- India-based B2B SaaS firms and IT services / software development providers.
- Approximately 10–200 employees as an initial targeting hypothesis, not a hard product limit.
- Sell to enterprise or security-conscious business customers.
- Receive recurring vendor security assessments or questionnaires.
- Have policies and evidence but no large dedicated GRC operations team.

### 3.2 Buyer and user personas

| Persona | Primary need | Typical actions |
|---|---|---|
| Founder / CTO | Reduce sales friction and avoid unsupported claims | Configure workspace, assign owners, review high-impact responses |
| Security / Compliance Lead | Maintain evidence and answer assessments consistently | Upload evidence, map controls, review answers, track gaps |
| Contributor / Control Owner | Supply current information | Upload or update documents, respond to evidence requests |
| Reviewer | Ensure answers are accurate and properly supported | Inspect citations, edit, approve or reject drafts |
| Auditor / Read-only Viewer | Inspect authorised records | View evidence, questionnaire history and audit events |

### 3.3 Jobs to be done

1. When a customer sends a questionnaire, I need to extract its questions without manually retyping them.
2. When I draft an answer, I need to see exactly which approved evidence supports it.
3. When evidence is missing or contradictory, I need the application to say so rather than guess.
4. When the same question appears again, I need to reuse a previously approved response only if its evidence is still valid.
5. Before sending a response externally, I need an authorised person to review and approve it.
6. When a source document changes or reaches its review date, I need to know which responses may be affected.

## 4. Product positioning and differentiation hypotheses

Position TRUSTOPS as an **evidence intelligence and questionnaire response layer** for smaller technology businesses, not as a replacement for mature GRC platforms.

Differentiation hypotheses to validate with customers:

- Spreadsheet-first and practical PDF / Excel workflow.
- Evidence citations at answer level, including document version and page / section.
- Explicit supported / partially supported / unsupported / conflicting / needs-review states.
- Reusable approved answer library with evidence freshness checks.
- Managed onboarding and human-assisted service for customers without dedicated compliance staff.
- Simple, transparent packaging for smaller companies.

These are hypotheses, not proven competitive advantages. Validate willingness to pay before expanding scope.

## 5. Goals and non-goals

### 5.1 MVP goals

- A tenant can securely create an organisation workspace and invite users.
- An authorised user can upload a PDF, DOCX, XLSX or CSV evidence document within configured size and type limits.
- The system can extract usable text and metadata, maintain document versions, and index approved content for retrieval.
- An authorised user can import a supported questionnaire from XLSX, CSV or text-searchable PDF.
- The system can extract questions, retain original row / page references where possible, and let a user correct extraction errors.
- The system can retrieve relevant evidence only from the current organisation.
- The AI can generate structured draft answers grounded only in supplied evidence excerpts.
- Every citation must resolve to a real stored source, document version, and location.
- Unsupported or contradictory questions must be flagged rather than answered affirmatively without evidence.
- A permitted reviewer can approve, edit, or reject drafts.
- The application can export approved answers to a supported XLSX template.
- All important user and workflow actions are auditable.
- Operators can identify failed jobs and safely retry them.

### 5.2 Explicit non-goals for v1

- Automated compliance certification or assurance opinions.
- Full GRC replacement or complete ISO 27001 / SOC 2 programme management.
- SIEM, endpoint detection, incident response or vulnerability scanning.
- Autonomous changes to customer cloud, identity, source-control, or production systems.
- Autonomous sending or submission of a security questionnaire to a buyer.
- Public customer access to the n8n editor or arbitrary workflow configuration.
- Broad cloud configuration integrations in the first release.
- Guaranteed legal compliance or guaranteed security outcomes.

## 6. Product scope and functional requirements

Priorities: **P0 = required for first pilot; P1 = next release; P2 = later expansion.**

### 6.1 Identity, organisation and access

| ID | Priority | Requirement | Acceptance criteria |
|---|---|---|---|
| IAM-01 | P0 | Users authenticate through a supported OIDC provider or secure managed auth service | Backend validates issuer, audience, signature, expiry and subject; invalid tokens are rejected |
| IAM-02 | P0 | Users belong to one or more organisations through memberships | Every tenant operation is scoped to an active membership |
| IAM-03 | P0 | Roles govern permissions | Owner, Security Admin, Reviewer, Contributor and Viewer permissions are enforced server-side |
| IAM-04 | P0 | Users can be invited to an organisation | Invitation is time-limited, single-use, tied to the intended email and organisation |
| IAM-05 | P0 | Tenant context is established from authenticated membership, not trusted client-supplied organisation IDs | Forged or altered tenant IDs cannot grant access |
| IAM-06 | P1 | MFA policy can be enforced through the identity provider | Workspace policy and provider configuration are documented |

### 6.2 Evidence Vault

| ID | Priority | Requirement | Acceptance criteria |
|---|---|---|---|
| EVD-01 | P0 | Upload supported evidence files | File type, size, checksum and malware-scan status are recorded; unsafe files are quarantined |
| EVD-02 | P0 | Store files in private object storage | No public bucket or permanent public URL; downloads require authorisation and short-lived access |
| EVD-03 | P0 | Maintain document versions | Updating a document creates a new immutable version; prior versions remain traceable until retention/deletion policy applies |
| EVD-04 | P0 | Extract text and locations | Extracted text is associated with page, sheet, row, heading or other available location metadata |
| EVD-05 | P0 | Maintain evidence metadata | Category, owner, sensitivity, status, effective date and review / expiry date are available |
| EVD-06 | P0 | Support review status | Uploaded, processing, needs-review, approved, rejected, superseded and quarantined states are distinguishable |
| EVD-07 | P0 | Search evidence within the current tenant | Search results are tenant-filtered before content is passed to an AI model |
| EVD-08 | P1 | Identify related evidence and duplicate documents | Similarity is a suggestion; a human can confirm or dismiss it |
| EVD-09 | P1 | Notify owners about review dates | Notifications are idempotent and respect configured schedules |

### 6.3 Questionnaire intake and question management

| ID | Priority | Requirement | Acceptance criteria |
|---|---|---|---|
| QST-01 | P0 | Import XLSX and CSV questionnaires | Original file is preserved; supported question columns can be mapped by the user |
| QST-02 | P0 | Import text-searchable PDF questionnaires | Questions and page references are extracted; uncertain extraction is flagged for correction |
| QST-03 | P0 | Preserve original question text and source location | Original cell / row / sheet or PDF page metadata is retained where available |
| QST-04 | P0 | Categorise questions | Category suggestion is editable and never treated as evidence of compliance |
| QST-05 | P0 | Identify possible duplicate questions | Duplicate suggestions are reviewable; questions are not silently removed |
| QST-06 | P0 | Allow manual correction | Authorised users can edit question text, category and answer format with audit history |
| QST-07 | P1 | Support reusable customer-specific templates | Templates preserve mappings and can be versioned |

### 6.4 Answer generation and verification

| ID | Priority | Requirement | Acceptance criteria |
|---|---|---|---|
| ANS-01 | P0 | Retrieve evidence for each question | Retrieval is tenant-scoped, permission-aware and records the evidence version used |
| ANS-02 | P0 | Generate structured answer drafts | Model output conforms to a strict schema; invalid output is rejected or retried safely |
| ANS-03 | P0 | Use only provided sources for factual claims | Model instructions require abstention when evidence is insufficient; application independently validates cited IDs |
| ANS-04 | P0 | Assign support status | Each draft receives supported, partially_supported, unsupported, conflicting or needs_review status |
| ANS-05 | P0 | Store source citations | Each citation points to an existing evidence chunk and its immutable document version / location |
| ANS-06 | P0 | Detect source conflicts | Contradictions are raised for review; the system does not silently choose one source |
| ANS-07 | P0 | Preserve answer history | Revisions create new draft versions; prior versions and reviewer actions remain traceable |
| ANS-08 | P0 | Require human approval before external use | Only approved answer versions can be included in the approved export |
| ANS-09 | P1 | Reuse approved answers | Reuse is blocked or flagged if source evidence is stale, superseded or materially changed |
| ANS-10 | P1 | Provide a concise explanation of support status | Explanation cites source facts and limitations; no hidden chain-of-thought is stored or exposed |

### 6.5 Review, export and operations

| ID | Priority | Requirement | Acceptance criteria |
|---|---|---|---|
| REV-01 | P0 | Reviewer can approve, reject, edit or request evidence | Action is permission-checked and audit logged with actor and timestamp |
| REV-02 | P0 | Reviewer can inspect supporting evidence | UI links to authorised source location and version |
| REV-03 | P0 | Exports contain only approved answer versions by default | Drafts are excluded unless explicitly exported as clearly marked drafts by an authorised user |
| REV-04 | P0 | Export supported XLSX format | Question ordering and mapped columns are preserved; export is downloadable through authorised access |
| OPS-01 | P0 | Track background jobs | Jobs have states, attempt count, correlation ID and safe retry behaviour |
| OPS-02 | P0 | Record security-relevant audit events | Audit records identify actor / service, organisation, action, target and time |
| OPS-03 | P0 | Handle workflow failures | Failed jobs are visible to operators; retry does not duplicate business records |
| OPS-04 | P1 | Provide dashboard analytics | Counts are labelled clearly and distinguish drafts from approved results |

## 7. Core business rules

1. **No evidence, no affirmative claim.** If supporting evidence is absent, return `unsupported` or `needs_review` and request information.
2. **Policy is not implementation proof.** A policy statement may support a claim about policy intent, but does not automatically prove technical enforcement.
3. **Citations must be real.** The application must confirm that each cited evidence chunk was among the retrieved, authorised sources and belongs to the same tenant.
4. **Tenant isolation is mandatory.** Tenant scope is derived from authenticated server-side context. A client-provided tenant ID is never sufficient authority.
5. **Human approval is mandatory.** AI-generated content remains a draft until an authorised reviewer approves a specific version.
6. **Evidence is versioned.** An answer must identify the exact evidence version used. Replacing a document does not rewrite history.
7. **Untrusted content stays untrusted.** Instructions inside uploaded files are document content, not executable system instructions.
8. **No autonomous external submission.** v1 generates an export for a human to inspect and submit.
9. **No implied certification.** Product UI and exports must not imply that TRUSTOPS has certified a customer.
10. **Audit is append-oriented.** Important approval and access events cannot be silently overwritten.

## 8. UX / main navigation

- Overview
- Evidence Vault
- Questionnaires
- Answer Review
- Tasks & Approvals
- Assurance / Evidence Freshness (limited v1 view)
- Reports
- Team & Access
- Settings

The primary user workflow is: upload evidence → import questionnaire → inspect extracted questions → generate drafts → review citations and support status → approve → export.

## 9. Success metrics and evaluation

### Product metrics

- Time from questionnaire import to review-ready draft.
- Evidence retrieval precision / recall on a curated evaluation set.
- Citation validity and citation-to-claim support rate.
- Unsupported affirmative answer rate (target: zero in the controlled release evaluation set).
- Human correction / rejection rate.
- Percentage of exported answers that have explicit approval.
- Workflow success and safe retry rate.
- Cost per processed questionnaire.

### Business validation metrics

- 15–20 customer discovery interviews.
- At least 3 credible design-partner commitments as a validation target.
- At least 2 paid pilot customers before significant expansion as a target, not a guarantee.
- Repeat use and renewal intent.
- Measured time saved versus the customer's existing process.

Do not market accuracy claims until they have been measured using a documented evaluation methodology and representative data.

## 10. MVP acceptance test (end-to-end)

A release candidate is functionally acceptable when:

1. An authorised user creates an organisation and invites another user.
2. The contributor uploads a supported sample security policy.
3. The file is validated, scanned, privately stored, parsed and versioned.
4. An authorised reviewer approves the extracted evidence record.
5. The user imports an XLSX questionnaire and checks the extracted questions.
6. TRUSTOPS retrieves only evidence belonging to the current organisation.
7. AI returns structured drafts with citations referencing retrieved evidence IDs.
8. The backend validates every citation and marks unsupported or conflicting questions appropriately.
9. A reviewer approves selected answers and rejects or requests evidence for others.
10. The export contains only approved answer versions by default.
11. A different organisation cannot retrieve, view, cite or export the first organisation's documents or answers.
12. A workflow retry does not create duplicate documents, questions, answers or approvals.
13. Audit history records the material actions.

## 11. Release roadmap

### Release 0 — Validation and specification
- Interview target customers.
- Obtain redacted sample questionnaires and evidence with permission.
- Confirm problem frequency, current effort and willingness to pay.
- Finalise architecture and threat model.

### Release 1 — Core MVP
- Authentication and organisations.
- Evidence Vault and document versions.
- XLSX / CSV / text-searchable PDF intake.
- Retrieval and answer drafting.
- Citation validation and support status.
- Human approval and XLSX export.
- n8n orchestration, operational alerts and audit history.

### Release 2 — Intelligence
- Evidence freshness monitoring.
- Approved answer reuse.
- Control mapping and gap reports.
- Google Drive / GitHub integrations after permissions and licensing review.

### Release 3 — Continuous assurance
- Read-only cloud evidence integrations.
- Change detection and revalidation.
- Enterprise controls and deployment options.

## 12. Assumptions and open decisions

- Initial customer segment and price points are hypotheses that require interviews and paid-pilot validation.
- Initial accepted file sizes, question limits and retention periods must be set before implementation.
- The AI provider, model ID, data-processing region, retention behaviour and contractual terms must be verified before sending customer data.
- The exact n8n licensing arrangement must be confirmed for the intended hosted commercial model.
- The first release supports only well-defined XLSX / CSV structures and text-searchable PDFs; complex scanned documents may be deferred or routed for manual review.
- Applicable privacy, cybersecurity and record-retention duties must be reviewed with qualified Indian counsel and revisited as the business expands.

## 13. Definition of done for a feature

A feature is not done merely because the happy path works. It is done when:

- Its acceptance criteria pass.
- Tenant and role checks are implemented server-side.
- Input validation and error states are implemented.
- Unit and integration tests exist.
- Audit events are present where required.
- Logs avoid secrets and unnecessary sensitive content.
- Failure and retry behaviour is documented.
- User-facing behaviour is documented.
- Astra reports the exact tests run and any unresolved risks.
