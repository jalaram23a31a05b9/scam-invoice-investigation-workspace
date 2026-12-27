# System architecture
> Phase 1 design record. See the [implementation notes](verification.md) and [actual API](api.md) for the delivered behavior.

**Decision** • One modular FastAPI codebase serves a React client and a durable Python worker. This keeps permissions and evidence handling in one place. PostgreSQL stores all durable workflow state. An independent worker can be scaled later using the same code and job records.

```mermaid
flowchart TD
  B["React reviewer interface"] -->|"HTTPS and JWT"| A["FastAPI access checks"]
  A -->|"Private originals"| S["File storage"]
  A -->|"Records and job enqueue"| D[("PostgreSQL and pgvector")]
  D -->|"Claim with lease"| W["Python worker"]
  S -->|"Read authorized file"| W
  W --> O["PDF text or Tesseract"]
  O --> R["Normalize and score"]
  R -->|"Findings and references"| D
  A --> Q["Scoped evidence retrieval"]
  R --> Q
  Q -->|"Restricted query"| D
  Q -->|"Redacted evidence"| M["Model adapter"]
  M --> V["Check sources and claims"]
  V -->|"Assessment or abstention"| D
```

The browser reads job progress and results through the API. It never receives database, object-store or inference credentials. The worker handles both invoice summaries and assistant jobs. The API authorizes each request before creating it and again before returning a result.

## Implementation boundaries

| Component | Responsibility | Deliberate trade-off |
|---|---|---|
| React, Vite, JavaScript, semantic HTML and CSS | Responsive dashboard, upload queue, preview, field review, cases, vendor history and cited chat | A single client uses shared components, CSS theme tokens and keyboard-accessible controls. Node.js builds and tests it. There is no second API to secure. |
| Python FastAPI, Pydantic, SQLAlchemy, Alembic | Authentication, membership, invoices, vendor profiles, investigations, reports, assistant, notifications, audit | Domain modules share a unit of work. CPU-heavy PDF and OCR processes stay out of the request loop. |
| PostgreSQL and pgvector | Scoped relational records, full-text and vector retrieval, durable work leases, account limits and audit events | Avoid another queue and vector service at pilot volume. Measure contention before introducing Redis or approximate indexes. |
| Private file adapter | Stream bytes to a nonpublic local directory or S3-compatible bucket, open a read stream, remove and check existence | Keep contents outside the database. Use opaque keys, content hashes, quarantine, cleanup jobs and restricted credentials. |
| Generation adapter | Provide embeddings and schema-constrained responses from allowed providers | Remote inference is off by default. A model timeout leaves the evidence and deterministic analysis usable. |

## From upload to report

1. Authenticate and resolve membership. Enforce body and account limits while streaming. Stage a unique private object. Record its checksum and size. In one transaction insert the invoice, file reference, idempotency key, work item and audit event. Return HTTP 202 and a job ID. A sweeper removes unreferenced staging objects after a grace period.
2. A worker claims a due job in a short transaction using row locks with SKIP LOCKED and a lease token. It commits the claim before reading or decoding. The worker gets only the required record scope. A restricted process validates pages, extracts embedded text, and rasterizes only the pages that need OCR. Reject encrypted, oversized and unsupported inputs. Generate safe previews separately.
3. Store field observations with provenance. Pause on uncertain critical fields. A review creates a new input revision. Compare against earlier vendor history, calculate weighted indicators and store immutable results. Record generation status independently so inference failures cannot erase scores.
4. Commit findings, status, in-app notification and audit history together. Require the active lease token and input revision to match before committing. A unique analysis key prevents duplicate results. Expired jobs can be reclaimed. Retry transient failures with backoff up to three attempts. Quarantine permanent failures and expose a safe reason.
5. Poll while work is active, then stop. On the free single-service profile, run one bounded consumer during service uptime, wake on enqueue and drain due jobs on startup. Resume after sleep. Do not poll an idle database continuously or keep a free host awake artificially.
6. A reviewer links invoices, adds notes and attaches supporting evidence under the same upload controls. Reports freeze analysis IDs, source revisions, timestamps, case notes and transitions. Escape text, mask account details and include unresolved questions. Authorize every download and record access.

## Lifecycle rules

| Record | Allowed transitions |
|---|---|
| Invoice | queued → processing → analyzed, needs_review or failed. Correcting or retrying returns the new revision to queued. Keep any earlier analysis visible as historical. |
| Model task | disabled or pending → available, insufficient_evidence or unavailable. Retry requires current permission and available quota. |
| Investigation | open → investigating → waiting → investigating. Investigating → closed requires a note and outcome. Only an owner can reopen to investigating with a reason. |

Case outcomes describe the review, for example **correction received**, **escalated** or **unresolved**. Closing a case never changes its original score or approves a payment. Notes append to history. An edit records a superseding note.

## Conceptual data model for Phase 2

Use UUID primary keys, timestamps with time zone, explicit foreign keys and unique constraints. Each tenant-owned table carries workspace_id. Reference a unique pair of workspace_id and parent ID so an otherwise valid foreign key cannot point into another workspace. Core fields stay relational. Use JSON only for bounded variable metadata.

| Domain | Proposed relations and invariants |
|---|---|
| Identity | users, roles, workspaces, memberships, sessions. Unique normalized login, unique role code and one membership per user per workspace. A session identifies a revocable login. |
| Vendors | vendors, vendor_baselines. Each confirmed revision carries an approver and date. Similar names alone never merge vendors. |
| Ingestion | files, invoices, invoice_revisions, field_observations. One private original per invoice. Allow a null vendor while awaiting review. Preserve original and corrected values. |
| Scoring | analysis_results, risk_indicators, indicator_sources. Unique invoice revision and analysis version. Constrain score to 0–100. An unscored document has no numeric result. |
| Investigations | investigations, investigation_invoices, investigation_notes, case_events, evidence_files, reports. Unique case and invoice pairs. Evidence references private files. Optimistic revision for status changes. |
| Retrieval | document_chunks, chunk_embeddings, chat_conversations, chat_messages, message_sources. Track source revision, offsets, embedding model and message author. Keep assistant conversations scoped to both membership and user. |
| Operations | processing_jobs, request_keys, notifications, audit_logs, rate_limit_buckets. Unique request keys scoped by actor, workspace and operation. Append-only application audit access. |

An invoice number is deliberately **indexed without a uniqueness constraint** on workspace, vendor and normalized number. Rejecting duplicates would discard the evidence this product exists to find. Use matching indexes for workspace and time, case status, vendor history, unread notifications and job readiness. Start with exact vector ranking after authorization. Measure query plans before adding an ANN index.

## Failure and scaling decisions

Use async endpoints for I/O, short SQLAlchemy transactions and bounded connection pools. Budget connections across every API and worker replica. Return stable cursors using time and ID. Never cache private results across workspaces. Distribute rate limits using atomic PostgreSQL updates first. Add Redis only after measuring a bottleneck. Separate web and worker processes on hosts with the capacity to run them. Track queue age, processing time, OCR failures, unsupported claims, memory peaks and rate-limit events.

Load test a mix of scans, text PDFs, uploads, chat and case edits. Record throughput, error rates, p50 and p95 latencies and memory with the environment and fixture sizes. No capacity, availability or accuracy targets have been demonstrated yet.

## Design references

- [PostgreSQL row locking and queue use](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL row security and privileged roles](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) and [embeddings](https://docs.ollama.com/capabilities/embeddings)
