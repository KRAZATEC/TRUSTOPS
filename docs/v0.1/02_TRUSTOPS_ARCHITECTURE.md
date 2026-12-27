# TRUSTOPS — System Architecture

**Document ID:** TRUSTOPS-ARCH-001  
**Version:** 0.1  
**Status:** Draft for architecture review  
**Date:** 26 December 2026

## 1. Architecture goals

The architecture must support a secure, multi-tenant questionnaire and evidence product while remaining practical for a solo founder to build and operate.

Primary goals:

- Strong organisation-level isolation across API, database, object storage, search and AI context.
- Traceable evidence and answer provenance.
- Human approval before customer-facing responses are treated as final.
- Asynchronous processing for document parsing, indexing, AI calls and exports.
- Reliable retries without duplicate business actions.
- Clear separation between product business logic and workflow orchestration.
- Incremental deployment: simple local environment first, scalable production topology later.

## 2. Architectural principles

1. **Backend is authoritative.** FastAPI and PostgreSQL own business rules, state transitions, permissions and records.
2. **n8n orchestrates; it does not own product state.** Workflows call authenticated internal APIs. n8n execution data is operational telemetry, not the system of record.
3. **AI is advisory.** Model output is untrusted until schema-validated, citation-validated and reviewed.
4. **Tenant scope is server-derived.** Never trust a request-body `organization_id` as authorization.
5. **Evidence is immutable by version.** New uploads create new versions; existing citations remain tied to the version originally used.
6. **Use asynchronous jobs.** Do not hold an HTTP request open while parsing large files or waiting for multiple AI calls.
7. **Use a transactional outbox.** Persist domain changes and pending events atomically before dispatching automation.
8. **Least privilege by default.** The AI service, worker, n8n and each integration receive only the permissions needed for their task.

## 3. High-level component diagram

```mermaid
flowchart TD
  U[Customer Browser] --> FE[React + TypeScript Web App]
  FE --> API[FastAPI Application]
  API --> AUTH[OIDC / Managed Identity Provider]
  API --> DB[(PostgreSQL + pgvector)]
  API --> OBJ[(Private Object Storage)]
  API --> OUTBOX[(Transactional Outbox)]
  OUTBOX --> DISP[Event Dispatcher]
  DISP --> N8N[n8n Internal Automation]
  N8N --> INT[Authenticated Internal API]
  INT --> API
  API --> Q[Job Queue / Redis]
  Q --> W[Python Worker Services]
  W --> DB
  W --> OBJ
  W --> AI[AI Provider Adapter]
  AI --> LLM[Approved GPT API Model]
  API --> OBS[Logs / Metrics / Traces]
  N8N --> OBS
  W --> OBS
```

## 4. Logical components and responsibilities

### 4.1 Web application

**Technology:** React, TypeScript, Tailwind CSS.  
**Responsibilities:** Workspace UI, document upload initiation, questionnaire import, question review, answer review, approvals, export downloads, team administration and usage presentation.

The frontend is not a security boundary. All permission checks must be repeated by the backend. The browser must not receive provider API keys, n8n credentials, object-storage master credentials, database credentials or unrestricted internal endpoints.

### 4.2 API and domain service

**Technology:** Python + FastAPI.  
**Responsibilities:** Authentication validation, tenant context, RBAC, input validation, business workflows, state transitions, database operations, presigned upload / download initiation, job creation, answer approval and audit recording.

Recommended modular package layout:

```text
services/api/app/
  main.py
  core/             # settings, auth, logging, errors
  modules/
    organizations/
    memberships/
    documents/
    evidence/
    questionnaires/
    answers/
    approvals/
    exports/
    audit/
    billing/         # later
  integrations/
    storage/
    ai_provider/
    n8n/
  jobs/
  db/
```

Start with a modular monolith rather than microservices. Split services only when team size, throughput, isolation needs or deployment requirements justify it.

### 4.3 Document-processing worker

**Technology:** Python worker process.  
**Responsibilities:** File type validation (in conjunction with upload service), malware-scan coordination, safe extraction, normalisation, page / sheet / row metadata capture, chunking, embedding creation, evidence item creation and processing status updates.

Processing stages:

1. Confirm the job and document version belong to the active organisation.
2. Retrieve the file through a short-lived, service-authorised storage path.
3. Verify checksum and file signature / MIME rather than trusting the filename.
4. Ensure malware scan is clean; otherwise quarantine.
5. Extract text and structural locations using parsers in an isolated worker environment.
6. Store extraction output and parser metadata.
7. Create chunks with stable IDs and provenance fields.
8. Create embeddings using the approved embedding provider.
9. Store index records with organisation scope.
10. Mark processing complete or record a structured failure.

