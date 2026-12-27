# TRUSTOPS — n8n Automation Specification

**Document ID:** TRUSTOPS-AUTO-001  
**Version:** 0.1  
**Status:** Draft for workflow implementation  
**Date:** 26 December 2026

## 1. Purpose and operating model

n8n is the workflow orchestration layer for TRUSTOPS. It coordinates asynchronous processes, scheduled tasks, notifications, approval routing and operational error handling.

**The FastAPI backend and PostgreSQL remain the authoritative system of record.** n8n must not become the source of truth for organisation membership, evidence approval, answer status, customer billing entitlements or access control.

Customer users must not access the n8n editor or freely modify production workflows. They use the TRUSTOPS application.

## 2. Automation design rules

1. Trigger n8n through authenticated internal endpoints or a controlled event dispatcher.
2. Pass IDs and minimal metadata, not full confidential document contents.
3. Every workflow must have a version, owner, purpose, input contract and output contract.
4. Use idempotency keys for operations that create or mutate product records.
5. Handle duplicate and out-of-order events safely.
6. Apply bounded retries with exponential backoff and jitter for transient errors.
7. Do not retry permanent validation, authorization or malware failures blindly.
8. Use an error workflow and a dead-letter / failed-job state.
9. Never log access tokens, credentials, raw documents or full sensitive prompts by default.
10. Keep n8n credentials in n8n's credential store / approved secret manager; rotate them.
11. Call backend APIs for permission checks and state transitions.
12. Require a human decision for final external questionnaire approval.
13. Test workflows with synthetic tenant data and a duplicate-event scenario before release.

## 3. Workflow priority

- **P0:** Required for first customer pilot.
- **P1:** Next release.
- **P2:** Later expansion.

| ID | Name | Priority | Trigger |
|---|---|---|---|
| WF-01 | Secure Document Intake | P0 | `document.uploaded.v1` event |
| WF-02 | Document Extraction | P0 | Processing job created |
| WF-03 | Evidence Classification / Review Routing | P0 | Extraction complete |
| WF-04 | Evidence Indexing | P0 | Evidence approved for indexing |
| WF-05 | Questionnaire Intake | P0 | `questionnaire.uploaded.v1` event |
| WF-06 | Question Classification | P0 | Question extraction complete |
| WF-07 | Evidence Retrieval | P0 | Question batch ready |
| WF-08 | AI Answer Generation | P0 | Evidence retrieval complete |
| WF-09 | Answer Verification | P0 | Draft generated |
| WF-10 | Human Approval Routing | P0 | Drafts ready for review |
| WF-11 | Approved Questionnaire Export | P0 | Export requested by authorised user |
| WF-12 | Evidence Review / Expiry Monitor | P1 | Scheduled daily |
| WF-13 | Missing Evidence Reminder | P1 | Task created / scheduled reminder |
| WF-14 | Assurance Report | P1 | Scheduled per organisation |
| WF-15 | External Evidence Connectors | P2 | Connector event / schedule |
| WF-16 | Operational Failure Handler | P0 | Workflow error / failed job |

## 4. Event envelope

All events should use a versioned envelope:

```json
{
  "event_id": "<uuid>",
  "event_type": "document.uploaded.v1",
  "occurred_at": "2026-12-26T12:00:00Z",
  "organization_id": "<uuid>",
  "resource_type": "document_version",
  "resource_id": "<uuid>",
  "correlation_id": "<uuid>",
  "payload": {
    "document_id": "<uuid>",
    "document_version_id": "<uuid>"
  }
}
```

The event ID is used for deduplication. Organisation ID is context, not authorisation. The backend verifies the organisation and resource association using service identity and database state.

## 5. Workflow specifications

### WF-01 — Secure Document Intake

**Purpose:** Accept a newly confirmed upload and create a safe processing job.

**Trigger:** `document.uploaded.v1` from the internal event dispatcher.

**Input:** Event ID, document ID, document-version ID, organisation ID, correlation ID.

