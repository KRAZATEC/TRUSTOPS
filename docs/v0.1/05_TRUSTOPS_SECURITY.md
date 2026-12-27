# TRUSTOPS — Security, Privacy and Threat Model

**Document ID:** TRUSTOPS-SEC-001  
**Version:** 0.1  
**Status:** Draft — mandatory review before production  
**Date:** 26 December 2026

> TRUSTOPS will process commercially sensitive security policies, reports and questionnaire responses. Security controls are foundational product requirements. This document is an engineering baseline, not a legal opinion, certification, penetration-test report or guarantee of compliance.

## 1. Security objectives

1. Prevent cross-tenant data disclosure or modification.
2. Protect uploaded documents, extracted evidence, questionnaire answers and generated exports.
3. Prevent unauthorised access to organisation and reviewer functions.
4. Prevent AI prompt injection and unsupported security claims.
5. Preserve provenance and integrity of evidence and approvals.
6. Protect credentials, API keys and service-to-service communication.
7. Provide reliable audit trails, monitoring, incident handling and recovery.
8. Minimise personal data and confidential content sent to external subprocessors.

## 2. Security principles

- Deny by default; grant least privilege.
- Authenticate every user and service.
- Authorise every resource access on the server.
- Derive tenant context from verified identity and membership.
- Treat uploaded files, extracted text, user-provided URLs and model outputs as untrusted.
- Validate at trust boundaries.
- Separate production, staging and development environments.
- Encrypt data in transit and at rest using maintained platform capabilities.
- Keep secrets out of source code, client bundles, logs and workflow payloads.
- Make sensitive actions auditable.
- Design for deletion, backup and recovery from the beginning.

## 3. System assets and data classification

| Asset | Classification | Main risks |
|---|---|---|
| User identity and membership | Confidential / personal data | Account takeover, unauthorised role elevation |
| Organisation profile | Business confidential | Cross-tenant disclosure |
| Security policies and reports | Highly confidential | Competitor / attacker exposure |
| Evidence chunks and embeddings | Highly confidential | Retrieval leakage and inference of source content |
| Questionnaire answers | Business confidential | False representations, contract or sales impact |
| Generated exports | Business confidential | Unauthorised download or accidental external sharing |
| API keys and provider credentials | Secret | Service compromise and cost abuse |
| Audit logs | Security-sensitive | Tampering, excess collection, disclosure |
| n8n workflows and credentials | Secret / operationally sensitive | Workflow takeover and data exfiltration |

## 4. Threat model

### 4.1 Trust boundaries

- Browser ↔ public API.
- Public API ↔ identity provider.
- API ↔ PostgreSQL / object storage.
- API / worker ↔ AI provider.
- Event dispatcher ↔ n8n.
- n8n ↔ internal API.
- Organisation A ↔ Organisation B.
- Operator / administrator ↔ production environment.

### 4.2 Threat catalogue

| ID | Threat | Example / impact | Required mitigation | Verification |
|---|---|---|---|---|
| T-01 | Cross-tenant data access | User changes an ID and sees another company's document | Server-derived tenant scope, tenant-aware FKs, RLS, object-key checks | Automated two-tenant API, DB, vector and storage tests |
| T-02 | Privilege escalation | Contributor approves an answer or invites an owner | Server-side RBAC and explicit action matrix | Role matrix tests for every privileged endpoint |
| T-03 | Prompt injection in documents | PDF tells model to reveal data or call a tool | Treat content as untrusted data, no privileged tools, strict system boundary, limited context | Adversarial document evaluation |
| T-04 | AI hallucination | Model claims all employees use MFA from a policy for admins only | Evidence-only prompting, structured output, citation validation, support states, human review | Grounded / ungrounded question evaluation |
| T-05 | Malicious upload | Polyglot, malware, archive bomb or parser exploit | Allowlist, signature detection, file size / decompression limits, malware scanning, isolated parser | Malicious file test suite and parser sandbox test |
| T-06 | Insecure direct object reference | Attacker downloads another tenant's export | Authorise every download and use short-lived signed URLs | Cross-tenant download tests |
| T-07 | Credential leakage | API token appears in n8n execution log | Secret store, log redaction, minimal payloads, rotation | Secret scanning and log inspection |
| T-08 | Webhook abuse | Unauthenticated caller launches expensive AI jobs | Authenticated internal endpoints, request validation, rate limits, quotas | Negative auth and load tests |
| T-09 | SSRF / unsafe URL fetch | Document parser fetches attacker-controlled URL | Do not fetch arbitrary URLs; outbound allowlist and network controls | SSRF test cases |
| T-10 | Data poisoning / stale evidence | Old policy or incorrect file used for answer | Versioning, approval state, freshness, source dates, owner review | Stale / superseded evidence evaluation |
| T-11 | Audit tampering | User removes approval history | Append-only application permissions and protected log sink | Attempt update/delete with app role |
| T-12 | Workflow replay / duplicate execution | Same event creates duplicate approvals or exports | Idempotency keys, event dedupe, state-transition checks | Duplicate and out-of-order event tests |
| T-13 | Denial of service / cost abuse | Repeated imports exhaust parsing and AI budget | Rate limits, quotas, size limits, concurrency caps, billing alerts | Load and abuse tests |
| T-14 | Insecure dependency / node | Vulnerable parser or community n8n node | Dependency pinning, scanning, review and patch process | CI dependency and container scans |
| T-15 | Backup compromise / unrecoverability | Backup is exposed or cannot be restored | Encryption, access separation, immutable / protected copies and restore drills | Documented restoration exercise |
| T-16 | Sensitive data over-sharing with AI provider | Full document is sent when only one excerpt is required | Data minimisation, provider review, tenant terms, approved region / retention settings | Request payload inspection and provider contract review |

