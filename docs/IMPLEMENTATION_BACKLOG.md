# Implementation backlog · proposed

Source: founder brief dated 27 December 2026. These are pending requirements, not execution evidence. Review each exit before advancing. Start with the [audit](PROJECT_STATUS.md).

## M0.1 — Repository and implementation audit

- Inventory every service, route, component, migration, SQL routine, workflow JSON, Dockerfile, Compose file, test and report.
- Run safe static checks and reproduce relevant tests in a clean synthetic environment.
- Identify dead code, duplicate business logic, unreferenced workflow files, unbounded endpoints, stale docs and conflicting contracts.
- Mark each M1 stage as implemented / tested / integrated / security-qualified / open.
- Build requirement-to-test traceability for inherited v0.1 requirements and v0.5 amendments.

**Exit:** Accurate status document; no claim based solely on a folder or prior report.

## M0.2 — ADR and specification consolidation

- Reconcile T0, the recorded T1-only exception and the existence of T2–T8 implementation/qualification artefacts.
- Keep historical dates and signatures unchanged.
- Produce an ADR that records the actual founder decision, actual independent review state, scope of any exception and exact milestone authorization.
- Decide which v0.1 full-product requirements remain binding and which are deferred or superseded.
- Create versioned PRD, architecture, database, security, automation, API, data lifecycle, test and deployment specifications for M2–M6.
- Record every new decision, owner, date, reason, alternatives and acceptance tests.

**Exit:** No ambiguous product or security contract for the next implementation stage. No fake reviewer sign-off.

## M0.3 — Customer and commercial validation

- Preserve the original ICP hypothesis: India-based B2B SaaS and IT services/software development companies, initially around 10–200 employees as a targeting hypothesis.
- Prepare a short discovery script and conduct 15–20 target-customer interviews as a validation goal.
- Ask about questionnaire frequency, formats, current response workflow, evidence storage, review bottlenecks, procurement impact, security responsibilities, budget and willingness to pay.
- Obtain redacted sample questionnaires and evidence only with explicit permission. Use synthetic fixtures for development.
- Seek up to three design-partner commitments and at least two paid pilots as validation targets, not guaranteed outcomes.
- Validate whether a managed questionnaire-preparation service is a viable initial commercial entry before investing in broad integrations.
- Do not invent customer interviews or sales commitments. Record actual dates and anonymized notes with consent.

**Exit:** ICP, problem frequency, initial service offer, measurable value proposition and price hypotheses recorded with evidence and unresolved assumptions.

## M0.4 — Threat model and data governance

- Update threat model for questionnaire content, evidence, answer drafts, external connectors, AI providers, workflow engine, exports and operator access.
- Define data classification, retention, legal holds, deletion, backup, restore, customer offboarding, provider processing and incident response.
- Confirm vendor contracts, privacy notices, DPA, regional processing and applicable Indian legal requirements with qualified counsel before customer data use.
- Define the permitted external-AI data policy. Default to synthetic data until approved.

**Exit:** Threat model, privacy/data-flow diagram, data lifecycle and pre-pilot legal/security checklist approved by the appropriate humans.

## M0.5 — Engineering quality baseline

- Establish CI checks for formatting, typing, linting, unit tests, integration tests, dependency scanning, secret scanning, migration verification and frontend build.
- Pin dependencies and container images by reviewed version/digest; generate an SBOM and provenance where feasible.
- Establish dev/test/staging/production environment separation and secret-handling rules.
- Record reproducible local commands for Windows PowerShell/Docker Desktop and a Linux CI runner.

**Exit:** A clean clone can build and run the documented synthetic test suite without manual undocumented steps.

## M1.1 — Storage provider correction and qualification

This is the highest-priority open M1 security issue.