Unsupported, encrypted, malformed or scanned-only files should be flagged for review rather than silently treated as empty or successfully processed.

### 4.4 AI provider adapter

The application must use an internal adapter rather than calling a model directly from arbitrary route handlers.

Responsibilities:
- Provider and model configuration.
- Request timeouts and bounded retries.
- Structured output / schema validation.
- Token and cost accounting.
- Redaction or minimisation policies where required.
- Request correlation IDs.
- Provider error classification.
- Approved prompt version management.

Do not assume a ChatGPT subscription provides API access to the same model or terms. Verify the current API model ID, regional processing options, data usage terms and pricing before production use.

### 4.5 Retrieval and verification service

Retrieval should combine:
- Tenant-filtered keyword search.
- Tenant-filtered vector similarity search.
- Metadata filters (document state, category, version, sensitivity and freshness).
- Permission checks before source text is included in model context.

Verification should be primarily deterministic:
- Citation IDs must be members of the retrieval result set.
- Each citation must resolve to an existing chunk and immutable document version.
- Document / evidence state must be allowed for the intended use.
- Source text and page / section metadata must be available.
- Expired, superseded or unreviewed evidence must be flagged according to workspace policy.
- AI support classification is a suggestion requiring separate evidence checks and, for final use, human approval.

### 4.6 n8n automation service

n8n coordinates long-running business processes, schedules, notification flows, retries and human approval routing. It does not directly query customer tables using broad credentials and does not decide authorisation.

n8n should call narrow internal API endpoints using a service identity. Workflows should receive IDs and small metadata payloads, not entire confidential documents or unrestricted database records.

Keep the n8n editor private to operators. Customer users interact only with the TRUSTOPS application.

### 4.7 Data services

- **PostgreSQL:** authoritative structured data and transaction boundaries.
- **pgvector:** embeddings associated with tenant-scoped evidence chunks.
- **Object storage:** original files and generated exports in private buckets.
- **Redis / job queue:** asynchronous job coordination and, if needed, n8n queue mode.
- **Transactional outbox:** reliable event dispatch from database commits to automation.

## 5. Main request and processing flows

### 5.1 Document upload and processing

```mermaid
sequenceDiagram
  actor User
  participant Web
  participant API
  participant DB
  participant Storage
  participant Outbox
  participant N8N
  participant Worker

  User->>Web: Select document
  Web->>API: Request upload session
  API->>API: Authenticate and resolve tenant + permission
  API->>Storage: Create constrained upload URL
  API->>DB: Create document + version as pending_upload
  API-->>Web: Upload URL and document ID
  Web->>Storage: Upload file
  Web->>API: Confirm upload
  API->>DB: Mark uploaded; insert outbox event
  API-->>Web: Processing accepted
  Outbox->>N8N: document.uploaded event
  N8N->>API: Start processing job
  API->>DB: Create / deduplicate job
  Worker->>Storage: Retrieve private file
  Worker->>Worker: Scan, parse, normalise, chunk
  Worker->>DB: Save extraction and chunks
  Worker->>DB: Update processing state
  Web-->>User: Show processing status
```

### 5.2 Questionnaire answer workflow

```mermaid
sequenceDiagram
  actor Reviewer
  participant Web
  participant API
  participant DB
  participant N8N
  participant Worker
  participant Retrieval
  participant AI

  Reviewer->>Web: Start questionnaire processing
  Web->>API: Start generation request
  API->>DB: Save request + outbox event
  N8N->>API: Start question batch job
  API->>DB: Create idempotent jobs
  Worker->>DB: Load question and tenant context
  Worker->>Retrieval: Search authorised tenant evidence
  Retrieval-->>Worker: Evidence chunks + provenance
  Worker->>AI: Question + minimal evidence + strict schema
  AI-->>Worker: Structured draft
  Worker->>Worker: Validate schema and citation IDs
  Worker->>DB: Save draft, citations, support state
  Web-->>Reviewer: Show draft for review
  Reviewer->>API: Approve / edit / reject
  API->>DB: Validate permission, save version and audit event
  API-->>Web: Updated answer state
```

### 5.3 Export flow

Only answer versions explicitly approved by an authorised reviewer are included in a normal final export. Draft exports, if offered later, must be visually marked as drafts and require a separate permission.

The export service should:
1. Verify questionnaire ownership and reviewer / export permission.
2. Select the latest approved answer version for each included question.
3. Include original question text and approved response.
4. Optionally include internal evidence references in a separate internal report, not necessarily the buyer-facing workbook.
5. Generate a file in private storage.
6. Record export metadata and an audit event.
7. Provide a short-lived download URL after reauthorisation.

