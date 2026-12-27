# Scam & Invoice Investigation Workspace

**Phase 1 of 12 • Requirements and architecture**

This project will help a reviewer inspect invoices, compare vendor details, investigate payment changes and export the evidence behind a decision. The most important output is a traceable explanation. An AI assessment cannot establish fraud or approve a payment.

| Deliverable | Current status |
|---|---|
| Live demo | Planned for Phase 10. No public URL yet. |
| GitHub repository | Intended destination **jalaram23a31a05b9/scam-invoice-investigation-workspace**. Local history only. |
| API documentation | [Proposed routes and security controls](docs/api-and-security.md). The server and Swagger UI are pending. |
| What runs today | Contract tests and isolated PostgreSQL, pgvector, PDF and OCR feasibility checks. |

## Features and design

Read [acceptance criteria and permissions](docs/requirements.md) first. The [architecture and data model](docs/architecture.md) explain how a review moves from upload to report. The [worked example](docs/analysis.md) shows why a repeated number, account change and approval bypass add up to a Critical review priority.

- **Technology stack** • React, HTML, CSS and JavaScript with Vite. Python FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL and pgvector. Poppler and Tesseract for extraction. A provider adapter for structured generation and retrieval. Node.js is for the frontend toolchain.
- **Architecture** • The API owns authorization. A worker handles OCR and analysis. Private object storage holds originals. PostgreSQL keeps the case history and durable job records. Read the [deployment study](docs/hosting.md) before selecting a host.
- **Design contracts** • [Risk policy](contracts/risk-policy.json), [worked scenarios](contracts/scenarios.json) and [structured AI response](contracts/assessment.schema.json). The tests check proposed behavior with preselected indicators. They do not detect scams.

## Installation guide for the Phase 1 checks

Use Python 3.12 in the repository root. The contract tests require no accounts, Docker, data files or credentials.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r tools/probe-requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On Linux or WSL, create a virtual environment with the same requirements.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r tools/probe-requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

The optional document probe needs pdftotext, pdftoppm and Tesseract with English language data. The optional database probe needs a non-root Linux account, PostgreSQL server binaries, the server-side vector extension and a free loopback port. Adjust the binary directory to match your installation. No persistent database is required.

```bash
.venv/bin/python tools/probe.py documents
.venv/bin/python tools/probe.py database --pg-bin /usr/lib/postgresql/17/bin
```

The probes create synthetic files and a disposable cluster. See [recorded findings and limitations](docs/environment.md). The application itself is not yet runnable.

## Implementation sequence

| Phase | Exit evidence |
|---:|---|
| 1 • Requirements and architecture | Reviewed scope, security model, deployment constraints, example contracts and feasibility results |
| 2 • Backend foundation | FastAPI health routes, PostgreSQL tables, SQLAlchemy relationships, Alembic upgrade and rollback, isolation tests |
| 3 • Authentication | Registration, JWT, logout, roles and rate-limit tests |
| 4 • Processing | Verified PDF and image pipeline, provenance, worker recovery and correction tests |
| 5 • AI and risk | Deterministic rules, retrieval, real model smoke test and mocked failure cases |
| 6 • Investigations | Vendor history, cases, notes, evidence, PDF reports, notifications and dashboard queries |
| 7 • React client | Accessible, responsive dashboard, preview, review, filters and cited chat |
| 8 • Integration | API, database, component, security and end-to-end tests |
| 9 • Packaging | Reproducible Docker builds, secret checks, restore and memory measurements |
| 10 • Free deployment | Verified frontend, API, database, storage, AI and synthetic review flow |
| 11 • GitHub | Confirmed owner, reviewed history, license, working links, setup, screenshots and demonstration |
| 12 • Verification | Fresh install and live retest with recorded results |

The next step is Phase 2. Start with a disposable database, create the restricted roles and workspace constraints, and prove both migration directions before adding user-facing authentication.
