# TRUSTOPS — Database and Data Model Specification

**Document ID:** TRUSTOPS-DATA-001  
**Version:** 0.1  
**Status:** Draft for migration design  
**Date:** 26 December 2026

## 1. Purpose

This document defines the initial PostgreSQL data model for TRUSTOPS. PostgreSQL is the system of record for product state. pgvector stores embeddings associated with evidence chunks; it is not a separate authority for permissions or evidence validity.

The schema must support organisation-level isolation, immutable document versions, traceable evidence citations, versioned answers, approvals, audit records, idempotent jobs and reliable automation.

## 2. Design principles

1. Every tenant-owned record carries `organization_id`.
2. Foreign keys between tenant-owned records include `organization_id` where practical, preventing accidental cross-tenant references at the database level.
3. Server-side authorization is always required; database row-level security (RLS) is defence in depth, not a replacement for application checks.
4. Document versions and answer versions are immutable records; edits create new versions.
5. Store original files in private object storage, not as large byte arrays in PostgreSQL.
6. Store stable source locations and hashes for extracted evidence.
7. Keep AI prompt / model metadata sufficient for audit without storing hidden chain-of-thought.
8. Keep secrets out of the database unless encrypted using an approved secret-management pattern; provider credentials belong in a secret manager.
9. Define deletion and retention behaviour for records, object versions, vector rows, logs and backups.

## 3. Entity relationship overview

```mermaid
erDiagram
  USERS ||--o{ MEMBERSHIPS : has
  ORGANIZATIONS ||--o{ MEMBERSHIPS : has
  ORGANIZATIONS ||--o{ INVITATIONS : issues
  ORGANIZATIONS ||--o{ DOCUMENTS : owns
  DOCUMENTS ||--o{ DOCUMENT_VERSIONS : versions
  DOCUMENT_VERSIONS ||--o{ EVIDENCE_ITEMS : contains
  EVIDENCE_ITEMS ||--o{ EVIDENCE_CHUNKS : fragments
  ORGANIZATIONS ||--o{ QUESTIONNAIRES : owns
  QUESTIONNAIRES ||--o{ QUESTIONS : contains
  QUESTIONS ||--o{ ANSWER_DRAFTS : has
  ANSWER_DRAFTS ||--o{ ANSWER_CITATIONS : cites
  EVIDENCE_CHUNKS ||--o{ ANSWER_CITATIONS : supports
  ANSWER_DRAFTS ||--o{ APPROVALS : reviewed
  ORGANIZATIONS ||--o{ TASKS : owns
  ORGANIZATIONS ||--o{ WORKFLOW_RUNS : tracks
  ORGANIZATIONS ||--o{ AUDIT_EVENTS : records
```

## 4. Core entities

### 4.1 Identity and organisation

**users**
- `id` UUID primary key.
- `auth_provider` text.
- `auth_subject` text, unique with provider.
- `email` citext or normalised text.
- `display_name` text nullable.
- `status` (`active`, `disabled`, `pending`).
- `created_at`, `updated_at`.

Do not store password hashes when authentication is delegated to a managed OIDC provider.

**organizations**
- `id` UUID primary key.
- `name`.
- `slug` unique.
- `legal_name` nullable.
- `country_code` nullable.
- `timezone`.
- `status` (`active`, `suspended`, `deletion_pending`, `deleted`).
- `created_at`, `updated_at`.

**memberships**
- `id` UUID primary key.
- `organization_id` FK.
- `user_id` FK.
- `role` (`owner`, `security_admin`, `reviewer`, `contributor`, `viewer`).
- `status` (`invited`, `active`, `suspended`, `removed`).
- Unique constraint on `(organization_id, user_id)`.

**invitations**
- `id`, `organization_id`, normalised `email`, intended `role`, token hash, expiry, status, created_by, accepted_by, accepted_at.
- Store only a hash of an invitation token; do not store the raw token.

### 4.2 Documents and evidence

**documents** represents the logical document across versions.
- `id`, `organization_id`, `title`, `document_type`, `category`, `owner_user_id`, `sensitivity`, `status`, `created_by`, `created_at`, `updated_at`.
- `current_version_id` nullable until first upload is committed.

