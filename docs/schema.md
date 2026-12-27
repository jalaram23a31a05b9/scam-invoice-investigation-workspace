# PostgreSQL schema

Generated from the SQLAlchemy metadata for migration 0001. All tables have a UUID primary key and timezone-aware creation time. The files table stores opaque object keys. Private originals and PDF reports are encrypted separately. Raw passwords and complete payment account fields have no dedicated column.

## Relationships

```mermaid
erDiagram
  users ||--o{ memberships : joins
  workspaces ||--o{ memberships : scopes
  workspaces ||--o{ invoices : holds
  vendors o|--o{ invoices : supplies
  invoices ||--o{ invoice_revisions : preserves
  invoices ||--o{ analysis_results : scores
  analysis_results ||--o{ risk_indicators : explains
  invoices ||--o{ investigation_invoices : links
  investigations ||--o{ investigation_invoices : includes
  investigations ||--o{ investigation_notes : records
  investigations ||--o{ evidence_files : attaches
  chat_conversations ||--o{ chat_messages : contains
```

## Storage conventions

The login database role cannot bypass tenant row policies. The application sets a transaction-local workspace after membership checks. Composite foreign keys carry workspace_id to prevent cross-tenant links. Global identity, rate limit and work-claim tables are accessed through server-side checks. Document fields, source positions and the model assessment are versioned JSON records. The pgvector column stores 384 hashed features. Match indexes intentionally allow repeated invoice numbers.

## rate_limits

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| key | VARCHAR(90) | Yes | — |
| hits | INTEGER | Yes | — |
| until | DATETIME | Yes | — |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include key.

Indexed fields include created_at · until.

## roles

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| name | VARCHAR(20) | Yes | — |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include name.

Indexed fields include created_at.

## users

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| email | VARCHAR(254) | Yes | — |
| name | VARCHAR(80) | Yes | — |
| password_hash | TEXT | Yes | — |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include email.

Indexed fields include created_at.

## workspaces

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| name | VARCHAR(100) | Yes | — |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Indexed fields include created_at.

## audit_logs

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| actor | CHAR(32) | Yes | users.id |
| action | VARCHAR(100) | Yes | — |
| target | CHAR(32) | No | — |
| workspace_id | CHAR(32) | Yes | workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include created_at · workspace_id.

## files

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| key | VARCHAR(80) | Yes | — |
| media | VARCHAR(60) | Yes | — |
| size | INTEGER | Yes | — |
| digest | VARCHAR(64) | Yes | — |
| actor | CHAR(32) | Yes | users.id |
| workspace_id | CHAR(32) | Yes | workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include key · workspace_id, id.

Indexed fields include created_at · workspace_id.

## investigations

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| title | VARCHAR(150) | Yes | — |
| status | VARCHAR(30) | Yes | — |
| version | INTEGER | Yes | — |
| actor | CHAR(32) | Yes | users.id |
| updated | DATETIME | Yes | — |
| workspace_id | CHAR(32) | Yes | workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include created_at · status · workspace_id.

## memberships

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| workspace_id | CHAR(32) | Yes | workspaces.id |
| user_id | CHAR(32) | Yes | users.id |
| role | VARCHAR(20) | Yes | roles.name |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, user_id.

Indexed fields include created_at · user_id · workspace_id.

## sessions

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| user_id | CHAR(32) | Yes | users.id |
| expires | DATETIME | Yes | — |
| revoked | BOOLEAN | Yes | — |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Indexed fields include created_at · expires · user_id.

## vendors

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| name | VARCHAR(180) | Yes | — |
| normalized | VARCHAR(180) | Yes | — |
| workspace_id | CHAR(32) | Yes | workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id · workspace_id, normalized.

Indexed fields include created_at · workspace_id.

## chat_conversations

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| actor | CHAR(32) | Yes | users.id |
| case_id | CHAR(32) | No | investigations.id |
| invoices | JSONB | Yes | — |
| workspace_id | CHAR(32) | Yes | investigations.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include actor · created_at · workspace_id.

## evidence_files

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| case_id | CHAR(32) | Yes | investigations.id |
| file_id | CHAR(32) | Yes | files.id |
| label | VARCHAR(160) | Yes | — |
| workspace_id | CHAR(32) | Yes | files.workspace_id, investigations.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include case_id · created_at · workspace_id.

## investigation_notes

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| case_id | CHAR(32) | Yes | investigations.id |
| actor | CHAR(32) | Yes | users.id |
| kind | VARCHAR(32) | Yes | — |
| body | TEXT | Yes | — |
| workspace_id | CHAR(32) | Yes | investigations.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include case_id · created_at · workspace_id.