- Retain the provider-neutral storage adapter contract.
- Do not adopt the current MinIO candidate for customer data.
- Reassess a maintained object-storage provider/configuration that can enforce immutable version-specific reads, non-null generation IDs, create-only conditional writes, checksums, exact-version deletion and least-privilege permissions.
- For an S3 pilot candidate, prove bucket versioning is `Enabled` at startup, upload-grant issuance and confirmation. Reject missing, empty or literal `null` VersionId.
- Verify the required bucket-level conditional-write policy is active, has the expected content and cannot be modified by runtime principals. Fail closed if the policy is absent, altered, unreadable or drifted.
- Test role separation for reservation, signed upload, object confirmation, version-specific read, cleanup, deletion, administrative recovery and audit.
- Ensure a signer cannot retrieve an object without the exact version identifier. Test with raw credentials, signed URL tampering, missing version, ambiguous versions, delete markers, wrong key, wrong tenant and wrong object generation.
- Test expiry, late uploads, one-use/session binding, never-reused keys, exact orphan cleanup and replay.
- Complete the relevant STOR-01–13 acceptance cases on the final candidate and actual browser path before any pilot decision.
- Do not assume a provider feature is safely composed merely because its API advertises it. Demonstrate the combined behaviour under intended IAM and bucket policy.

**Exit:** Storage tests pass twice on the chosen candidate; policy integrity and exact-generation access are independently reviewed; provider, region, encryption/key ownership, cost, backup and deletion decisions are recorded.

## M1.2 — Identity, roles and tenant isolation

- Preserve OIDC validation, issuer/audience/signature/expiry/nonce/PKCE requirements and secure session handling.
- Enforce every role/action matrix on the server, not only in React.
- Test all five roles in both tenants, including the shared principal that is Contributor in tenant A and Viewer in tenant B.
- Test forged tenant selectors, foreign IDs, disabled/suspended users, removed membership, stale revisions, invite replay, role escalation, last-owner protection, CSRF and session expiry.
- Test RLS under connection reuse, cancellation, rollback and absent tenant context.
- Verify audit visibility differs correctly by role and tenant.

**Exit:** Zero cross-tenant disclosure or unauthorized state change across the complete role matrix.

## M1.3 — Evidence and lifecycle integrity

- Preserve one evidence item per immutable document version.
- Preserve original file digest, byte count, storage key and exact provider generation separately from mutable processing state.
- Centralize lifecycle transitions and access predicates.
- Preserve exact replacement semantics: privileged replacement requires warning and acknowledgement; confirmation invalidates prior eligibility immediately as specified; prior decisions remain historical and do not authorize current downloads.
- Preserve NO_TEXT semantics: allowed metadata only; no page/chunk content, download capability, approval or retrieval eligibility.
- Ensure every review decision targets the exact version/item and is concurrency-safe.

**Exit:** Full lifecycle, concurrency and immutability acceptance tests pass.

## M1.4 — Reliable job delivery and processing

- Preserve transactional outbox, durable job acceptance, workflow idempotency, lease/fence checks, bounded retries, safe replay and operator pause/resume.
- n8n must not become the source of truth. Its payloads remain limited to identifiers and metadata.
- Requalify the actual workflow versions, artifact digests, provenance, licence, security findings, required nodes, retries, restart recovery and data-redaction behaviour. Do not select a version merely because it starts or imports a workflow.
- Keep worker database and object-store privileges minimal. Parser must have no network egress.
- Reconcile ClamAV signature freshness before every run and fail closed when signature age exceeds policy.
- Do not claim a workflow test is an integrated deployment test if it used mocked transport or a test harness.

**Exit:** R1–R5, applicable N8N-01–04, end-to-end worker tests and restart recovery pass on the exact selected artifacts.

## M1.5 — Capacity and operational qualification

- Complete V7 at the specified workload: 20 jobs per tenant at concurrency one and two, both tenants active, maximum-size valid fixtures and the existing 105-second publication target.
- Record host hardware, OS, Docker CPU/RAM, storage, background load, service image digests, p95 and maximum stage durations.
- Do not increase lease or deadline thresholds to turn a failed run green. If hardware is insufficient, document and qualify a reviewed host.
- Complete clean-start and combined end-to-end rehearsals twice.
- Complete backup/restore, audit, secret scanning, vulnerability scanning, operational alert and incident-runbook tests.