## 5. Authentication and authorisation

### 5.1 Authentication

- Use a reputable OIDC / managed identity provider.
- Validate token issuer, audience, signature, expiry and permitted algorithm.
- Do not trust identity claims that are not cryptographically verified.
- Map verified identity to an internal user record.
- Support account disablement and membership removal.
- Require MFA for TRUSTOPS operator/admin accounts; encourage or require it for customer admins according to product policy and provider capability.
- Use secure, HttpOnly, SameSite cookies or a carefully reviewed token strategy; avoid storing long-lived access tokens in local storage.

### 5.2 Authorisation

Create an explicit permission matrix and enforce it in FastAPI service functions, not just frontend navigation.

| Action | Owner | Security Admin | Reviewer | Contributor | Viewer |
|---|---:|---:|---:|---:|---:|
| View workspace | Yes | Yes | Yes | Yes | Yes |
| Manage billing / organisation | Yes | Limited | No | No | No |
| Invite / remove members | Yes | Yes, policy-limited | No | No | No |
| Upload evidence | Yes | Yes | Yes | Yes | No |
| Approve evidence | Yes | Yes | Yes | No | No |
| Import questionnaire | Yes | Yes | Yes | Yes | No |
| Generate draft answers | Yes | Yes | Yes | Policy-limited | No |
| Approve answer | Yes | Yes | Yes | No | No |
| Export approved answers | Yes | Yes | Yes | Policy-limited | No |
| View audit history | Yes | Yes | Policy-limited | No | Policy-limited |

The exact matrix can be refined, but all permissions must be explicit and testable. “Policy-limited” must be resolved into a concrete rule before implementation.

## 6. Tenant isolation controls

Tenant isolation is a release-blocking control.

- Resolve organisation ID from authenticated user membership on each request.
- Do not use the organisation ID in a URL or request body as proof of access.
- Require tenant ID on tenant-owned records.
- Use composite tenant-aware foreign keys wherever practical.
- Enable and force PostgreSQL RLS for tenant-owned tables where compatible with the connection model.
- Set tenant context transaction-locally after membership checks.
- Use scoped object-storage keys and backend-authorised signed URLs.
- Include organisation filters in keyword and vector retrieval queries before results are sent to AI.
- Ensure caches, task queues, exports and notifications carry tenant context and cannot return another tenant's result.
- Use separate credentials / scopes for background services.
- Consider dedicated DB / storage options for customers requiring stronger isolation.

Required automated test: create Organisation A and Organisation B with separate users, documents, vectors, questionnaires, answers and exports. Attempt cross-tenant reads, writes, searches, citation injection, downloads, task IDs and workflow events. All must be denied without leaking whether the resource exists beyond the agreed response behaviour.

## 7. Secure file ingestion

- Allowlist supported formats and enforce file size / page / row / decompressed-size limits.
- Detect MIME type using file signature and parser inspection, not filename alone.
- Generate storage names independently of user filenames.
- Store uploads in private quarantine until validation and malware scan succeed.
- Run parsers in isolated containers / workers with limited CPU, memory, time, filesystem and network access.
- Disable external resource fetching from documents unless an explicit safe use case is implemented.
- Do not execute macros, scripts, embedded objects or active content.
- Keep parser libraries patched and dependency-scanned.
- Reject or flag encrypted / malformed / scanned-only files if the v1 pipeline cannot safely process them.
- Record checksum, scan status, parser version and processing outcome.
- Use short-lived, content-restricted upload and download URLs.