## 6. API conventions

### 6.1 General

- Base path: `/api/v1` for public application APIs.
- Internal path: `/internal/v1` for private service-to-service APIs.
- JSON request / response unless file upload uses object-storage URLs.
- Use UUIDs for resource identifiers.
- Use UTC timestamps in ISO 8601.
- Use cursor pagination for large collections.
- Support `Idempotency-Key` for job-start and other non-repeatable operations.
- Include a request / correlation ID in responses and logs.
- Return consistent error objects with machine-readable codes.
- Never expose stack traces, SQL details, provider secrets or internal credentials to clients.

Example error:

```json
{
  "error": {
    "code": "EVIDENCE_NOT_APPROVED",
    "message": "This evidence is not available for answer generation.",
    "request_id": "<request-id>"
  }
}
```

### 6.2 Public API endpoint catalogue

| Method | Path | Purpose | Permission |
|---|---|---|---|
| POST | `/api/v1/organizations` | Create organisation | Authenticated user |
| GET | `/api/v1/organizations` | List user's organisations | Membership |
| GET | `/api/v1/organizations/{org_id}` | Get workspace | Membership + role |
| POST | `/api/v1/organizations/{org_id}/invitations` | Invite member | Owner / Admin |
| GET | `/api/v1/organizations/{org_id}/members` | List members | Admin / permitted viewer |
| POST | `/api/v1/documents/upload-sessions` | Create constrained upload session | Contributor+ |
| POST | `/api/v1/documents/{document_id}/confirm-upload` | Confirm completed upload | Contributor+ and owner tenant |
| GET | `/api/v1/documents` | List documents | Tenant membership + document permission |
| GET | `/api/v1/documents/{document_id}` | Document metadata | Tenant membership + document permission |
| POST | `/api/v1/documents/{document_id}/versions` | Upload a new version | Contributor+ |
| POST | `/api/v1/documents/{document_id}/review` | Approve / reject evidence | Reviewer / Admin |
| GET | `/api/v1/evidence/search` | Search evidence | Tenant membership + evidence permission |
| POST | `/api/v1/questionnaires` | Create questionnaire from upload | Contributor+ |
| GET | `/api/v1/questionnaires/{id}` | Get questionnaire | Tenant membership |
| GET | `/api/v1/questionnaires/{id}/questions` | List extracted questions | Tenant membership |
| PATCH | `/api/v1/questions/{id}` | Correct question / category | Contributor+ |
| POST | `/api/v1/questionnaires/{id}/generation-jobs` | Start draft generation | Security Admin / Contributor+ per policy |
| GET | `/api/v1/questionnaires/{id}/answers` | List drafts and status | Tenant membership |
| GET | `/api/v1/answers/{id}` | Get draft, citations and history | Tenant membership |
| POST | `/api/v1/answers/{id}/approvals` | Approve / reject / request evidence | Reviewer / Admin |
| PATCH | `/api/v1/answers/{id}` | Edit draft through versioned update | Reviewer / permitted user |
| POST | `/api/v1/questionnaires/{id}/exports` | Generate approved XLSX export | Reviewer / Admin |
| GET | `/api/v1/exports/{id}` | Export metadata / authorised download | Tenant membership + permission |
| GET | `/api/v1/audit-events` | Search permitted audit events | Owner / Admin / Auditor |

### 6.3 Internal API endpoint catalogue

Internal APIs must be private-network reachable or otherwise protected with strong service authentication, request signing / token validation, narrow scopes and rate limits.

| Method | Path | Purpose |
|---|---|---|
| POST | `/internal/v1/jobs/document-processing` | Create or return idempotent document-processing job |
| POST | `/internal/v1/jobs/questionnaire-processing` | Create question extraction job |
| POST | `/internal/v1/jobs/answer-generation` | Create answer generation job for a bounded batch |
| POST | `/internal/v1/jobs/export` | Create approved export job |
| POST | `/internal/v1/jobs/{job_id}/retry` | Retry eligible failed job with operator / service policy |
| POST | `/internal/v1/workflow-events/ack` | Record n8n event acknowledgement |
| POST | `/internal/v1/notifications` | Request a notification through approved channels |
| GET | `/internal/v1/jobs/{job_id}` | Fetch minimal job status |

Internal endpoints must verify that supplied resource IDs belong to the organisation encoded in the authenticated service context. Do not accept a freely supplied organisation ID as proof of scope.

## 7. Event and job contract

Use versioned event envelopes. Example:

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