**Node sequence:**
1. Webhook / event trigger with authentication.
2. Validate required event fields and event version.
3. Call internal API to acknowledge / claim event.
4. Call backend job endpoint with idempotency key = event ID + workflow purpose.
5. Backend rechecks tenant, document and upload-confirmed status.
6. If already processed / queued, return existing job.
7. Record workflow-run reference and finish.

**Output:** Processing job ID and status.

**Failure:** Invalid event → reject and security-log; transient API failure → retry boundedly; permanent resource mismatch → fail and alert operator.

**Important:** n8n does not download or parse the file. The isolated worker performs file scanning and extraction.

### WF-02 — Document Extraction

**Purpose:** Coordinate parsing of one immutable document version.

**Trigger:** Job created by WF-01 or backend dispatcher.

**Node sequence:**
1. Receive job ID.
2. Fetch minimal job status from internal API.
3. Claim job through backend.
4. Request worker execution / queue dispatch.
5. Wait or receive completion callback according to implementation.
6. On success, record workflow status.
7. On failure, classify error and invoke bounded retry or WF-16.

**Worker responsibilities (not n8n node logic):** checksum, MIME signature, malware scan, parser isolation, text extraction, page / sheet / row location capture, chunking and extraction persistence.

**Failure:** Malware / unsupported format → quarantine or needs-review; transient storage / parser provider failure → bounded retry; malformed file → fail with actionable code.

### WF-03 — Evidence Classification and Review Routing

**Purpose:** Route extracted content for category and evidence review.

**Trigger:** `document.extraction.completed.v1`.

**Node sequence:**
1. Fetch extraction metadata and candidate evidence IDs.
2. Run deterministic file / metadata classification first.
3. Use AI classification only where useful, with structured output.
4. Send suggested category and evidence metadata to backend.
5. Create review task for evidence types requiring approval.
6. Notify authorised reviewer.

**Rule:** AI classification cannot mark evidence as verified or prove technical enforcement. Human review status is explicit.

### WF-04 — Evidence Indexing

**Purpose:** Make approved evidence searchable.

**Trigger:** Evidence item approved or a new approved document version becomes eligible for indexing.

**Node sequence:**
1. Confirm eligible state through internal API.
2. Request index job.
3. Worker creates / updates embeddings and search records.
4. Backend verifies tenant, version and chunk metadata.
5. Mark index status complete.

**Idempotency:** `(organization_id, document_version_id, embedding_model_version)`.

**Failure:** Do not expose chunks to retrieval until indexing and permission checks succeed.

### WF-05 — Questionnaire Intake

**Purpose:** Start extraction for a newly imported questionnaire.

**Trigger:** `questionnaire.uploaded.v1`.

**Node sequence:**
1. Validate event.
2. Fetch questionnaire metadata.
3. Check supported file type and import state through backend.
4. Create idempotent extraction job.
5. Dispatch parser worker.
6. Record status.

**Output:** Questionnaire extraction job ID.

### WF-06 — Question Classification

**Purpose:** Categorise extracted questions and identify possible duplicates.

**Trigger:** `questionnaire.extraction.completed.v1`.

**Node sequence:**
1. Fetch question IDs and source locations.
2. Apply deterministic classification rules where possible.
3. Batch uncertain questions to the AI classifier with strict output schema.
4. Validate returned question IDs and categories.
5. Save suggestions through backend.
6. Mark uncertain extraction or classification as needs-review.

**Rule:** Never silently delete questions or alter original question text.

### WF-07 — Evidence Retrieval

**Purpose:** Retrieve candidate evidence for each confirmed question.

**Trigger:** Questionnaire generation request accepted.

**Node sequence:**
1. Obtain bounded question batch.
2. For each question, call the retrieval API with question ID and tenant context derived by backend.
3. Retrieval service applies keyword, vector, metadata, status and permission filters.
4. Return evidence chunk IDs, document version IDs, source locators and bounded snippets.
5. Save retrieval-set reference for later citation validation.
6. Queue answer-generation jobs.

**Rule:** n8n must not query pgvector directly using a broad database credential. Retrieval is performed by the backend service.

### WF-08 — AI Answer Generation