**document_versions** represents an immutable uploaded file version.
- `id`, `organization_id`, `document_id`, `version_number`.
- `storage_key` (private object key; never a public URL).
- `original_filename`, `detected_mime_type`, `file_size_bytes`, `sha256_checksum`.
- `scan_status` (`pending`, `clean`, `infected`, `error`, `quarantined`).
- `processing_status` (`uploaded`, `queued`, `processing`, `processed`, `needs_review`, `failed`).
- `effective_at`, `review_due_at`, `expires_at` nullable.
- `parser_name`, `parser_version`, `created_by`, `created_at`.
- Unique `(organization_id, document_id, version_number)`.

**evidence_items** represents an extracted or manually curated evidence statement / record.
- `id`, `organization_id`, `document_version_id`.
- `title`, `evidence_type`, `description`.
- `source_locator` JSONB containing safe location fields such as page, sheet, row, section or heading.
- `review_status` (`unreviewed`, `approved`, `rejected`, `superseded`).
- `owner_user_id`, `reviewed_by`, `reviewed_at`.
- `valid_from`, `review_due_at`, `expires_at`.
- `created_at`, `updated_at`.

An evidence item is not automatically proof of an implemented technical control. Its type and source must make the scope of the evidence clear.

**evidence_chunks** contains search units derived from a document version / evidence item.
- `id`, `organization_id`, `document_version_id`, `evidence_item_id` nullable.
- `chunk_index`, `content_text`, `content_hash`.
- `source_locator` JSONB.
- `embedding` vector (dimension determined by the selected embedding model; do not hardcode until model is chosen).
- `created_at`.
- Unique `(organization_id, document_version_id, chunk_index)`.

Only chunks derived from permitted document states may be included in answer retrieval. Apply tenant and access filters before passing chunks to the AI model.

### 4.3 Questionnaires and questions

**questionnaires**
- `id`, `organization_id`, `title`, `source_document_version_id` nullable.
- `status` (`imported`, `extracting`, `ready_for_review`, `processing`, `completed`, `failed`, `archived`).
- `source_format`, `created_by`, `created_at`, `updated_at`.

**questions**
- `id`, `organization_id`, `questionnaire_id`.
- `external_reference` nullable.
- `original_text`, `normalised_text`, `category`, `response_type`.
- `source_locator` JSONB (sheet, row, column, PDF page, etc.).
- `extraction_status` (`extracted`, `needs_review`, `confirmed`, `ignored`).
- `sort_order`, `created_at`, `updated_at`.

Do not silently delete duplicate questions. Store duplicate relationships or suggestions separately if added in a later migration.

### 4.4 Answer drafts and citations

**answer_drafts** is an immutable answer revision.
- `id`, `organization_id`, `question_id`, `revision_number`.
- `answer_text`.
- `support_status` (`supported`, `partially_supported`, `unsupported`, `conflicting`, `needs_review`).
- `limitations` JSONB array.
- `additional_evidence_requests` JSONB array.
- `model_provider`, `model_id`, `prompt_version`, `generation_job_id`.
- `status` (`draft`, `pending_review`, `approved`, `rejected`, `superseded`).
- `created_by_type` (`user`, `ai`, `system`), `created_by_user_id` nullable.
- `created_at`.
- Unique `(organization_id, question_id, revision_number)`.

Do not store private model chain-of-thought. Store only structured answer content, concise evidence-based support explanation, limitations, source identifiers and generation metadata.

**answer_citations** links a draft to exact evidence chunks.
- `id`, `organization_id`, `answer_draft_id`, `evidence_chunk_id`.
- `citation_label` nullable.
- `claim_reference` nullable (e.g. claim index or response segment).
- `created_at`.
- Unique `(organization_id, answer_draft_id, evidence_chunk_id, claim_reference)` as appropriate.

A citation must be validated server-side against the exact retrieved source set. It must not be accepted merely because the model returned an arbitrary UUID.

### 4.5 Approvals, tasks and audit

**approvals** is append-oriented review history.
- `id`, `organization_id`, `answer_draft_id`, `reviewer_user_id`.
- `decision` (`approved`, `rejected`, `changes_requested`, `evidence_requested`).
- `comment` nullable.
- `created_at`.

An edited answer creates a new answer draft revision. Approval attaches to the exact revision reviewed. If the answer changes, prior approval does not automatically apply to the new revision.

