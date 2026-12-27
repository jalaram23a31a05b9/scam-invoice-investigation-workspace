"""Generate checked-in contract references from the actual routes and tables."""

import json
from pathlib import Path

from sqlalchemy import UniqueConstraint

from api.main import app
from api.models import Base, Tenant


def export():
    directory = Path(__file__).resolve().parents[1] / "docs"
    schema = app.openapi()
    (directory / "openapi.json").write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# REST API reference",
        "",
        "[OpenAPI specification](openapi.json) · [Local Swagger UI](http://localhost:8000/docs)",
        "",
        "Use JSON except for file uploads, which use multipart form field `file`. Register or sign in with an email address and a password of 12–128 characters. Registration also requires `name`. Use the returned token as a Bearer credential. Set `X-Workspace` to an ID returned by `GET /api/v1/me`. Omitting it selects the first membership. The UI keeps the token in memory. A page reload requires a new login.",
        "",
        "Supply a fresh `Idempotency-Key` for each intentional invoice upload. A retry with the same content and key returns the existing ID. HTTP 202 means work is queued. Poll invoice detail for analyzed, needs_review or failed. A correction and a case transition use a body field named version. Handle 409 and 412 by refreshing.",
        "",
        "Errors contain a safe detail message and, when the request reaches the application middleware, a request ID. Use the matching ID to inspect sanitized server logs. A 429 response includes Retry-After. Downloads return binary data.",
        "",
        "| Method | Route | Action | Success |",
        "|---|---|---|---|",
    ]
    for path, items in schema["paths"].items():
        for method, op in items.items():
            lines.append(
                f"| {method.upper()} | `{path}` | {op['summary']} | {next(iter(op['responses']))} |"
            )
    (directory / "api.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    lines = [
        "# PostgreSQL schema",
        "",
        "Generated from the SQLAlchemy metadata for migration 0001. All tables have a UUID primary key and timezone-aware creation time. The files table stores opaque object keys. Private originals and PDF reports are encrypted separately. Raw passwords and complete payment account fields have no dedicated column.",
        "",
        "## Relationships",
        "",
        "```mermaid",
        "erDiagram",
        "  users ||--o{ memberships : joins",
        "  workspaces ||--o{ memberships : scopes",
        "  workspaces ||--o{ invoices : holds",
        "  vendors o|--o{ invoices : supplies",
        "  invoices ||--o{ invoice_revisions : preserves",
        "  invoices ||--o{ analysis_results : scores",
        "  analysis_results ||--o{ risk_indicators : explains",
        "  invoices ||--o{ investigation_invoices : links",
        "  investigations ||--o{ investigation_invoices : includes",
        "  investigations ||--o{ investigation_notes : records",
        "  investigations ||--o{ evidence_files : attaches",
        "  chat_conversations ||--o{ chat_messages : contains",
        "```",
        "",
        "## Storage conventions",
        "",
        "The login database role cannot bypass tenant row policies. The application sets a transaction-local workspace after membership checks. Composite foreign keys carry workspace_id to prevent cross-tenant links. Global identity, rate limit and work-claim tables are accessed through server-side checks. Document fields, source positions and the model assessment are versioned JSON records. The pgvector column stores 384 hashed features. Match indexes intentionally allow repeated invoice numbers.",
        "",
    ]
    tenant = {x.__tablename__ for x in Tenant.__subclasses__()}
    for table in Base.metadata.sorted_tables:
        lines.extend(
            [
                "## " + table.name,
                "",
                "Row policy scope is "
                + (
                    "workspace."
                    if table.name in tenant
                    else "global, with application authorization."
                ),
                "",
                "| Column | SQL type | Required | References |",
                "|---|---|---|---|",
            ]
        )
        for col in table.columns:
            refs = ", ".join(sorted({k.target_fullname for k in col.foreign_keys}))
            lines.append(
                f"| {col.name} | {col.type} | {'No' if col.nullable else 'Yes'} | {refs or '—'} |"
            )
        unique = sorted(
            ", ".join(x.columns.keys())
            for x in table.constraints
            if isinstance(x, UniqueConstraint)
        )
        indexes = sorted(", ".join(x.columns.keys()) for x in table.indexes)
        if unique:
            lines.extend(["", "Unique groups include " + " · ".join(unique) + "."])
        if indexes:
            lines.extend(["", "Indexed fields include " + " · ".join(indexes) + "."])
        lines.append("")
    (directory / "schema.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    export()