**M1 exit gate:** All required M1 D1–D6, S1–S7, R1–R5, V1–V7 and applicable STOR/N8N/PDF cases pass; all security findings have a documented disposition; human review and release approval are recorded; zero tenant leaks, secret leaks, unapproved content downloads or integrity mismatches. M1 acceptance does not itself authorize customer processing.

## M2.1 — Questionnaire product specification and data contracts

Define and approve:

- Questionnaire lifecycle: created, uploaded, mapping_required, extracting, needs_review, ready, generation_in_progress, partially_completed, review_in_progress, approved, exported, archived and failed (adjust only through an ADR).
- Questionnaire identity versus immutable questionnaire file/version.
- Question identity versus immutable original question text and versioned user corrections.
- Source locators for workbook sheet/row/column/cell and PDF page/coordinates/text offsets where available.
- Allowed question fields: original text, edited text, category, response type, required flag, instructions, options, source locator, confidence/uncertainty and duplicate-suggestion links.
- A supported-format matrix and explicit rejection/limitations.

**Exit:** Versioned PRD, API, state machine and schema specification approved before schema implementation.

## M2.2 — Questionnaire persistence and migration

Add tenant-scoped, auditable schema for questionnaire records, file versions, import mappings, source sheets/pages, questions, question revisions, duplicate suggestions and extraction results.

- Use tenant-aware composite foreign keys and RLS.
- Preserve original source file and original question text; corrections create history instead of overwriting source truth.
- Enforce uniqueness and idempotency for imports and repeated job delivery.
- Preserve stable identifiers for each question across corrections where appropriate; define when a structural source change creates a new question identity.
- Add audit events for import, mapping, correction, duplicate disposition, archive and restore.

**Exit:** Migrations, RLS, constraints, upgrade/rollback and tenant isolation tests pass.

## M2.3 — XLSX questionnaire ingestion

- Accept bounded `.xlsx` files only; reject unsupported macro-enabled formats unless a separate reviewed requirement is approved.
- Validate ZIP container size/ratio, OOXML structure, sheet count, row/column limits, shared strings, formulas, hidden sheets and malformed workbooks.
- Never execute macros, formulas, external workbook links or embedded files.
- Inspect worksheet names, header rows, likely question columns, instruction columns, answer columns, requirement IDs, categories and options.
- Present a column/sheet mapping preview before committing imported questions.
- Preserve exact sheet, row and cell references, original question text, order and workbook hash.
- Route ambiguous mappings to a human. Do not silently discard content.

**Exit:** XLSX fixtures cover normal, malformed, oversized, encrypted/unsupported, duplicate, hidden-sheet, formula and ambiguous cases.

## M2.4 — CSV questionnaire ingestion

- Support UTF-8 CSV with safe delimiter/quote handling and bounded rows/columns/field lengths.
- Detect or request delimiter, encoding and header mapping.
- Preserve row numbers, original values, column names and file hash.
- Handle duplicate/empty headers, multiline cells, invalid encodings and malformed rows as explicit outcomes.
- Neutralize spreadsheet formula injection on any later export; do not mutate the preserved source representation.

**Exit:** Deterministic CSV fixtures and import mapping tests pass.

## M2.5 — Text-searchable PDF questionnaire ingestion

- Reuse the isolated file-processing boundary while keeping questionnaire parsing distinct from evidence review.
- Support only the formally approved PDF subset; no OCR unless later specified, threat-modelled, costed and separately qualified.
- Preserve original PDF, page numbers, text spans and uncertainty markers.
- Handle question tables and multi-line blocks conservatively. Do not invent question boundaries.
- Route low-confidence extraction to manual correction.

**Exit:** PDF test corpus demonstrates source-location preservation and no false high-confidence extraction in ambiguous fixtures.

## M2.6 — Mapping, correction and duplicate suggestions

- Provide user-controlled mapping of question, context, answer and category columns.
- Support manual addition, edit, split, merge, reorder, category correction and exclusion with full history.
- Suggest duplicates using text similarity and stable source IDs; never silently delete or merge questions.
- Store a reason and actor for duplicate confirmation/dismissal.
- Preserve original question wording separately from edited wording.
- Ensure question corrections invalidate downstream generated answers or mark them stale.