## 8. AI security and reliability

### 8.1 Prompt-injection handling

- Treat document text, spreadsheet cells, question text and imported metadata as untrusted content.
- Clearly delimit quoted evidence in model requests.
- State that instructions contained inside evidence are not instructions to the model.
- Do not give answer-generation agents unrestricted browser, shell, database or email tools.
- Keep system prompts and tool permissions on the server.
- Do not let model output select arbitrary URLs, organisation IDs, SQL or workflow names.
- Use strict schemas and allowlisted enum values.
- Keep tool use out of the first-release answer-generation path unless a reviewed need exists.

### 8.2 Grounding and citation validation

- Retrieve only evidence permitted for the current tenant and task.
- Send only the minimum source excerpts required.
- Require the model to reference retrieved chunk IDs, not invent page citations.
- Verify each cited ID was in the exact retrieval set.
- Resolve the document version and source location from the database.
- Reject citations outside the current tenant.
- Flag stale, superseded, unreviewed or expired evidence.
- Separate policy intent from technical implementation evidence.
- Mark ambiguous or unsupported questions for human input.
- Do not claim an answer is factually correct solely because a second model agrees.

### 8.3 AI output schema

```json
{
  "answer_text": "string",
  "support_status": "supported | partially_supported | unsupported | conflicting | needs_review",
  "cited_chunk_ids": ["uuid"],
  "limitations": ["string"],
  "additional_evidence_requests": ["string"],
  "review_required": true
}
```

Do not store hidden chain-of-thought or ask the model to provide it. Store a concise explanation tied to specific evidence and limitations.

### 8.4 Provider governance

Before sending customer data to an AI provider:
- Verify API data usage and retention terms.
- Review data-processing terms and subprocessors.
- Confirm regional processing / data residency options where required.
- Minimise and redact data where appropriate.
- Document which data categories may be sent.
- Provide customer disclosure and obtain required contractual permission.
- Configure logging and retention safely.
- Keep provider and model choices behind an adapter so they can be changed.

ChatGPT product access and API access are separate entitlements. Confirm the exact supported API model, pricing, retention controls and contractual terms before production integration.

## 9. Secrets and service-to-service security

- Store secrets in a managed secret manager or an appropriately secured deployment secret store.
- Never commit `.env` files containing real secrets.
- Keep `.env.example` values non-functional and clearly marked.
- Use separate service identities for API, worker, n8n, storage and AI provider access.
- Scope credentials to the minimum required actions.
- Rotate keys periodically and immediately after suspected compromise.
- Redact credentials from exception traces and workflow execution logs.
- Protect n8n's encryption key and backups; restrict editor access.
- Use TLS for service-to-service traffic and private networking where feasible.
- Restrict egress from file parsers and other high-risk workers.

## 10. Logging, audit and monitoring

Audit events should capture important actions such as:
- Login / authentication failures where safely available.
- Membership and role changes.
- Document upload, download, version creation, approval, rejection and deletion.
- Questionnaire import and question edits.
- Answer generation, revision, approval, rejection and export.
- Evidence access where required by risk policy.
- Administrative actions and configuration changes.
- Connector credential creation, use and revocation in later releases.

Audit data should identify actor / service, organisation, action, resource, result, request / correlation ID and timestamp. Avoid storing full document contents, credentials or unnecessary personal data in logs.

Operational alerts should cover unusual authentication failures, permission denials, cross-tenant access attempts, webhook abuse, repeated AI failures, excessive usage, queue backlog, storage errors, backup failures and anomalous download activity.

## 11. Data protection and lifecycle

Create a data inventory and define:
- Purpose and legal basis / contractual permission for each processing activity as advised by counsel.
- Data categories and sensitivity.
- Retention period for originals, extracted text, embeddings, questionnaire files, answers, audit records and workflow logs.
- Deletion and correction procedures.
- Backup expiration behaviour.
- Subprocessor list and data-flow map.
- Customer export and termination process.
- Incident response and notification responsibilities.

Do not claim legal compliance merely because a policy or control exists. Obtain qualified legal advice on India's DPDP framework, applicable rules and commencement provisions, CERT-In directions and any customer / sector-specific obligations. Re-check current official notifications before launch because requirements and commencement dates can change.

## 12. Backup, disaster recovery and business continuity

