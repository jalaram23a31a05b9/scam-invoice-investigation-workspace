# Requirements and acceptance plan
> Phase 1 design record. See the [implementation notes](verification.md) and [actual API](api.md) for the delivered behavior.

The user needs to decide **what deserves investigation and why**. A reviewer should be able to trace every warning to a page, compare it with authorized history, and record what happened next. The system cannot establish account ownership, authenticate an email sender from a printed address, authorize payment or determine criminal intent.

## A single review, end to end

A reviewer uploads a second copy of invoice 4826. The workspace already contains that number under the same vendor. The new copy gives a different account and asks the reviewer to skip approval. The system should reveal both page references and the baseline date, explain the proposed score of 80, then let the reviewer open a case. The reviewer may discover a legitimate correction. A note records that explanation, and closing the case preserves the original warnings. The example is synthetic.

## Roles and decision rights

Registration creates a private workspace. Team access is by explicit membership. A person can belong to multiple workspaces with different roles. All permissions below apply only inside the active workspace.

| Action | Viewer | Investigator | Owner |
|---|:---:|:---:|:---:|
| Read dashboards, masked fields, case history, safe previews | Yes | Yes | Yes |
| Upload, correct extraction, create cases, add evidence, ask the assistant | No | Yes | Yes |
| Change status, export a masked report, access original files with audit | No | Yes | Yes |
| Confirm a vendor baseline, manage membership, reopen a case, review audit records, initiate deletion | No | No | Yes |

Conversations are private to their creator within that membership. Sharing a finding requires a deliberate case note. Removing the last owner fails. A user cannot select a privileged role at registration.

## Acceptance criteria

| ID | Phase | Observable pass condition |
|---|---:|---|
| DB01 | 2 | A fresh PostgreSQL database migrates to head. Conflicting memberships and cross-workspace links fail. A rollback and reapply succeed on disposable data. |
| ID01 | 3 | Registration, login, expiry and logout work with Argon2id and JWT. Replay after logout fails. Invalid logins get a generic error and repeated attempts receive a rate limit. |
| ID02 | 3 | A second user cannot read an invoice by guessing its ID or infer its presence from a counter, download, vector match or audit record. A demoted user loses write access immediately. |
| UP01 | 4 | Accept validated PDF, JPG/JPEG and PNG. Reject oversized, encrypted, corrupt or mismatched files with a specific safe error. Retried requests return the same resource. |
| EX01 | 4 | Capture number, vendor name, identifier, contact, invoice and due dates, currency, subtotal, taxes, total and payment details with page sources. Missing or ambiguous values stay unknown. |
| EX02 | 4 | Embedded text and scanned pages in one PDF both work. A reviewer can correct a reading without erasing the source, actor, time or previous analysis. |
| RS01 | 5 | Each rule has positive, negative and missing-input tests. The same inputs and rule version produce the same score. A low-quality scan never silently becomes Low. |
| RS02 | 5 | Explain every warning with evidence, weight, uncertainty and next action. Never present an AI judgment as verified identity, fraud or a payment instruction. |
| AI01 | 5, 6 | Explain a risk, cite suspicious details, compare two selected invoices, discuss payment risk and summarize a case. Each supported assertion has a resolvable in-scope source. Missing evidence triggers abstention. |
| AI02 | 5, 8 | Reject injected instructions, invented citations, unsupported claims and malformed output. Mock failures in CI and run a separate real-model smoke check on synthetic data. |
| CA01 | 6 | Create a case with one or more invoices, attach evidence and notes, progress through allowed states and export a masked PDF from a recorded revision. Simultaneous edits cannot silently overwrite each other. |
| VE01 | 6 | Show vendor history, duplicate pairs, changed details and flagged activity with links. Ambiguous matches remain unlinked until review. An upload cannot update the trusted baseline. |
| DA01 | 6, 7 | Dashboard counts, timeline, risk bars and monthly trends reconcile with a seeded dataset, including retries, reanalysis, closures and empty periods. |
| UI01 | 7 | Sidebar, upload by keyboard or drop, search, filters, sortable paginated tables, preview, details, case progress and chat work in both themes at 360, 768 and 1440 px. |
| UI02 | 7 | Focus remains visible. Labels accompany chart colors. Live status and errors are announced. A retry preserves entered notes. Empty, loading, success and failure states reflect API responses. |
| OP01 | 8, 9 | Unit, integration, authentication, upload, database, UI and security tests pass. Docker starts from a clean checkout. Crash recovery creates one analysis version and one completion notification. |
| OP02 | 10 | On free plans, verify HTTPS registration through report export, independent tenant denial, working AI and persistence after restart. Record URLs only after success. |
| GH01 | 11 | Publish reviewed source under the confirmed owner. Check the commit, license choice, README, screenshots made with synthetic data, schema, architecture, setup, deployment, demo and API links. |
| E2E01 | 12 | Run the documented clean install, test the deployed flows again with two users, verify links and record any remaining limitations. |

## Counting rules

Choose one workspace and an explicit reporting time zone. Store UTC times. Resolve local calendar boundaries before querying. Use half-open time intervals and count each invoice once using its latest completed analysis.

- **Analyzed** counts distinct scored invoices. **Suspicious** counts those at Medium or above. **Risk distribution** partitions all scored invoices into four bands. Waiting, failed and needs-review records have separate counts.
- **High-risk cases** counts distinct open or active cases linked to at least one High or Critical invoice. **Pending** counts all cases in open, investigating or waiting states. These two counts overlap.
- **Monthly activity** groups case openings and closure events separately. Include empty months. Reopening and closing again adds a closure event. **Recent activity** lists permitted events in descending time and ID order.
- **Acceptance fixture** uses scores 0, 30, 65 and 80 plus one unreadable scan. Link 65 and 80 to the same active case and 30 to a closed case. Expect four analyzed, three suspicious, one high-risk case, one pending case, one unscored document and one record per band.

## Proposed defaults to validate

Start with English OCR, a 10 MiB upload cap, 10 PDF pages, 12 megapixels per decoded image and one page in memory at a time. Support decimal money with explicit currency including INR. Keep the original date text if day and month are ambiguous. Unknown languages or unclear layouts need human review. Limit the public portfolio deployment to synthetic examples until privacy, retention and resource isolation are validated.