Do not include raw document content, credentials, access tokens or unnecessary personal information in event payloads.

The event dispatcher should deliver events at least once. Consumers must be idempotent. The business system must tolerate duplicates and out-of-order delivery using event IDs, resource version numbers and state-transition checks.

## 8. Data classification and handling

| Data | Classification | Handling |
|---|---|---|
| Public product metadata | Public | Normal application controls |
| Organisation profile | Business-confidential | Tenant-restricted |
| Security policies and reports | Highly confidential | Private storage, restricted access, audit access |
| Questionnaire answers | Business-confidential / potentially sensitive | Tenant-restricted, approval and export audit |
| Credentials and tokens | Secret | Secret manager only; never log |
| Personal data | Personal / potentially sensitive | Minimise, define purpose and retention, restrict access |
| AI prompts and outputs | May contain confidential data | Minimise, access-control and retention policy |

## 9. Deployment architecture

### 9.1 Local development

Use Docker Compose to run:
- Web app.
- FastAPI API.
- PostgreSQL with pgvector.
- n8n.
- Redis / job queue if needed by the local worker architecture.
- Python worker.
- Local S3-compatible object storage emulator or a dedicated development bucket.

Local services must use dummy data and non-production credentials. Do not copy production customer evidence into a developer laptop by default.

### 9.2 Pilot production

A practical pilot deployment may use:
- Managed PostgreSQL with backups and private networking.
- Private object storage with encryption and lifecycle rules.
- Separate API and worker containers.
- Private n8n instance with restricted editor access.
- Managed secret storage.
- TLS termination and WAF / rate limiting as appropriate.
- Central logs, metrics and alerts.
- Separate staging and production environments.

Choose hosting and data region after verifying provider availability, contractual data-processing terms, customer needs and applicable law. Do not assume that one region is suitable for every customer.

### 9.3 Scale-out architecture

When sustained concurrency or latency requires it:
- Use a durable queue for document / answer jobs.
- Scale Python workers horizontally.
- Use n8n queue mode with Redis and separate workers if n8n workflow volume justifies it.
- Separate heavy parsing / embedding queues from lightweight notifications.
- Apply per-tenant concurrency and usage limits.
- Consider dedicated tenant storage / database options for enterprise contracts.

Do not introduce queue-mode complexity before the simpler pilot topology is understood and monitored.

## 10. Observability and reliability

Every request and job should carry:
- `request_id` / `correlation_id`.
- `organization_id` where permitted in protected logs.
- resource and job IDs.
- service and workflow name.
- attempt number.
- duration and outcome.
- provider and model identifiers where relevant.

Logs must not include secrets, full document text, full questionnaire contents or unredacted sensitive data by default.

Monitor:
- API availability and latency.
- DB connection health and slow queries.
- Queue depth and job age.
- Document parse success / failure.
- AI provider errors, latency, token usage and cost.
- Citation validation failures.
- Workflow retries and dead-letter count.
- Export generation failures.
- Backup completion and restoration tests.

## 11. Architecture decisions and trade-offs

| Decision | Initial choice | Reason | Revisit when |
|---|---|---|---|
| Application architecture | Modular monolith | Fastest maintainable start for solo founder | Team / scale requires service separation |
| Database | PostgreSQL + pgvector | Consolidated structured data and vector index | Retrieval scale or operational isolation demands more |
| Orchestration | n8n + backend jobs | Visual workflows without moving core rules out of code | Workflow volume / licensing / reliability changes |
| AI integration | Provider adapter | Model portability and central policy | Provider capability or cost changes |
| File processing | Isolated Python worker | Safer than parsing in web process | Throughput requires dedicated processing services |
| Auth | Managed OIDC | Avoid custom password security | Enterprise identity needs expand |
| Storage | Private object storage | Durable file storage and signed access | Data residency / customer deployment needs change |

## 12. Architecture review checklist

Before implementation, confirm:
- [ ] Tenant context and role enforcement are designed end-to-end.
- [ ] Composite tenant-aware foreign keys or equivalent safeguards are specified.
- [ ] Vector retrieval is tenant-filtered before model context is assembled.
- [ ] Object-storage paths and download authorisation are tenant-scoped.
- [ ] Outbox and idempotency strategy is designed.
- [ ] AI provider terms and model capabilities are verified.
- [ ] n8n commercial licence fit is confirmed for the intended deployment model.
- [ ] File parsing runs in an isolated worker.
- [ ] Audit events are defined for approval and access actions.
- [ ] Data retention, backup and restore requirements are agreed.
- [ ] Failure states and operational ownership are documented.