## invoices

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| file_id | CHAR(32) | Yes | files.id |
| vendor_id | CHAR(32) | No | vendors.id |
| actor | CHAR(32) | Yes | users.id |
| request_key | VARCHAR(100) | Yes | — |
| number | VARCHAR(100) | No | — |
| currency | VARCHAR(3) | No | — |
| amount | NUMERIC(18, 4) | No | — |
| status | VARCHAR(30) | Yes | — |
| error | VARCHAR(200) | No | — |
| revision | INTEGER | Yes | — |
| accepted | BOOLEAN | Yes | — |
| workspace_id | CHAR(32) | Yes | files.workspace_id, vendors.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, actor, request_key · workspace_id, id.

Indexed fields include created_at · vendor_id · workspace_id · workspace_id, vendor_id, number.

## reports

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| case_id | CHAR(32) | Yes | investigations.id |
| file_id | CHAR(32) | Yes | files.id |
| version | INTEGER | Yes | — |
| workspace_id | CHAR(32) | Yes | files.workspace_id, investigations.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include case_id · created_at · workspace_id.

## vendor_baselines

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| vendor_id | CHAR(32) | Yes | vendors.id |
| actor | CHAR(32) | Yes | users.id |
| details | JSONB | Yes | — |
| workspace_id | CHAR(32) | Yes | vendors.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include created_at · vendor_id · workspace_id.

## analysis_results

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| invoice_id | CHAR(32) | Yes | invoices.id |
| version | INTEGER | Yes | — |
| policy | VARCHAR(48) | Yes | — |
| score | INTEGER | No | — |
| band | VARCHAR(12) | No | — |
| assessment | JSONB | Yes | — |
| workspace_id | CHAR(32) | Yes | invoices.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id · workspace_id, invoice_id, version.

Indexed fields include created_at · invoice_id · workspace_id.

## chat_messages

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| conversation_id | CHAR(32) | Yes | chat_conversations.id |
| role | VARCHAR(16) | Yes | — |
| body | TEXT | Yes | — |
| sources | JSONB | Yes | — |
| workspace_id | CHAR(32) | Yes | chat_conversations.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include conversation_id · created_at · workspace_id.

## document_chunks

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| invoice_id | CHAR(32) | No | invoices.id |
| case_id | CHAR(32) | No | investigations.id |
| version | INTEGER | Yes | — |
| source | VARCHAR(180) | Yes | — |
| body | TEXT | Yes | — |
| embedding | VECTOR(384) | Yes | — |
| workspace_id | CHAR(32) | Yes | investigations.workspace_id, invoices.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include case_id · created_at · invoice_id · workspace_id.

## investigation_invoices

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| case_id | CHAR(32) | Yes | investigations.id |
| invoice_id | CHAR(32) | Yes | invoices.id |
| workspace_id | CHAR(32) | Yes | investigations.workspace_id, invoices.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, case_id, invoice_id · workspace_id, id.

Indexed fields include case_id · created_at · invoice_id · workspace_id.

## invoice_revisions

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| invoice_id | CHAR(32) | Yes | invoices.id |
| version | INTEGER | Yes | — |
| actor | CHAR(32) | Yes | users.id |
| fields | JSONB | Yes | — |
| reason | VARCHAR(500) | Yes | — |
| workspace_id | CHAR(32) | Yes | invoices.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id · workspace_id, invoice_id, version.

Indexed fields include created_at · invoice_id · workspace_id.

## notifications

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| actor | CHAR(32) | Yes | users.id |
| body | VARCHAR(220) | Yes | — |
| invoice_id | CHAR(32) | Yes | invoices.id |
| seen | BOOLEAN | Yes | — |
| workspace_id | CHAR(32) | Yes | invoices.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include actor · created_at · workspace_id.

## processing_jobs

Row policy scope is global, with application authorization.

| Column | SQL type | Required | References |
|---|---|---|---|
| workspace_id | CHAR(32) | Yes | invoices.workspace_id, workspaces.id |
| invoice_id | CHAR(32) | Yes | invoices.id |
| version | INTEGER | Yes | — |
| attempts | INTEGER | Yes | — |
| ready | DATETIME | Yes | — |
| lease | CHAR(32) | No | — |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include invoice_id, version.

Indexed fields include created_at · ready.

## risk_indicators

Row policy scope is workspace.

| Column | SQL type | Required | References |
|---|---|---|---|
| analysis_id | CHAR(32) | Yes | analysis_results.id |
| code | VARCHAR(60) | Yes | — |
| points | INTEGER | Yes | — |
| explanation | TEXT | Yes | — |
| action | TEXT | Yes | — |
| sources | JSONB | Yes | — |
| workspace_id | CHAR(32) | Yes | analysis_results.workspace_id, workspaces.id |
| id | CHAR(32) | Yes | — |
| created_at | DATETIME | Yes | — |

Unique groups include workspace_id, id.

Indexed fields include analysis_id · created_at · workspace_id.