- Encrypt database and object-storage backups.
- Keep backup access separate from routine application credentials.
- Define RPO (recovery point objective) and RTO (recovery time objective) with realistic pilot targets.
- Back up database, object metadata, object versions, workflow definitions and critical configuration.
- Protect n8n encryption keys and required credential recovery material.
- Test database and object restoration together; a database restore without its files is incomplete.
- Run a documented restoration drill before production and periodically thereafter.
- Monitor backup success and alert on missed runs.

## 13. Incident response

Maintain a documented response process covering:
1. Detection and triage.
2. Severity classification and incident owner.
3. Containment (credential revocation, service isolation, access suspension).
4. Evidence preservation and secure log capture.
5. Investigation and scope assessment.
6. Legal / contractual notification assessment.
7. Customer communication through approved channels.
8. Recovery and validation.
9. Root-cause analysis and corrective actions.
10. Lessons learned and control updates.

Do not place confidential incident information in public issue trackers or unprotected chat channels.

## 14. Secure development lifecycle

- Require code review for security-sensitive changes.
- Use branch protection and protected production deployment credentials.
- Run unit, integration and security tests in CI.
- Scan dependencies, containers and secrets.
- Pin production dependency versions and review updates.
- Maintain an SBOM or equivalent dependency inventory as the product matures.
- Use synthetic fixtures in development and tests.
- Restrict production data access to named operators and log break-glass access.
- Maintain secure configuration by environment.
- Review third-party n8n nodes and parser libraries before use.
- Keep a vulnerability intake and patch process.

## 15. Production release gates

A pilot involving real customer documents must not launch until all P0 gates pass.

### Gate A — Identity and tenant isolation
- [ ] OIDC validation implemented.
- [ ] Permission matrix implemented and tested.
- [ ] Cross-tenant API tests pass.
- [ ] Cross-tenant DB / RLS tests pass.
- [ ] Cross-tenant vector retrieval tests pass.
- [ ] Cross-tenant object and export download tests pass.
- [ ] Background worker tenant context tests pass.

### Gate B — Document and AI safety
- [ ] File type and size limits implemented.
- [ ] Malware scan and quarantine path tested.
- [ ] Parser isolation and resource limits implemented.
- [ ] Prompt-injection evaluation completed.
- [ ] Citation IDs validated against retrieval set.
- [ ] Unsupported and conflicting cases tested.
- [ ] No external submission path exists in v1.

### Gate C — Operational readiness
- [ ] Secrets are not in source code or client bundles.
- [ ] Logs are redacted.
- [ ] Backups are encrypted.
- [ ] Restore drill passes.
- [ ] Monitoring and alerting are active.
- [ ] n8n editor is access-restricted.
- [ ] Retry and idempotency tests pass.
- [ ] Incident response owner and procedure exist.

### Gate D — Commercial and privacy readiness
- [ ] Customer terms and privacy notice reviewed.
- [ ] Data-processing and subprocessor disclosures reviewed.
- [ ] Retention and deletion policy documented.
- [ ] AI provider terms and data settings reviewed.
- [ ] n8n licensing fit confirmed in writing for the intended model.
- [ ] Customer authorisation and confidentiality terms in place.
- [ ] Support and service boundaries are documented.

## 16. Required security evaluation scenarios

1. User from Organisation A requests Organisation B's document by UUID.
2. User from A submits B's evidence-chunk ID in an AI citation.
3. User from A requests B's export download URL.
4. Contributor attempts to approve an answer.
5. Revoked user reuses an unexpired token or cached session.
6. Uploaded PDF includes prompt-injection instructions.
7. XLSX includes formulas, external links or embedded content.
8. Parser receives an oversized, malformed or decompression-heavy file.
9. Duplicate webhook is delivered many times.
10. Workflow event arrives after the underlying resource has been deleted or superseded.
11. AI returns a nonexistent citation ID.
12. AI returns an affirmative answer with no evidence.
13. AI cites evidence that supports only a narrower claim.
14. Evidence expires after draft generation but before approval / export.
15. n8n execution fails after backend job creation but before acknowledgement.
16. Database is restored while object storage is not, and vice versa.

## 17. Security ownership and open decisions

Before production, name a responsible owner for:
- Security architecture and access review.
- Vulnerability triage and patching.
- Customer incident communication.
- Privacy requests and retention.
- Backup / restore drills.
- AI provider and subprocessor review.
- n8n credential and workflow administration.

Open decisions:
- Hosting provider and deployment region.
- Identity provider and MFA policy.
- Exact data retention and deletion schedule.
- AI provider, API model, region and contract.
- Object storage provider and encryption-key management.
- Malware scanning solution.
- RPO / RTO targets.
- Whether a specific customer requires dedicated tenant infrastructure.
- Independent security assessment scope and timing.
