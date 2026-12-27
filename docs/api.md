# REST API reference

[OpenAPI specification](openapi.json) · [Local Swagger UI](http://localhost:8000/docs)

Use JSON except for file uploads, which use multipart form field `file`. Register or sign in with an email address and a password of 12–128 characters. Registration also requires `name`. Use the returned token as a Bearer credential. Set `X-Workspace` to an ID returned by `GET /api/v1/me`. Omitting it selects the first membership. The UI keeps the token in memory. A page reload requires a new login.

Supply a fresh `Idempotency-Key` for each intentional invoice upload. A retry with the same content and key returns the existing ID. HTTP 202 means work is queued. Poll invoice detail for analyzed, needs_review or failed. A correction and a case transition use a body field named version. Handle 409 and 412 by refreshing.

Errors contain a safe detail message and, when the request reaches the application middleware, a request ID. Use the matching ID to inspect sanitized server logs. A 429 response includes Retry-After. Downloads return binary data.

| Method | Route | Action | Success |
|---|---|---|---|
| GET | `/health/live` | Live | 200 |
| GET | `/health/ready` | Ready | 200 |
| POST | `/api/v1/auth/register` | Register | 201 |
| POST | `/api/v1/auth/login` | Login | 200 |
| GET | `/api/v1/me` | Me | 200 |
| POST | `/api/v1/auth/logout` | Logout | 200 |
| GET | `/api/v1/members` | Members | 200 |
| POST | `/api/v1/members` | Add Member | 200 |
| DELETE | `/api/v1/members/{mid}` | Remove | 200 |
| POST | `/api/v1/invoices` | Upload | 202 |
| GET | `/api/v1/invoices` | Invoices | 200 |
| GET | `/api/v1/invoices/{iid}/preview` | Preview | 200 |
| GET | `/api/v1/files/{fid}/download` | Download | 200 |
| POST | `/api/v1/invoices/{iid}/retry` | Retry | 202 |
| GET | `/api/v1/invoices/{iid}` | Detail | 200 |
| POST | `/api/v1/invoices/{iid}/revisions` | Correct | 202 |
| POST | `/api/v1/invoices/{iid}/baseline` | Baseline | 200 |
| GET | `/api/v1/vendors` | Vendors | 200 |
| GET | `/api/v1/vendors/{vid}` | Vendor | 200 |
| POST | `/api/v1/investigations` | Create Case | 201 |
| GET | `/api/v1/investigations` | Cases | 200 |
| GET | `/api/v1/investigations/{cid}` | Case Detail | 200 |
| PATCH | `/api/v1/investigations/{cid}` | Transition | 200 |
| POST | `/api/v1/investigations/{cid}/notes` | Add Note | 200 |
| POST | `/api/v1/investigations/{cid}/evidence` | Add File | 200 |
| POST | `/api/v1/investigations/{cid}/reports` | Export | 200 |
| GET | `/api/v1/dashboard` | Dashboard | 200 |
| GET | `/api/v1/audit` | Activity | 200 |
| GET | `/api/v1/notifications` | Alerts | 200 |
| PATCH | `/api/v1/notifications/{nid}` | Seen | 200 |
| GET | `/api/v1/conversations` | Threads | 200 |
| POST | `/api/v1/conversations` | Send | 200 |
| GET | `/api/v1/conversations/{tid}` | Messages | 200 |