**Purpose:** Produce evidence-grounded draft responses.

**Trigger:** Retrieval set ready for a question or bounded batch.

**Input:** Question ID, retrieval-set ID, approved prompt version, correlation ID.

**Node sequence:**
1. Fetch question and retrieval-set references from internal API.
2. Send only minimum necessary question and evidence snippets to the AI provider adapter.
3. Require JSON output conforming to the answer schema.
4. Validate schema and maximum output length.
5. Submit model output to backend for citation ID / tenant / source-state validation.
6. Save a versioned draft only if validation succeeds; otherwise mark needs-review or generation failure.
7. Trigger WF-09.

**Required AI output fields:**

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

The model must not return made-up document IDs, page references or source excerpts. The backend resolves citation data from stored records. Do not request or store hidden chain-of-thought.

### WF-09 — Answer Verification

**Purpose:** Evaluate whether citations and source evidence support the draft.

**Node sequence:**
1. Fetch draft, retrieval-set reference and citation records.
2. Confirm all cited chunk IDs were in the retrieval set.
3. Confirm every chunk and source version belongs to the same organisation.
4. Confirm evidence status and freshness.
5. Run deterministic checks for missing citation, expired or superseded source, unsupported affirmative wording and required fields.
6. Where needed, invoke a separate structured review model using the same bounded sources.
7. Save verification findings and final support state.
8. Trigger WF-10.

**Critical rule:** The verification model is another fallible model. Deterministic citation and access checks are mandatory. Model agreement alone is not proof.

### WF-10 — Human Approval Routing

**Purpose:** Put drafts in front of an authorised reviewer.

**Trigger:** Answer is ready for review.

**Node sequence:**
1. Backend creates a review task.
2. Determine eligible reviewers using organisation role and assignment rules.
3. Notify reviewer through configured channel.
4. Reviewer opens TRUSTOPS application and inspects draft / citations.
5. Reviewer action is submitted to backend API.
6. Backend independently verifies permission and exact draft revision.
7. Backend writes approval record and audit event.
8. If approved, draft becomes the approved version for export; if changed, a new revision is created and old approval does not apply.

**Important:** n8n notification response or email button must not bypass authenticated application approval. Any external approval link must use a secure, expiring, single-use mechanism and still be validated by the backend.

### WF-11 — Approved Questionnaire Export

**Purpose:** Generate an export from approved answer revisions.

**Trigger:** Authorised user requests export through TRUSTOPS.

**Node sequence:**
1. Backend authenticates user and checks export permission.
2. Create export job with questionnaire ID and approved-only mode.
3. Worker fetches approved revisions and source workbook mapping.
4. Generate XLSX file.
5. Validate workbook structure and included question set.
6. Store output privately.
7. Backend records export and audit event.
8. User obtains a short-lived download URL after authorisation.

**Rule:** Drafts must not appear in a final export by default.

### WF-12 — Evidence Review / Expiry Monitor (P1)

**Trigger:** Daily schedule, with organisation time zone applied by backend.

**Node sequence:**
1. Fetch bounded list of evidence records due for review / expiry.
2. Confirm active organisation and notification preferences.
3. Create idempotent tasks keyed by evidence ID + due window.
4. Notify assigned owner / security admin.
5. Escalate overdue tasks under configured policy.
6. Record outcome.

Do not interpret an empty expiry date as evidence being valid indefinitely. Evidence review policy must be defined.

### WF-13 — Missing Evidence Reminder (P1)

**Trigger:** New missing-evidence task or scheduled reminder.

**Node sequence:**
1. Fetch task and assigned owner.
2. Verify task still open.
3. Check notification schedule and preferences.
4. Send a minimal notification with a link to the authenticated TRUSTOPS task.
5. Record delivery status.

### WF-14 — Scheduled Assurance Report (P1)

**Trigger:** Per-organisation schedule.

**Report contents:** Evidence counts by review state, evidence due for review, questionnaires in progress, question support states, overdue tasks and recent approvals.

Only include metrics the product can calculate from authoritative records. Label estimates and exclude cross-tenant aggregates from customer views unless explicitly designed and privacy-reviewed.

