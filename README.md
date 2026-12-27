# Scam & Invoice Investigation Workspace

**InvoiceGuard** is a full-stack review tool for suspicious payment requests. Upload a PDF or image, inspect the extracted values, compare vendor history, and document the result in a case. Each indicator includes its source, points and suggested follow-up. The application never approves a payment or certifies a vendor.

| Resource | Availability |
|---|---|
| Live demo | [Open InvoiceGuard](https://scam-invoice-investigation-workspace.onrender.com/) · [Reference PDF](https://scam-invoice-investigation-workspace.onrender.com/examples/sample-1.pdf) · [Changed payment PDF](https://scam-invoice-investigation-workspace.onrender.com/examples/sample-8.pdf) |
| GitHub repository | [jalaram23a31a05b9/scam-invoice-investigation-workspace](https://github.com/jalaram23a31a05b9/scam-invoice-investigation-workspace) |
| API documentation | [Live Swagger UI](https://scam-invoice-investigation-workspace.onrender.com/docs) · [Live OpenAPI](https://scam-invoice-investigation-workspace.onrender.com/openapi.json) · [33 operations](docs/api.md) · [OpenAPI](docs/openapi.json) · [Local Swagger UI](http://localhost:8000/docs) |
| Setup | [Installation guide](#installation-guide) · [Deployment](docs/operations.md) · [Tests](docs/verification.md) |
| Design | [System architecture](docs/architecture.md) · [Schema](docs/schema.md) · [Security](docs/api-and-security.md) |

**Try the public demo** · Create a test account with a fictional name, a unique email at `example.org` and a new test password of 12 or more characters. Use only synthetic files. Documents and notes persist on the demo server. Redacted questions and review observations may be sent to Cloudflare Workers AI. Do not include real personal, banking or business information. A sleeping free instance can take a minute to start.

[Follow the two-invoice walkthrough](#project-demonstration) · [API readiness](https://scam-invoice-investigation-workspace.onrender.com/health/ready) · [Live test results](docs/verification.md)

![Dashboard with eight synthetic invoices and three investigations](docs/screens/overview.png)

## Installation guide

### Windows 11

Install Python 3.12 and Docker Desktop with Linux containers enabled. Start Docker Desktop. Extract the project into a writable directory and open PowerShell in the directory containing compose.yaml.

```powershell
.\Start-Workspace.ps1 -WithAI
```

This creates private local settings on first run, starts Ollama, downloads the local Qwen model, builds the services and generates synthetic sample documents under tmp/synthetic. The first run downloads dependencies and model weights. Omit -WithAI on a fresh setup to run with deterministic scoring and evidence search alone. If script execution is restricted, use the individual commands below with **python** in place of **python3**.

### Linux, WSL or manual startup

```bash
python3 tools/configure.py --ai
docker compose --profile ai up -d ollama
docker compose --profile ai exec -T ollama ollama pull qwen2.5:1.5b
docker compose up -d --build
docker compose ps
```

Open [the workspace](http://localhost:8080), create a local account and sign in. Passwords require at least 12 characters. Access tokens stay in browser memory and expire after 15 minutes. Reloading the app requires a new login. The interactive API is at [localhost port 8000](http://localhost:8000/docs). Stop services with `docker compose --profile ai down`. Keep the .env file and volumes together. Losing DATA_KEY makes previous originals unreadable.

For a fresh rules-only installation omit --ai and both Ollama commands. The configuration helper preserves existing settings. If enabling AI later, set LLM_URL to http://ollama:11434 in the private .env before restarting both Python services. Avoid publishing that file.

The code also runs directly on Linux. See the [non-container setup and test commands](docs/operations.md). The included screenshots and tests used direct processes and a local llama.cpp model. Docker Compose configuration was validated. Render built and ran the single-host Dockerfile. The multi-service Compose launch and Windows script still need a runtime check.

## Project demonstration

In the hosted demo, use the two example PDF links in **Upload invoice**. For local use, generate synthetic PDFs with `python tools/synthetic.py` in an environment with ReportLab installed or use the samples created by the Windows launcher. All names and bank numbers in these documents are fictitious.

1. Upload sample-1.pdf. Inspect the original page and choose **Set vendor reference** on this synthetic record. A reviewer would need to independently confirm these details in a real review.
2. Upload sample-8.pdf. It repeats CP-4826, changes the payment account and asks to skip approval. Expect 30 + 35 + 15 = **80, Critical**. This is an uncalibrated priority score. It is not a probability of fraud.
3. Follow **View earlier invoice** to compare sources. Open an investigation from the newer invoice. Record a note, attach a sample PDF and change the status to investigating.
4. In **AI assistant**, select two invoices and ask “Compare these invoices.” Follow the cited source links. If the local model is unavailable, the UI identifies the evidence-only response.
5. Export a PDF, close the case with a reason and check the dashboard. The pending case count should fall while both invoices remain in history.

![Invoice detail with three attributed indicators and the source document](docs/screens/invoice.png)

## Features and technology stack

| Component | Implementation |
|---|---|
| Client | React, JavaScript, HTML, CSS, Lucide and locally bundled fonts. Light and dark modes, keyboard-accessible upload, mobile navigation, filtering, notifications and readable risk labels. |
| API | FastAPI, Pydantic and SQLAlchemy. Separate identity, processing, risk, investigation, vendor, storage and assistant modules. Swagger and JSON request logs. |
| Identity | Argon2id password hashing, short-lived JWT access, revocable sessions, workspace roles and database-backed request limits. |
| Persistence | PostgreSQL, Alembic, pgvector, composite tenant foreign keys, forced row policies, versioned observations and immutable analysis records for the runtime role. |
| Documents | Poppler, Tesseract English OCR, Pillow and pypdf. Restricted page and image sizes, encrypted local or S3-compatible object storage, masked account comparisons and ReportLab PDF reports. |
| AI | Local Ollama or llama.cpp, optional Cloudflare Workers AI. Document and note retrieval uses 384-dimensional hashed word features with pgvector cosine search. The model selects and orders validated observations with source IDs. |
| Tests | pytest, Vitest, Testing Library and Playwright. Synthetic fixtures cover unauthorized access, upload retries, OCR, scoring, chat, case transitions and downloads. |

## Architecture

```mermaid
flowchart TD
  UI["React client"] -->|"HTTPS and JWT"| API["FastAPI and workspace authorization"]
  API -->|"Records and queued work"| DB[("PostgreSQL and pgvector")]
  API -->|"Encrypted originals"| FILES["Local directory or private bucket"]
  DB -->|"Claim a job"| WORK["Python worker"]
  FILES --> WORK
  WORK --> OCR["PDF text or OCR"]
  OCR --> RISK["Versioned indicators"]
  RISK --> DB
  API --> RAG["Scoped retrieval"]
  RAG --> DB
  RAG --> MODEL["Optional model"]
  MODEL --> CHECK["Validate source IDs"]
  CHECK --> DB
```

Node.js builds and tests React. A separate Node backend would duplicate authorization. PostgreSQL coordinates worker claims and evidence search without another paid queue or vector service. A worker crash leaves an expiring lease that another consumer can reclaim. The small hosted profile bundles the compiled client with one Python service. Separate worker processes are preferable when sustained load warrants them. No production capacity or accuracy claim is made.

[Dark dashboard](docs/screens/dark.png) · [Mobile view](docs/screens/mobile.png) · [Sign-in screen](docs/screens/welcome.png)

## Deployment and security

The [hosted demo](https://scam-invoice-investigation-workspace.onrender.com/) serves React, FastAPI and one background consumer from a single Render Free web service in Singapore. An external Neon Free project provides PostgreSQL, pgvector and a private object bucket. The optional LLM runs on Cloudflare Workers AI Free. The app falls back to cited records if inference is unavailable. Free compute hours and AI quotas are shared with other projects in the same account. This setup is intended for small synthetic demonstrations.

Read the [operating guide](docs/operations.md), [free hosting constraints and AWS alternative](docs/hosting.md), and [verification record](docs/verification.md). The external database schema and private storage were provisioned independently of the local test data. No user documents or login credentials are distributed in this repository.

Use synthetic documents only until verified email enrollment, deletion policies, stronger file sandboxing, provider cost controls, load testing and an independent security review are complete. All model suggestions require human review. Third-party model weights remain subject to their own licenses and are not bundled.

## License

[MIT](LICENSE) for the project code. See individual dependencies and model providers for their terms.
