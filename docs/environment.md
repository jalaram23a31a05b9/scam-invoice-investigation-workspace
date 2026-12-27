# Development environment and feasibility
> Phase 1 design record. See the [implementation notes](verification.md) and [actual API](api.md) for the delivered behavior.

Checked on 27 December 2026. These observations apply to the temporary Linux workspace used for design. Your computer can have different tools.

| Capability | Evidence | Consequence |
|---|---|---|
| Source control | Empty starting directory, Git 2.56.1, GitHub CLI 2.46.0 signed out | Initialized local main. No authenticated CLI push was attempted. |
| Python | Python 3.12.16, uv and pip available. FastAPI import available in the base runtime | Use an isolated environment and lock runtime dependencies in Phase 2. |
| Browser build | Node 24.24.0 and npm 11.21.3. In a temporary npm directory React 19.3.1 rendered a heading using react-dom/server and Vite 8.4.6 loaded | Packages are accessible. This checks tooling only. |
| Documents | Poppler 25.03.0 and Tesseract 5.5.0 with English and orientation data | PDF text and both image probes passed. Other languages, handwriting and real layouts remain untested. |
| Database | No preinstalled server or Docker. Debian 13 PostgreSQL 17.12 and pgvector 0.8.0 packages were verified against the signed release index and extracted under a temporary directory | SQLAlchemy 2.1.10 and psycopg 3.3.11 connected over authenticated loopback. Alembic 1.20.1 was available in the isolated environment. |
| Isolation | Unix socket creation was denied in this environment. A random IPv4 loopback port with SCRAM worked | The probe never uses a remote connection string. Its cluster is torn down at exit. |
| AI and services | Ollama, Docker, Podman and Redis executables absent | No generation, container build or production service test yet. Redis is optional. |

## What was actually exercised

1. Generate a one-page synthetic PDF in a temporary directory. Recover invoice number **4826** and total **3750.00** using native PDF text extraction. Rasterize the page and independently recover both values with OCR from PNG and JPG.
2. Initialize an isolated cluster, install the vector extension, and insert three temporary test rows. The closest vector belongs to scope 2. A query constrained to scope 1 must select the second row, even though it is less similar.
3. From two simultaneous transactions, request the first unlocked row. The first connection gets row 1 and the second gets row 2. This demonstrates a job claim primitive. Lease expiry and crash recovery require application tests.

These checks measure neither OCR accuracy on real invoices nor the effectiveness of authorization or fraud detection. The example query uses an explicit predicate under a temporary administrative role. Phase 2 must independently test row-level policies under the restricted application role.

## GitHub destination

The user confirmed **jalaram23a31a05b9**. That identity was visible in the connected browser. The local project points to the requested repository name under that owner. A public repository lookup returned HTTP 404. A private repository can also produce this result.

Browser authentication does not authenticate the command line. Before publishing, check the owner and repository in an authorized session, review the staged history for secrets, then verify the resulting remote commit. No repository was created on GitHub in this phase. No provider accounts, charges or credentials are needed for these probes.
