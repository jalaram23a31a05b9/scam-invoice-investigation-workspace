# API and security plan
> Phase 1 design record. See the [implementation notes](verification.md) and [actual API](api.md) for the delivered behavior.

This is the proposed contract. The server, migrations and interactive OpenAPI documentation are scheduled for implementation. Paths below are relative to /api/v1. Set W to /workspaces/{workspace_id}. Validate membership independently of the supplied path.

| Resource | Requests | Expected behavior |
|---|---|---|
| Identity | POST /auth/register, /auth/login, /auth/logout and GET /me | Issue short-lived access, revoke the session, list active memberships. |
| Access | GET W/members, PATCH W/members/{id} | Owner-managed roles and last-owner check. |
| Upload | POST W/invoices, GET W/jobs/{id}, POST W/jobs/{id}/retry | Multipart upload with Idempotency-Key. Return 202 and pollable state. Reusing a key with different content returns 409. |
| Review | GET W/invoices, W/invoices/{id}, W/invoices/{id}/preview and W/invoices/{id}/analysis | Cursor, search, risk, vendor, state and date filters. Preview is a safe rendering. |
| Correction | POST W/invoices/{id}/revisions | Require a reason and a matching prior revision. Re-run analysis. |
| Vendor | GET W/vendors, W/vendors/{id} and W/vendors/{id}/invoices. POST W/vendors/{id}/baselines | Review activity and approve a baseline through an owner action. |
| Cases | GET or POST W/investigations, GET or PATCH W/investigations/{id} | Link multiple invoices. Require If-Match for changes. Return 412 on stale edits. |
| Evidence | POST W/investigations/{id}/notes or /evidence. GET W/files/{id}/download | Preserve history, authorize originals separately and enforce the same validation as uploads. |
| Reports | POST W/investigations/{id}/reports, GET W/reports/{id}/download | Create a revision-specific masked PDF for an authorized actor. |
| Chat | POST W/conversations, POST or GET W/conversations/{id}/messages | Authorize the selected case and invoice IDs, enqueue inference, return claims and verified source references or an abstention. |
| Activity | GET W/dashboard, W/notifications and W/audit. PATCH W/notifications/{id} | Scoped aggregates, own notifications and owner-only audit. |
| Operations | GET /health/live and /health/ready, outside the API prefix | Liveness is process-only. Readiness checks the database and migration state without exposing secrets. |

Use one error envelope with code, plain-language message, request ID and optional field errors. Middleware catches unexpected exceptions and logs a sanitized event. Return 401 for invalid credentials, 403 for forbidden actions within a known workspace, 404 for inaccessible resources, 413 for oversized uploads, 415 for unsupported types, 422 for invalid input, 429 with Retry-After for limits and 503 for temporary outages. Swagger and the generated OpenAPI document must describe the real endpoints and authorization requirements.

## Threats, controls and release tests

| Threat | Required control | Negative test |
|---|---|---|
| Unauthorized access | Resolve actor, session, membership and resource on each request. Add PostgreSQL row policies, forced on tenant tables, using a restricted non-owner role without BYPASSRLS. Set tenant context per transaction. Only a narrow queue operation can claim work across scopes. | Reuse a pooled connection across tenants. Try a different workspace ID in note, attachment, search, comparison, report and chat requests. No information may escape. |
| Account compromise | Argon2id with a baseline of 19 MiB, two iterations and one lane, then benchmark. Pin JWT signing algorithm, validate issuer, audience, subject, expiry, session and unique ID. Use a 15-minute in-memory bearer token and reauthenticate after expiry. Logout invalidates the session immediately. | Expired or invalid tokens, changed roles and requests after logout fail. No password, login token or API key appears in logs or browser storage. |
| Abuse or unexpected billing | Rate-limit by actor and IP with a trusted proxy allowlist, account for concurrent work and cap provider calls. Initial limits of five failed logins per 15 minutes per account and source, ten uploads per hour per actor and ten chat questions per minute per actor are tunable. | Concurrent attempts hit a shared limit. Retries do not multiply jobs. A quota failure never upgrades an account. |
| Harmful or oversized files | Stream to a private staging area. Validate extension, declared type, signature, parser results, dimensions and page count. Use bounded isolated parsing without network access. Allow no external resources or embedded actions. Serve a raster preview and force originals to download. | Reject renamed archives, active or malformed PDFs, oversized images and unsafe filenames. Remove temporary files after both normal and failed processing. |
| Injection or unwanted navigation | Use typed allowlists, parameterized SQL, escaped text, restrictive CSP, exact CORS origins and no automatic fetching of printed URLs. Treat model output as plain text. | Markup in vendor names, notes or model output stays inert. Sorting fields outside the allowlist are rejected. |
| Model misuse | Limit retrieved records, redact prompts, enforce output and citation checks, and remove tools and external verification claims. | A document asking for other customers’ data or a score change cannot influence permissions or scoring. Insufficient evidence yields no claims. |
| Leaks and stale data | TLS, encrypted volumes and objects, separate secret storage, protected account comparisons, masked suffixes, no sensitive query strings and private no-store caching. | Check logs, reports, file routes, source maps and client bundles. Permission loss must prevent later retrieval or download. |

## Operational policy

Use structured logs with timestamp, request ID, operation, duration, status and opaque IDs. Exclude raw invoices, bank numbers, authentication material, prompts, signed URLs and note text. Separate audit logs from diagnostic output. Audit access changes, original downloads, corrections, baseline approvals, reports, model use and destructive actions with actor, target, time and outcome.

Before accepting real documents, establish retention, deletion authority, recovery targets, regional storage and third-party processing terms. The synthetic demo should expire its data after seven days. On deletion, immediately block reads, revoke derived access and queue purge of files, chunks, embeddings, chat-derived references and reports. Track failed deletes for retry and document backup expiry. No real invoice should enter source control, demo screenshots or test fixtures.

## Reference guidance

- [OWASP file upload controls](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), [password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [RFC 8725 on JWT validation](https://www.rfc-editor.org/rfc/rfc8725)
- [OWASP log exclusions](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) and [LLM prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