**tasks**
- `id`, `organization_id`, `task_type`, `title`, `description`.
- `resource_type`, `resource_id`.
- `assigned_to_user_id`, `status`, `priority`, `due_at`.
- `created_by_type`, `created_by_user_id`, `created_at`, `updated_at`, `completed_at`.

**audit_events**
- `id`, `organization_id` nullable only for carefully defined platform-level events.
- `actor_type` (`user`, `service`, `system`), `actor_user_id` nullable, `actor_service` nullable.
- `action`, `resource_type`, `resource_id`, `result`.
- `request_id`, `correlation_id`, `ip_address` where justified, `user_agent` where justified.
- `metadata` JSONB with allowlisted, non-secret attributes.
- `created_at`.

Audit events should be append-only for application roles. Consider exporting security-critical audit events to a separate protected log sink for stronger tamper resistance.

### 4.6 Automation and reliability

**outbox_events**
- `id`, `organization_id`, `event_type`, `payload` JSONB, `occurred_at`.
- `status` (`pending`, `dispatched`, `failed`).
- `attempt_count`, `next_attempt_at`, `last_error_code`, `created_at`, `dispatched_at`.

**workflow_runs**
- `id`, `organization_id`, `workflow_name`, `workflow_version`.
- `trigger_event_id`, `n8n_execution_id` nullable.
- `status` (`queued`, `running`, `succeeded`, `failed`, `cancelled`).
- `correlation_id`, `started_at`, `finished_at`, `error_code`.
- Do not store raw secrets or full sensitive workflow inputs here.

**jobs**
- `id`, `organization_id`, `job_type`, `resource_type`, `resource_id`.
- `idempotency_key`, `status`, `attempt_count`, `max_attempts`.
- `available_at`, `started_at`, `finished_at`, `last_error_code`, `created_at`.
- Unique `(organization_id, job_type, idempotency_key)`.

### 4.7 Billing (later)

Add `subscriptions`, `plans`, `usage_records` only after a paid pilot validates the product packaging. Do not allow a billing failure or client-side plan claim to bypass server-side usage entitlements.

## 5. PostgreSQL migration baseline (illustrative)

The following is a migration design starter, not a complete production migration. Astra must turn it into reviewed Alembic migrations, add all indexes and foreign keys, test RLS and verify compatibility with the selected pgvector version.

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE organizations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  timezone TEXT NOT NULL DEFAULT 'UTC',
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active','suspended','deletion_pending','deleted')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  auth_provider TEXT NOT NULL,
  auth_subject TEXT NOT NULL,
  email TEXT NOT NULL,
  display_name TEXT,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active','disabled','pending')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (auth_provider, auth_subject)
);

CREATE TABLE memberships (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id),
  user_id UUID NOT NULL REFERENCES users(id),
  role TEXT NOT NULL CHECK (role IN ('owner','security_admin','reviewer','contributor','viewer')),
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('invited','active','suspended','removed')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, user_id),
  UNIQUE (organization_id, id)
);

CREATE TABLE documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id),
  title TEXT NOT NULL,
  document_type TEXT,
  category TEXT,
  sensitivity TEXT NOT NULL DEFAULT 'confidential',
  status TEXT NOT NULL DEFAULT 'active',
  created_by_user_id UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id)
);

CREATE TABLE document_versions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL,
  document_id UUID NOT NULL,
  version_number INTEGER NOT NULL CHECK (version_number > 0),
  storage_key TEXT NOT NULL,
  original_filename TEXT NOT NULL,
  detected_mime_type TEXT NOT NULL,
  file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes >= 0),
  sha256_checksum CHAR(64) NOT NULL,
  scan_status TEXT NOT NULL DEFAULT 'pending',
  processing_status TEXT NOT NULL DEFAULT 'uploaded',
  effective_at TIMESTAMPTZ,
  review_due_at TIMESTAMPTZ,
  expires_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (organization_id, document_id)
    REFERENCES documents (organization_id, id),
  UNIQUE (organization_id, document_id, version_number),
  UNIQUE (organization_id, id)
);

CREATE TABLE questionnaires (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id),
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'imported',
  source_format TEXT,
  created_by_user_id UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id)
);

