# Verification record

Review date 27 December 2026. This record distinguishes local exercises from hosted checks.

| Check | Result |
|---|---|
| PostgreSQL 17.12 and pgvector 0.8.0 | Upgrade, downgrade on a disposable database, reapply and Alembic schema check succeeded. A separate fresh database accepted the exported bootstrap SQL. |
| Python tests | 23 tests passed, including 17 subtests. Covered browser-facing API behavior, database isolation, synthetic PDF/JPG/PNG, authentication, role restrictions, rule examples, mocked model failures and a real local model call. |
| React | Four Vitest component tests passed. The Vite production build succeeded. |
| Browser | Chromium passed registration through sign-out with eight synthetic invoices, a vendor reference, critical review, note, report download, chat and responsive layout. The same flow passed against the bundled frontend served by the Python hosting entry point with local encrypted files. |
| Inference | Qwen2.5 0.5B Instruct, Q4_K_M, ran using llama-cpp-python 0.3.38 over loopback. Schema-constrained responses passed. The suggested Ollama 1.5B profile and Workers AI require separate verification. |
| Configuration | Docker Compose accepted the database, migrator, API, worker, frontend and optional Ollama profile. No usable Docker daemon was available. Windows launch and image builds remain to be tested. |
| Neon | Verified the Free project in Singapore, private uploads bucket and SQL revision 0001. Query returned 24 application tables, 17 with forced row policies, 3 roles and vector 0.8.7. The runtime role is restricted, has invoice read access and cannot delete audit entries. |
| Remaining live checks | The hosted Python process must still authenticate using its restricted credential, prove object access and verify the live browser workflow. Local results alone do not demonstrate a working public website. |

## Design changes during implementation

The Phase 1 requirements, environment notes, risk examples and proposed API/security plan document design intent. For exact deployed behavior use the generated API, schema and source files. In particular:

- Active workspace selection is by X-Workspace, checked against membership. Search uses bounded offset pagination. The invoice detail route exposes progress. The client polls status without a separate job lookup.
- Initial scope uses hashed text features for retrieval and a model constrained to select source IDs. The Phase 1 assessment schema is a design example. The adapter constructs a narrower schema dynamically for the available facts. It does not accept model-created scores, user-supplied external links or free-form bank verification.
- Scanned invoices require manual confirmation before scoring. The rule engine uses a name-based vendor grouping and manually approved reference records. A namesake vendor can create a false match. There is no external verification feed. Detection uses explicit label patterns and English OCR. Unusual layouts, mixed languages or unexpected adjustments require human review.
- The hosted profile ships the UI and API together. The background worker shares the web host for a small demo. Model generation is currently synchronous within a worker task or a chat request. This can increase latency. Redis and a separate Node service are unnecessary for the demonstrated scale.
- Uploaded bytes are encrypted. Relational metadata, notes, account suffixes and redacted chunks remain accessible to the authorized database role. Do not place personal information in free-text notes. File parsing uses a constrained subprocess without application credentials. It is not a complete security sandbox.