### WF-15 — External Evidence Connectors (P2)

Future connectors may collect read-only evidence from GitHub, AWS, Azure or identity platforms. Each connector needs:
- Explicit customer consent and documented scopes.
- Dedicated credentials per organisation.
- Read-only permissions where feasible.
- Secret rotation and revocation.
- Rate limits and pagination.
- Source timestamps and API version metadata.
- A clear distinction between configuration evidence and policy claims.
- Connector health and stale-data status.

Do not implement broad connector access in v1.

### WF-16 — Operational Failure Handler

**Trigger:** n8n workflow execution fails or backend job enters terminal failed state.

**Node sequence:**
1. Capture workflow name, version, execution ID, event ID, job ID and error code.
2. Redact secrets and sensitive payload fields.
3. Classify transient vs permanent failure.
4. Check current attempt count and retry policy.
5. Retry only eligible errors with exponential backoff and jitter.
6. Move exhausted jobs to dead-letter / terminal failure state.
7. Notify operator with correlation ID and safe diagnostic context.
8. Record resolution / replay action.

Do not expose stack traces or customer document contents in notifications.

## 6. Retry and idempotency standards

| Error class | Action |
|---|---|
| 400 / schema invalid | Do not retry automatically; mark input failure |
| 401 / 403 | Stop, alert security / operations; do not keep retrying |
| 404 resource missing | Stop unless event ordering can explain temporary absence |
| 409 duplicate / already processed | Treat as successful idempotent outcome when contract confirms |
| 429 rate limit | Retry using `Retry-After` / bounded backoff |
| 5xx / network timeout | Bounded retries with jitter |
| Malware detected | Quarantine; no retry without new file / operator resolution |
| Unsupported file | Mark needs-review or unsupported; do not retry indefinitely |
| AI schema-invalid response | One or two controlled repair attempts, then needs-review |

Every mutation request must include a stable idempotency key. The backend, not n8n alone, must enforce uniqueness.

## 7. n8n operational and security configuration

- Keep the editor on a private administrative network or protected access path.
- Enforce strong operator authentication and MFA where available.
- Use separate credentials for dev, staging and production.
- Restrict outbound network access to required endpoints where feasible.
- Store encryption keys and credentials securely; back up the n8n encryption key separately and safely.
- Restrict workflow execution-data retention and redact sensitive inputs / outputs.
- Avoid storing entire file contents or full prompts in execution history.
- Use least-privilege service credentials with narrow scopes.
- Pin and review node / community package dependencies; avoid unreviewed custom nodes in production.
- Keep workflow changes in version control where feasible and promote through dev → staging → production.
- Monitor queue depth, execution failures, retry count and execution duration.
- Back up n8n configuration and critical workflow definitions.
- Confirm the applicable n8n commercial licence for the exact customer-facing deployment model before launch.

## 8. Workflow testing checklist

For every workflow:
- [ ] Valid input succeeds.
- [ ] Invalid or missing fields are rejected.
- [ ] Duplicate event is safe and does not duplicate records.
- [ ] Out-of-order event is safe.
- [ ] Tenant mismatch is rejected by backend.
- [ ] Permission failure is not retried indefinitely.
- [ ] Transient provider failure retries within limit.
- [ ] Permanent failure reaches a clear terminal state.
- [ ] Logs redact secrets and sensitive content.
- [ ] Workflow version and correlation ID are recorded.
- [ ] Manual replay is permission-controlled and auditable.

## 9. Implementation order

Build and test in this sequence:
1. WF-16 operational error pattern and internal service authentication.
2. WF-01 + WF-02 document intake and processing.
3. WF-03 + WF-04 evidence review and indexing.
4. WF-05 + WF-06 questionnaire intake and extraction.
5. WF-07 + WF-08 retrieval and draft generation.
6. WF-09 verification.
7. WF-10 review routing.
8. WF-11 approved export.
9. P1 scheduled monitors and reports.

Do not build all workflows at once. Each workflow should be independently testable against its API contract.