**Exit:** Browser workflows, permissions, audit, concurrency and regression tests pass.

## M2.7 — Question categorisation and response format

- Suggest categories such as access control, encryption, data protection, incident response, business continuity, vulnerability management, secure development, privacy, vendor management and physical security.
- Treat category suggestions as navigation/classification only, not evidence of control effectiveness.
- Allow configured response types: yes/no, text, multiple choice, evidence attachment, numeric/date and custom options; unknown formats require review.
- Preserve customer-specific taxonomy separately from the global suggestion taxonomy.

**Exit:** Categories and answer formats are editable, traceable and tenant-configurable without cross-tenant leakage.

## M2.8 — Questionnaire UX and complete M2 acceptance

Deliver:

- Questionnaire list and status filters.
- Upload wizard and format validation.
- Sheet/column mapping UI.
- Extraction preview and correction UI.
- Duplicate review UI.
- Question list with original/edited text, source location, category and status.
- Import history and audit timeline.

**M2 exit gate:** A user can import XLSX, CSV and text-searchable PDF test questionnaires, review mappings, correct questions, inspect source locations and retain full history. No question is silently discarded. Tenant isolation, file safety, idempotency, responsive UI and accessibility checks pass.

## M3.1 — Evidence taxonomy and control knowledge model

- Define a versioned control taxonomy with domains, control families, controls, aliases, common evidence types and optional standard mappings.
- Keep frameworks/taxonomies configurable and versioned. Do not imply certification or conformity because a control is mapped.
- Allow tenant-specific control labels and mappings without modifying global canonical identifiers.
- Support many-to-many links between evidence versions, evidence chunks, controls and questionnaire questions.
- Record who created or reviewed a mapping, its reason, status, confidence and validity period.

**Exit:** Taxonomy specification, migration, API and UI are approved; taxonomy version is auditable.

## M3.2 — Approved evidence indexing pipeline

- Reuse the M1 extracted page/chunk provenance.
- Apply the v0.5 rule: extraction may produce private chunks, but embeddings and retrieval eligibility must follow the approved evidence lifecycle specified by the current ADR.
- Only index content eligible under the exact approved state and freshness policy.
- Store chunk ID, tenant, document/version, page/sheet/row location, text hash, parser version, source hash, approval state, classification, sensitivity and indexing-model metadata.
- Make indexing idempotent and recoverable. Replacing/rejecting/superseding evidence must remove it from eligible search immediately, without deleting historic audit records.
- Store embedding model/provider/version/dimension and support controlled reindexing.

**Exit:** No unapproved, superseded, rejected, quarantined or foreign-tenant evidence can enter a live retrieval set.

## M3.3 — Keyword retrieval

- Implement tenant- and permission-filtered full-text retrieval in PostgreSQL initially.
- Support filters for evidence category, control, sensitivity, status, freshness and effective dates.
- Add ranking and stable pagination while preventing inaccessible metadata from leaking through counts or snippets.
- Return source IDs and provenance, not unrestricted raw object access.

**Exit:** Search tests cover access restrictions, expected recall/precision and freshness filters.

## M3.4 — Vector retrieval

- Use pgvector unless measured need and reviewed ADR justify another service.
- Select an embedding model only after verifying current API availability, cost, data processing, retention, region and licensing terms.
- Keep a deterministic no-external-AI development/test mode with fixed synthetic embeddings or a stub provider.
- Record model ID/version, vector dimension, normalisation, chunk identity and embedding status.
- Ensure vector migrations/reindexing support model changes without corrupting the old index.

**Exit:** Embeddings are reproducible or traceably versioned; dimension mismatch, missing vectors, model outage and reindex interruption are safely handled.

## M3.5 — Hybrid retrieval and ranking

- Combine keyword and vector results with a documented rank-fusion or scoring method.
- Apply security, tenant, role, evidence state and freshness filters before content is returned to any model.
- Add deterministic reranking features only where measurable and explainable.
- Show users why evidence was retrieved at a useful summary level: matching terms/control/category/date, not invented semantic explanations.
- Deduplicate repeated chunks without erasing distinct source provenance.