CREATE TABLE questions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL,
  questionnaire_id UUID NOT NULL,
  original_text TEXT NOT NULL,
  normalised_text TEXT,
  category TEXT,
  response_type TEXT,
  source_locator JSONB NOT NULL DEFAULT '{}'::jsonb,
  extraction_status TEXT NOT NULL DEFAULT 'extracted',
  sort_order INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (organization_id, questionnaire_id)
    REFERENCES questionnaires (organization_id, id),
  UNIQUE (organization_id, id)
);

CREATE TABLE answer_drafts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL,
  question_id UUID NOT NULL,
  revision_number INTEGER NOT NULL CHECK (revision_number > 0),
  answer_text TEXT NOT NULL DEFAULT '',
  support_status TEXT NOT NULL CHECK (support_status IN
    ('supported','partially_supported','unsupported','conflicting','needs_review')),
  limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
  additional_evidence_requests JSONB NOT NULL DEFAULT '[]'::jsonb,
  model_provider TEXT,
  model_id TEXT,
  prompt_version TEXT,
  status TEXT NOT NULL DEFAULT 'draft',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (organization_id, question_id)
    REFERENCES questions (organization_id, id),
  UNIQUE (organization_id, question_id, revision_number),
  UNIQUE (organization_id, id)
);

CREATE INDEX idx_documents_org_created ON documents (organization_id, created_at DESC);
CREATE INDEX idx_questions_org_questionnaire ON questions (organization_id, questionnaire_id, sort_order);
CREATE INDEX idx_answers_org_question ON answer_drafts (organization_id, question_id, revision_number DESC);
```

Astra must complete the remaining tables and constraints from the entity definitions above. Use composite foreign keys for every tenant-owned reference where feasible. Add partial indexes for active records and appropriate GIN indexes for JSONB only when query patterns justify them.

## 6. Tenant isolation and RLS

- Set tenant context only after authenticating the user and verifying active membership.
- Use a transaction-local PostgreSQL setting for the resolved organisation ID if RLS is implemented.
- Example policy pattern (adapt and test for connection pooling):

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy ON documents
USING (organization_id = current_setting('app.current_organization_id', true)::uuid)
WITH CHECK (organization_id = current_setting('app.current_organization_id', true)::uuid);
```

Repeat for all tenant-owned tables. Do not allow the application role to bypass RLS. Ensure connection-pool transactions set and clear tenant context correctly. Test missing context, malicious context changes, background worker access and migration / administrative roles separately.

RLS is defence in depth. Application services must still verify membership, role, resource ownership and document-level permissions.

## 7. Vector index rules

- Store `organization_id` on every embedding row.
- Always include organisation and access filters in retrieval queries.
- Never query global vector similarity and filter after sending results to the model.
- Consider separate partitions or indexes only after measuring load.
- Record embedding provider, model and dimension so re-embedding can be planned.
- When a document version is superseded or deleted, mark / remove its chunks from retrieval according to retention policy.
- A retrieval result must include chunk ID, document version ID, evidence status, source locator and tenant ID.

## 8. Data lifecycle

Define separate retention rules for:
- Original uploaded files.
- Document versions.
- Extracted text and chunks.
- Embeddings.
- Questionnaire source files.
- Draft answers and approved answers.
- Audit events.
- AI provider request metadata.
- n8n execution data and logs.
- Backups and disaster-recovery copies.

A deletion request must propagate to object storage, extracted text, vector rows, caches and relevant downstream processors according to the approved policy and legal holds. Backups may expire on a separate schedule; explain this clearly in customer terms.

## 9. Migration and testing requirements

- Use Alembic migrations with reversible changes where feasible.
- Do not alter immutable evidence / answer history in place.
- Seed only synthetic development data.
- Test cross-tenant foreign-key violations.
- Test RLS with two tenants and multiple roles.
- Test RLS through actual pooled connections, not only a single database session.
- Test deletion propagation and storage cleanup.
- Test vector search cannot return another tenant's chunk.
- Test stale document versions remain traceable but are excluded when policy requires it.
- Test all query paths have tenant filters and appropriate indexes.

## 10. Open decisions

- Final embedding model and vector dimension.
- Whether to use separate partitions for tenant-specific search at scale.
- Final database hosting and region.
- Exact document retention / deletion periods.
- Whether some customers require a dedicated database or storage namespace.
- Which evidence types require formal reviewer approval before they are eligible for AI retrieval.
