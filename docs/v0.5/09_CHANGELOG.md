# TRUSTOPS · v0.4 to v0.5 changelog

[Current ADR](README.md) · [Archived v0.4](../v0.4/README.md)

| Area | v0.5 change | Review finding |
|---|---|---|
| ADR, Architecture, Database and Security | Require live Enabled bucket versioning and a real opaque VersionId. Enforce conditional create at the bucket. Restrict versioning changes, alert on drift and fail closed. Bound PUT grants by session expiry and reconcile exact generations from late uploads. | B7 |
| Dependency decision, Automation and Milestone plan | Qualify n8n 3.7.6 stable v3 and 2.50.20 maintenance v2 by official image digest. Record provenance and available attestations at T1. Runtime selection remains pending evidence. | D2 |
| Acceptance matrix | Add S3 tests for null IDs, drift, bucket enforcement, delete markers, expiry replay and the React upload path. Apply the same workflow suite to both approved comparison inputs. | B7, D2 |
| Remaining risks and release governance | Track pilot S3 operational qualification and the n8n selection separately. Keep T0 open for explicit founder and independent engineering/security approval. | B7, D2 |

B5 and B6 carry forward from the v0.4 review, as do the pypdf comparison and synthetic-only MinIO boundary. Prior revisions v0.1–v0.4 are preserved.