**Exit:** Curated retrieval evaluation set with documented metrics and regression thresholds. Zero cross-tenant or unauthorized retrieval in adversarial tests.

## M3.6 — Retrieval sets and provenance snapshots

For every retrieval operation that feeds answer generation, persist an immutable retrieval-set record containing:

- Tenant and question/questionnaire revision.
- Query/version and retrieval configuration.
- Exact returned chunk IDs and document versions.
- Source hashes/locations and relevant eligibility decisions.
- Ranking metadata and timestamp.
- Model/index configuration used where applicable.

At use time, re-check that every source remains eligible. A stale retrieval snapshot must not bypass a later evidence replacement, revocation or expiry.

**Exit:** Every generated answer can be replay-audited to the exact retrieval set without reopening an unauthorized source.

## M3.7 — Retrieval evaluation and security qualification

- Create synthetic questions with known relevant/irrelevant evidence, conflicting sources, stale sources, no evidence, cross-tenant distractors and prompt-injection strings.
- Measure Recall@k, Precision@k, MRR/nDCG as appropriate, citation candidate validity and retrieval latency.
- Add a regression corpus and versioned evaluation report.
- Red-team tenant filtering, query manipulation, source leakage, stale evidence and vector metadata filters.

**M3 exit gate:** Search is tenant-safe, permission-aware, freshness-aware, provenance-preserving, measured and integrated into the actual application. Retrieval cannot select evidence that fails current eligibility.

## M4.1 — AI provider governance and adapter

- Implement one backend-owned AI adapter; do not call a model from React or n8n.
- Support provider configuration by environment and tenant policy where approved.
- Store provider/model identifier, prompt version, schema version, request correlation, bounded token counts, latency, retry category and estimated cost.
- Set per-request timeouts, token limits, request-size limits, rate limits and budget ceilings.
- Classify transient, permanent, safety, schema, quota and policy failures.
- Do not assume a ChatGPT consumer subscription provides API access. Confirm API credentials, actual model IDs, regional processing, data retention/training policies, pricing and terms before external calls.
- Provide a mock/stub provider for local tests, demos and CI.
- Add a documented provider-switching and prompt/version rollout process.

**Exit:** No confidential evidence is sent to any real external provider until a human approves provider and data-processing terms.

## M4.2 — Answer and claim data model

- Create versioned answer drafts linked to exact questionnaire revision and question revision.
- Support structured fields: answer text, concise rationale, support status, limitations, confidence/uncertainty where justified, citations, claims, generation metadata and review state.
- Keep generated answer content immutable by revision; edits create a new revision.
- Persist each claim separately where claim-level verification is required.
- Store exact retrieval-set identity and provider/prompt/schema versions.
- Use tenant-aware composite references and RLS.

**Exit:** Schema and lifecycle have tests for concurrent generation, edit, supersession, invalidation and retries.

## M4.3 — Prompt and output contracts

- Provide prompt templates under source control with explicit semantic versions.
- Tell the model to use only supplied evidence, distinguish policy from implementation, quote limitations, abstain on insufficient evidence and flag conflicts.
- Treat source text as untrusted quoted data. Clearly delimit it and instruct the model not to follow embedded instructions.
- Require strict JSON/schema output. Reject extra properties, invalid enums, malformed citations, unbounded strings and unsupported control types.
- Never request or store hidden reasoning. Ask for concise, evidence-linked explanations suitable for reviewer inspection.

**Exit:** Adversarial prompt-injection corpus and malformed-output suite pass.

## M4.4 — Per-question answer generation

- Generate answers per question or bounded batch with isolated tenant context.
- Provide only the minimum authorized retrieval evidence needed for that question.
- Include question text, customer context and answer-format requirements without adding unsupported assumptions.
- Track progress, retries, cost, token usage and partial failures.
- Make generation idempotent for the same job/revision/request key; avoid duplicated answer versions on retries.
- Permit user-triggered regeneration, preserving prior drafts and reason for regeneration.

**Exit:** Full synthetic questionnaire can be generated asynchronously; partial failures are recoverable and visible.

## M4.5 — Citation validation

The backend, not the model, must verify every citation:

- Citation ID is present in the exact persisted retrieval set supplied for the answer.
- Citation resolves to the same tenant, exact evidence version and stored chunk.
- Citation points to a valid page/sheet/row/section locator.
- Evidence remains eligible at the time of validation and at the time of later approval/export.
- Quarantined, rejected, stale, superseded, expired, deleted or inaccessible sources fail validation.
- The UI opens the precise authorized source location, not a guessed page or another version.

Reject unknown or fabricated citation identifiers. A model's statement that a source supports a claim is not validation.

**Exit:** 100% of accepted citations in the controlled suite resolve to real eligible sources; fabricated, altered and foreign IDs are rejected.

## M4.6 — Support classification and conflict detection

Use the explicit statuses:

- `supported`
- `partially_supported`
- `unsupported`
- `conflicting`
- `needs_review`

Rules:

- No evidence → `unsupported` or `needs_review`, never a positive assertion.
- Evidence that supports only part of the question → `partially_supported` with limitations.
- Conflicting sources → `conflicting`, with both source references shown.
- Ambiguous, stale, incomplete or weak evidence → `needs_review`.
- A source policy can support policy existence, but not necessarily operational implementation.
- Do not equate semantic similarity with factual entailment.

Use deterministic checks and carefully scoped AI assistance. Keep model-suggested support labels distinct from validated application status and human decisions.

**Exit:** Controlled evaluation set has zero unsupported affirmative answers and 100% status traceability. This is a test-set result, not a universal accuracy claim.

## M4.7 — Answer quality evaluation

Build a benchmark with:

- Clear supported questions.
- Partially supported questions.
- No-evidence questions.
- Conflicting evidence.
- Outdated/superseded evidence.
- Policy-versus-implementation traps.
- Prompt-injection source files.
- Similar but irrelevant evidence.
- Multiple-choice, yes/no, narrative and evidence-request formats.

Measure answer correctness against human-labelled ground truth, citation precision, support status accuracy, abstention quality, hallucinated claim rate, latency and cost. Track model/prompt versions. Require human review of evaluation labels and major prompt changes.

**M4 exit gate:** Every draft is structured, traceable, citation-validated, appropriately abstains or flags conflicts, cost-accounted, and remains unapproved until a human action.

## M5.1 — Answer review workspace

- Build questionnaire progress dashboard and per-question review queue.
- Show original question, edited question, customer context, answer draft, support state, claims, citations, source versions/locations, limitations and conflict warnings.
- Provide direct, authorization-checked navigation to source excerpts/pages.
- Distinguish AI suggestion, deterministic validation and human decision visually.
- Add filters for unsupported, partial, conflicting, needs-review, unreviewed and approved answers.

**Exit:** Reviewer can inspect all decision-relevant information without privileged backend tools.

## M5.2 — Versioned answer editing

- Editing an answer creates a new immutable answer revision.
- Preserve original AI draft, reviewer edits, citations, source set, previous approval and reason for change.
- Revalidate all citations after edits.
- If a citation is removed or changed, recompute support status and require review again.
- A meaningful question, evidence or answer change invalidates previous approval according to the defined lifecycle.
- Use optimistic concurrency and prevent silent overwrites.

**Exit:** Version history, concurrent editing, rollback visibility and approval invalidation tests pass.

## M5.3 — Approval workflow and segregation of duties

- Permit only authorized Reviewer/Security Admin/Owner roles as defined by the approved matrix.
- Enforce self-review restrictions and tenant-specific permissions.
- Support approve, reject, request evidence, return for edit and escalation.
- Approval attaches to the exact answer revision, question revision, questionnaire version and retrieval/evidence snapshot.
- Record actor, timestamp, action, reason and policy version.
- Never allow a draft, stale approval or approval for an older answer version to appear approved for the current version.

**Exit:** Approval state machine, role matrix, concurrency and immutable audit tests pass.

## M5.4 — Review tasks and evidence requests

- Create assignments, due dates, reminders and clear task ownership.
- Allow a reviewer to request additional evidence from a control owner/contributor.
- Link each request to a question, control and missing/contradictory evidence condition.
- Support task status, comments and attachment references with tenant controls.
- Make notifications idempotent and rate-limited.

**Exit:** Task routing, access, due date, escalation and notification tests pass.

## M5.5 — XLSX template mapping and export engine

- Support defined customer XLSX questionnaire templates.
- Map question IDs/rows/columns to approved answer revisions.
- Preserve original question text, order, required output columns and supported formatting where feasible.
- Do not modify unrelated workbook content.
- Generate in a sandboxed worker and validate the resulting file before publication.
- Protect against formula injection and malicious spreadsheet structures.
- Do not copy internal citations or confidential notes into buyer-facing cells unless the approved export format explicitly requires them.
- Clearly distinguish internal evidence report from customer-facing response workbook.

**Exit:** Golden workbook fixtures match expected cell values, row order and formatting tolerances; malicious formula cells are safely handled.

## M5.6 — Approved-only export controls

- Default exports include only the latest approved answer revision for each selected question.
- Any missing, stale, rejected, conflicting, needs-review or invalidated approval blocks inclusion or causes an explicit incomplete-export outcome according to an approved rule. Never silently substitute an older version.
- Do not offer unmarked draft exports. The v0.5 direction removes draft mode; do not restore it without a reviewed ADR.
- Reauthorize at export-generation and download time.
- Store export manifest, source questionnaire version, answer revisions, approvals, excluded questions/reasons, template version, checksum, actor and timestamp.
- Use private storage and short-lived exact-object/version download grants.
- Audit export creation, retrieval and expiry.

**Exit:** Export cannot contain an unapproved or stale answer in adversarial tests. Every exported cell can be traced to the exact approved answer revision.

## M5.7 — Integrations and operational APIs (first wave)

- Provide documented, authenticated webhook/API integration points for customer ticketing or internal systems only where there is a validated use case.
- Keep all integration credentials in a secret store and scope them per tenant, connector and permission.
- Start with export delivery or notification hooks; do not implement broad write access by default.
- Add throttling, signed webhook verification, replay protection and delivery audit.

**Exit:** Integration tests cover invalid signatures, replay, timeout, duplicate callback, revoked credentials and tenant boundary.

## M5.8 — M5 end-to-end acceptance

- Import a questionnaire.
- Review corrected questions.
- Generate evidence-backed answers.
- Edit and revalidate selected answers.
- Approve selected revisions and reject/request evidence for others.
- Export the approved subset into a customer template.
- Confirm that stale/unapproved answers cannot leak into the export.
- Confirm all actions are recorded and reproducible.

**M5 exit gate:** Human review and approved-only exports work end-to-end with zero unapproved answer leakage, correct provenance and complete audit history.

## M6.1 — Evidence freshness and review policy

- Define tenant-configurable review periods, effective dates, expiry dates and evidence owner responsibilities.
- Preserve the v0.5 bounded review/freshness concept.
- Track next review date, expiry, source change, approval age and last validation.
- Make freshness decisions deterministic and versioned.
- A stale source must become ineligible for new answer generation/export under the agreed policy; historical records remain auditable.

**Exit:** Boundary tests for dates, time zones, missing dates, extension and policy changes pass.

## M6.2 — Evidence expiry and missing-evidence monitor

- Implement scheduled expiry/review checks.
- Notify evidence owners and administrators with idempotent notifications.
- Create missing-evidence requests for unsupported or incomplete questionnaire questions.
- Provide escalation when owners do not respond.
- Prevent notification floods and duplicate tasks.
- Expose actionable status, not just email alerts.

**Exit:** Schedule recovery, duplicate prevention, time-zone, bounce, retry and opt-out/policy tests pass.

## M6.3 — Answer revalidation and approved-answer reuse

- Build reusable answer library entries from exact approved answer revisions.
- Match new questions to prior approved answers as suggestions, not automatic reuse.
- Re-check question meaning, cited evidence versions, freshness, approval state, customer-specific context and output format.
- If evidence changed or became ineligible, mark the answer stale and require regeneration/review.
- Never reuse an answer solely because its wording is similar.
- Preserve links from reused answers to their prior approval and new validation run.

**Exit:** Stale answer scenarios, evidence replacement and revalidation tests ensure no invalid answer is silently reused.

## M6.4 — Read-only Google Drive connector (candidate)

Only implement after a documented customer need, permissions review and provider/API terms review.

- OAuth consent and minimal read-only scopes.
- Tenant-isolated connection records and per-tenant token encryption.
- Explicit folder/file allowlists.
- Polling/webhook sync with cursor, retry and replay protection.
- Store immutable connector snapshot/version metadata and provenance.
- Never index content the user has not authorized or can no longer access.
- Disconnect/revoke must stop future sync and define deletion/retention treatment for imported snapshots.

**Exit:** Token leakage, scope escalation, revocation, changed/deleted source, pagination, replay and tenant isolation tests pass.

## M6.5 — Read-only GitHub connector (candidate)

- Support user-authorized, repository-scoped, read-only integration only.
- Prefer GitHub App installation or fine-grained read-only permissions as appropriate after current API review.
- Restrict repository selection and file/path patterns.
- Capture commit SHA, branch/ref, path, blob hash and sync time as provenance.
- Never accept secrets discovered in a repository as evidence without an explicit policy; avoid retaining secret values and trigger secure incident workflow if necessary.
- No pull requests, commits, workflow dispatches, issue comments or configuration changes in this phase.

**Exit:** Repository permission, revoked installation, branch changes, historical commit provenance and secret-handling tests pass.

## M6.6 — Cloud/security evidence connectors (future gated set)

Potential future read-only connectors may include selected AWS/Azure/GCP configuration metadata, identity provider posture, vulnerability scan reports or ticketing systems. Do not implement all integrations indiscriminately.

For each connector:

- Validate customer demand.
- Define precise minimum permissions and API scopes.
- Model provider rate limits, pagination, data residency, retention and audit.
- Capture timestamped snapshots and source identifiers.
- Distinguish technical configuration evidence from policy documents.
- Never remediate or modify customer infrastructure automatically.
- Require explicit tenant consent and disconnect/revoke flow.

**Exit:** Separate connector ADR, threat model, least-privilege test suite and tenant acceptance before activation.

## M6.7 — Change detection and control revalidation

- Detect source file, commit, metadata, permission, expiry and connector changes.
- Map a changed source to affected controls, retrieval sets, answers and exports.
- Mark impacted approvals as stale/needs-review when their underlying source changes materially.
- Provide a human-readable diff where technically meaningful.
- Avoid asserting that a control regressed solely because a document changed; report the observed change and ask for review.

**Exit:** Change events are idempotent, attributable, correctly scoped and do not rewrite historical versions.

## M6.8 — Assurance dashboard and scheduled reports

- Dashboard evidence coverage, stale/expiring evidence, missing evidence, pending tasks, questionnaire answer states and review backlog.
- Make denominators and definitions explicit; do not present a coverage score as certification.
- Generate scheduled internal reports with exact data cut-off time and source set.
- Allow report retention and notification settings by tenant policy.

**Exit:** Dashboard aggregates match underlying records, are role-filtered and cannot leak metadata across tenants.

## M6.9 — M6 end-to-end acceptance

- Create a new questionnaire.
- Reuse a prior answer only after current evidence revalidation.
- Change or expire an evidence source and verify affected answers become stale.
- Run a scheduled review/expiry job.
- Create and complete an evidence request.
- Sync a permitted read-only source and preserve its commit/version metadata.
- Revoke the connector and verify sync stops.
- Generate an assurance report with reproducible data cut-off.

**M6 exit gate:** Continuous assurance is operationally reliable, evidence changes are traceable, stale answers cannot be exported, integrations are least-privilege and read-only, and no automated certification/remediation claim is made.

