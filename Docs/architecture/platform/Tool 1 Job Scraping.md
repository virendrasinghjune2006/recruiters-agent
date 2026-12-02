# Tool 1: Job Scraping

Oct 18, 2026 · @Veerindra singh thakur

## Tool overview

Tool 1 turns job-alert emails into clean, deduplicated job records, so every later tool starts from trustworthy data. It is one of eight independent tools; Tool 0 (Platform Core & Orchestrator) defines the shared layer, the tool contract and the schema this tool follows.

### Purpose and scope

**It does:**

- Read alert emails from the user's alert inbox over IMAP.
- Extract, normalize and deduplicate listings.
- Detect walk-in drives and hand them to Tool 6: Walk-ins.
- Hand every new job to Tool 4: Company Intelligence, which resolves the raw company name.
- Report coverage (jobs per day per portal) and raise a warning when an alert source goes silent.

**It does not (boundaries):**

- Resolve or research companies, or find contacts (Tool 4: Company Intelligence).
- Score jobs, extract job facts or decide whether to apply (Tool 2: Qualification & Decision).
- Open application forms, send messages or contact recruiters (Tool 3: Application (Playwright), Tool 5: Outreach & Messaging).
- Crawl company career sites or scrape portals while logged in. Phase 1A discovers jobs from alert emails only; portal scraping and logins come later, opt-in.
- Own the mailbox table, the work queue or the failure model. Tool 0 owns them; this tool uses them.

### What it receives and hands over

| Direction | With | What |
| --- | --- | --- |
| Receives | Alert inbox (via Tool 0's mailbox layer) | Portal alert emails from allowlisted senders |
| Receives | candidate\_preferences (owned by Tool 2) | Target roles, locations, remote preference, experience level, employment type, used for the alert recipe and the enrichment prefilter |
| Receives | Tool 0 | Scheduled polls (10-minute tick, due every 30 minutes), manual "check now", settings, work queue |
| Hands over | Tool 4: Company Intelligence | Job id, raw company name, portal company URL if present, location, source URL (event JOB\_DISCOVERED) |
| Hands over | Tool 2: Qualification & Decision | New or updated job, with enrichment state STUB or ENRICHED (event JOB\_DISCOVERED) |
| Hands over | Tool 6: Walk-ins | Suspected or confirmed walk-in details |
| Hands over | Tool 7: Telegram Notifications & Reporting | Attention items (quarantined emails, failed items, reconnect mailbox) and the `summary` for reports |

No Application is created by this tool.

### Workflow parts this tool carries

- Job discovery and extraction from alert emails: source strategy, alert recipe, the nine-step poll cycle, deduplication, walk-in detection, enrichment of stubs, stale and closed jobs, the failed-jobs table, idempotency and audit, and handoff.

## Workflow: Job Discovery & Extraction

### Purpose and scope

Discovery turns job-alert emails into clean, deduplicated job and job-source records so every later tool starts from trustworthy data. The full list of what it does and does not do is in the Tool overview.

### Source strategy: email alerts first

Phase 1A discovers jobs only from portal alert emails (LinkedIn, Naukri, Indeed, others later). This avoids scraping, bans and terms-of-service conflicts, and it scales per user because each user brings their own alerts.

**Coverage risk and mitigation.** The concern that alerts will miss some jobs is real. The design answers it directly:

| Gap | Effect | Mitigation |
| --- | --- | --- |
| Alerts show a capped digest | Some matching jobs never appear | Several narrow alerts per user (role x location, plus remote) instead of one broad alert |
| Daily digests are slow | Late applications | Use instant or real-time alert frequency where the portal offers it; poll every 30 minutes |
| Alert emails carry thin data (title, company, location, snippet, link) | Weak matching | Save as a stub, then enrich from the public job page only for stubs that pass a cheap prefilter |
| Jobs posted only on company sites | Never seen | Out of scope for Phase 1A; the source layer is an adapter interface so other sources plug in later |
| User creates poor or too few alerts | Low volume | Onboarding generates a recommended alert list from the user's preferences and warns if an alert source is silent for 48 hours |

Target volume is 50-60 relevant jobs per day per user. The platform tracks jobs per day per portal so a coverage drop is visible.

**Mailbox access (multi-user shape).**

- Mailbox access uses IMAP with an app password, not the Gmail API or Google sign-in. The password lives in the environment or secret storage and never in the database. The table mailbox\_connections (owned by Tool 0) stores only non-secret metadata, including secret\_ref, the name of the secret. App passwords need 2-Step Verification on the Google account. Any provider that offers IMAP works, so the earlier question about Gmail only is resolved.
- Only process mail from an allowlist of portal sender addresses; discard everything else without storing it.
- Safer option for later: each user forwards alerts to a per-user ingestion address, so the platform never touches their inbox.
- Phase 1A runs for the owner only, with the multi-user shape kept in the design. Each user connects two separate mailboxes with different roles: an alert inbox that only receives portal job alerts and is read by this tool (IMAP read and move-to-Trash), and an application mailbox used to send applications and outreach and to read recruiter replies (SMTP send and IMAP read; Tool 3: Application (Playwright) and Tool 5: Outreach & Messaging). Keeping them apart protects the personal inbox from alert noise and lets applications go out from a dedicated professional address. This tool touches only the alert inbox.
- Deletion rule: once a listing is saved, its source email is moved to Trash over IMAP (never permanently deleted, so the mail provider's recovery window still applies). Emails that failed to parse or came from unknown senders stay in the inbox for review, and only allowlisted senders' mail is ever touched. The application mailbox follows a different rule, owned by Tool 5: generic acknowledgement and system mail is logged and then moved to Trash, while any substantive recruiter reply is kept and labelled (through IMAP's Gmail extension X-GM-LABELS where used).
- A failed or revoked app password trips the circuit breaker for the ALERT\_MAILBOX component and raises an urgent "reconnect mailbox" Attention item (see Tool 0, Failure, recovery and approval model).

### Inputs and triggers

Discovery runs on a schedule against the connected alert inbox, using the user's preferences to decide which alerts should exist.

**Inputs**

- Connected alert inbox (IMAP read and move-to-Trash access) and the portal sender allowlist.
- candidate\_preferences: target roles, locations, remote preference, experience level, employment type. These are per-user settings, not global rules.
- Discovery settings: poll interval, backfill window (see the settings table below).

**Alert recipe.** A deterministic generator builds the recommended alert list from preferences (each role x each location, plus remote variants). The user creates these alerts on the portals; the platform shows the list and checks that mail for each one is actually arriving.

**Triggers**

- Scheduled poll, default every 30 minutes. The schedule is driven by the 10-minute tick; a poll that is due runs at the first tick after it is due (a POLL\_MAILBOX work item).
- Manual "check now" (operation job\_scraping.run\_discovery from the frontend).
- Onboarding backfill of the last 7 days of alert mail.

### Process

One poll cycle moves each alert email through nine steps, and the mailbox cursor advances only after the results are saved.

1. **Poll.** Fetch new messages over IMAP from allowlisted senders since the stored cursor (mailbox\_connections.last\_uid) and open a discovery\_run.
2. **Classify.** Identify the portal and email template from sender and subject pattern (code first; Jev classifies a template that the patterns cannot place). An unknown template goes to quarantine as an Attention item, not into the pipeline.
3. **Extract.** A deterministic per-portal parser reads each listing. A local LLM fallback runs only when a known template suddenly yields zero listings, through the work queue, and its output is schema-validated. When the local worker is offline the email is quarantined for review.
4. **Normalize.** Produce title, raw and normalized company name, location(s), remote flag, posted time, salary and experience text if present, canonical URL and external ID. Tracking parameters are stripped; redirects are resolved only on known portal domains.
5. **Deduplicate.** Apply the layered rules in the deduplication section below.
6. **Persist.** Create or update the job and job source. A listing with thin data is marked as a stub.
7. **Walk-in check.** Suspected walk-ins follow the walk-in path (hand over to Tool 6: Walk-ins).
8. **Enrich (optional).** For stubs that pass a cheap prefilter against preferences, fetch the public job page at a low rate to fill missing fields. This step never blocks discovery.
9. **Hand off and close.** Emit JOB\_DISCOVERED for new jobs (Tool 4 resolves the company), close the discovery\_run with counts, then move each fully processed alert email to Trash over IMAP and advance the cursor.

### Decision points: code vs AI

Ordinary code makes almost every decision. AI is a fallback for messy text, and it never fills a missing value with a guess. Jev is Tool 0's decision-only classification model (structured yes/no, category or score with probabilities, no prose); code applies the confidence thresholds, and low confidence means needs review. The local LLM handles generation and extraction. Every AI step has a rule-based fallback.

| Decision | Owner | How |
| --- | --- | --- |
| Which portal and template an email is | Code, Jev for unclear cases | Sender and subject patterns first; Jev classifies the template when patterns fail; low confidence quarantines the email |
| Extracting listings from known templates | Code | Per-portal parsers |
| Extracting from a changed or unknown template | AI (local LLM fallback) | LLM output validated against a schema; low confidence goes to quarantine |
| URL canonicalization, external ID | Code | Rules per portal |
| Exact and strong duplicate matching | Code | Keys and fingerprint |
| Fuzzy duplicate suspicion | AI (advisory) | Flags a likely duplicate for review; never auto-merges |
| Walk-in keyword detection | Code, Jev for unclear cases | Keyword and date/venue patterns; Jev classifies borderline listings |
| Walk-in event detail extraction | AI (local LLM) | Free text to structured fields; missing stays empty; when the worker is offline, rule-based dates and venues are used and unclear ones go to review |
| Stale and expiry | Code | Age and last-seen rules |
| Retry counts and rate limits | Code | Fixed policy |

### Deduplication, canonical jobs and walk-ins

When unsure, prefer a false split over a false merge: a duplicate is an annoyance, a wrongly merged job is a lost opportunity.

| Level | Match | Result |
| --- | --- | --- |
| Exact | Same portal and external ID | Same job source; update last-seen only |
| Strong | Same normalized company + title + location bucket within 60 days | New job source attached to the existing canonical job |
| Fuzzy | Similar title or description but not strong | Create a separate job, flag as possible duplicate for review (jobs.possible\_duplicate\_of\_job\_id) |

**New job** means no exact source match and no strong match in the last 60 days.

**Updating a canonical job.** A new source may fill fields that are empty. It never overwrites a filled field with data from a lower-confidence source.

**Same job on several portals** gives one job with several job source rows.

**Ambiguous company.** The job is still created, with the raw company name kept (jobs.raw\_company\_name, company\_id empty, resolution\_status UNRESOLVED), and is handed to Tool 4: Company Intelligence as unresolved.

**Walk-ins.** Keywords such as "walk-in" or "walk in drive" plus a date or venue pattern mark a listing as a suspected walk-in. The event details (date, time, venue, city, documents) are extracted. If date and venue are both found, a walk-in drive is created for Tool 6: Walk-ins (with raw\_company\_name when the company is not resolved). If not, the listing is flagged for review as a FAILED\_ITEM Attention item instead of being guessed.

### Special cases

- Confidential or ambiguous postings stay unresolved with the raw company name kept; they are never dropped.
- A known template that suddenly yields zero listings triggers the LLM fallback once; a second empty result quarantines the email.
- Several portals carry the same drive or job: one job with several sources; for walk-ins the extra portals go to additional\_source\_urls.
- Mail from senders outside the allowlist is discarded without storing it and is never moved or deleted.
- Reprocessing a backfilled email that was already handled produces no new rows (see idempotency below).

### Failures, retries and the failed-jobs table

Transient problems are retried up to 3 times across poll cycles with backoff (work\_items attempt\_count and max\_attempts, outcome RETRY). After the third failure, the item is categorized and shown to the user as an Attention item (work types FAILED\_ITEM and QUARANTINED\_EMAIL, filterable in the Attention Center), where they can retry or dismiss it.

| Category | Example | Handling (outcome) |
| --- | --- | --- |
| Mailbox unavailable | App password revoked, IMAP error | RETRY; after 3 failures the ALERT\_MAILBOX breaker pauses and an urgent "reconnect mailbox" item is raised |
| Unknown template | Portal changed its email format | NEEDS\_REVIEW: quarantine the email (QUARANTINED\_EMAIL); notify; parser fix needed |
| Parse failure | Listing missing title or link | RETRY once with the LLM fallback; then FAILED item |
| Missing key fields | No company name | NEEDS\_REVIEW: save as incomplete, flag as FAILED\_ITEM |
| Ambiguous walk-in | Walk-in words but no date or venue | NEEDS\_REVIEW: flag for review |
| Suspected duplicate | Fuzzy match | NEEDS\_REVIEW: flag for review |
| Enrichment failed | Detail page unreachable | RETRY later; keep the stub; never blocks the job |
| Unconfirmed move to Trash | IMAP move result unknown | The email stays in the inbox and is re-checked by message ID on the next poll; no duplicate rows are possible |

**Filters on the Attention view:** category, portal, date, status (open, retried, dismissed).

**Stale and closed jobs.** Alert emails never announce that a job closed, so absence from alerts proves nothing. Instead:

- A job not seen again for 30 days is marked expired (unverified): jobs.closure\_state EXPIRED\_UNVERIFIED.
- A job is confirmed closed (CLOSED\_CONFIRMED) only when its public page says so, or when the application step (Tool 3) finds the page gone.
- Closed and expired jobs are never deleted (no hard delete in Phase 1A).

### Approval

No operation in this tool sends or submits anything, so nothing here needs an approval. Moving a processed alert email to Trash is the only outward change, and it is limited to allowlisted senders' mail after the listing is saved. Fuzzy duplicates are never auto-merged; they wait for the user.

### Idempotency, audit and observability

Reprocessing the same email must produce zero new rows.

- **Keys.** Each email is identified by its message ID per mailbox; each listing by (portal, external ID). Queued polls use the work\_items idempotency\_key (for example the mailbox id plus the poll window).
- **Cursor.** The mailbox cursor moves forward only after results are committed, so a crash re-reads mail instead of losing it.
- **Every poll is a discovery\_run** recording emails read, listings found, listings failed, new jobs, duplicates, failures and duration.
- **Privacy.** Store the parsed listing and the message ID, not the full email body. Keep a short raw snippet of failed parses for 14 days to debug them (proposed; the default retention for failed items in Tool 0 is 30 days, so the shorter snippet period is a setting).
- **Coverage metrics.** Jobs per day per portal and per alert; a silent source for 48 hours raises a warning.
- Every operation writes an audit event with its caller and reason (Tool 0 contract).

### Outputs, state changes and handoff

The output is a canonical job with at least one job source, a raw company name, and an enrichment state (STUB or ENRICHED).

**State changes**

- New or updated job and job source.
- A walk-in drive when a walk-in is confirmed.
- A closed discovery\_run with counts.
- Attention items (work\_items) for quarantined emails and failed items.
- Alert emails moved to Trash after they are fully processed.
- No Application is created here.

**Handoff to Tool 4: Company Intelligence.** Job id, raw company name, portal company URL if the email carried one, location, and source URL, carried by the event JOB\_DISCOVERED. Tool 4 decides whether to reuse a company or start research. This tool only stores the raw company name; it never resolves it.

### Settings

All settings are options in the frontend settings, with these defaults. Settings with no column elsewhere are stored in user\_settings.

| Area | Setting | Default | Where stored |
| --- | --- | --- | --- |
| Tool 1: Job Scraping | Alert inbox poll interval | 30 minutes | user\_settings (automation\_settings.discovery\_frequency also exists) |
| Tool 1: Job Scraping | Onboarding backfill | 7 days | user\_settings |
| Tool 1: Job Scraping | Retries before an item is marked failed | 3 | user\_settings |
| Tool 1: Job Scraping | Days unseen before a job is marked expired | 30 | user\_settings |
| Tool 1: Job Scraping | Silent alert source warning | 48 hours | user\_settings |
| Tool 1: Job Scraping | Failed-parse snippet retention | 14 days | user\_settings (proposed) |
| Tool 1: Job Scraping | Strong duplicate window | 60 days | user\_settings (proposed) |
| Tool 1: Job Scraping | Enrichment of stubs | On, low request rate, prefilter first | user\_settings (proposed) |
| Tool 1: Job Scraping | Sender allowlist | Known portal senders | mailbox\_connections.sender\_allowlist |

## Tool interface

This section follows the tool contract in Tool 0: one implementation with three thin adapters (REST for the frontend, an MCP server, LLM function definitions generated from the same schemas), no business logic in adapters, results in the standard envelope (ok, outcome, work\_item\_id, data, error), and error outcomes from the vocabulary RETRY, NEEDS\_INPUT, NEEDS\_REVIEW, MANUAL, FAILED, UNCONFIRMED. Every call carries candidate\_profile\_id (single-user now, multi-user shape kept). Operations are proposed, to be refined when this tool is built.

### Operations (proposed)

| Operation | Purpose | Input | Output | Mode | Callers |
| --- | --- | --- | --- | --- | --- |
| job\_scraping.run\_discovery | Poll the alert inbox now or run a backfill | mailbox\_connection\_id (optional), backfill\_days (optional) | work\_item\_id, then discovery\_run id with counts | queued (POLL\_MAILBOX, completed by the cloud's light-job runner) | frontend ("check now"), LLM, MCP, orchestrator |
| job\_scraping.ingest\_listing | Add one listing by hand or from another source (a job link or pasted fields) and run it through normalize, dedupe, persist | title, company name, location, source URL or external id, optional fields | job id, source id, dedupe result (NEW, EXISTING, POSSIBLE\_DUPLICATE) | sync | frontend, LLM, MCP, orchestrator |
| job\_scraping.enrich\_job | Fill a stub from the public job page | job\_id | job id, enrichment\_state | queued (low rate) | frontend, LLM, MCP, orchestrator |
| job\_scraping.get\_job | Read one job with its sources and state | job\_id | job record, sources, enrichment and closure state | sync | frontend, LLM, MCP, orchestrator |
| job\_scraping.list\_jobs | List jobs with filters | portal, date range, enrichment state, resolution status, closure state, search text, page | page of jobs | sync | frontend, LLM, MCP, orchestrator |
| job\_scraping.review\_duplicate | Resolve a possible duplicate | job\_id, decision (KEEP\_SEPARATE, MERGE\_INTO), target\_job\_id | updated jobs; merge attaches sources to the target (an explicit user choice, never automatic) | sync | frontend, LLM, MCP |
| job\_scraping.list\_failed | List quarantined emails and failed items | category, portal, date, status | page of Attention items | sync | frontend, LLM, MCP |
| job\_scraping.retry\_item | Retry a quarantined email or failed item | work\_item\_id | new work\_item\_id or result | queued | frontend, LLM, MCP |
| job\_scraping.dismiss\_item | Dismiss a failed item or quarantined email | work\_item\_id, reason | resolved item (core.resolve\_attention underneath) | sync | frontend, LLM, MCP |
| job\_scraping.get\_alert\_recipe | Generate the recommended alert list from preferences and show which alerts are arriving | none | list of alerts with last mail seen and status (ARRIVING, SILENT) | sync | frontend, LLM, MCP, orchestrator |
| job\_scraping.get\_coverage | Jobs per day per portal and per alert, silent sources | date range | counts and warnings | sync | frontend, LLM, MCP |
| job\_scraping.list\_runs | List discovery runs | date range, page | discovery\_runs with counts | sync | frontend, LLM, MCP |
| job\_scraping.expire\_stale | Mark jobs not seen for 30 days as EXPIRED\_UNVERIFIED and check silent sources | none | counts | sync (fast), called by the tick | orchestrator, scheduler |
| job\_scraping.mark\_closed | Record a confirmed closed job | job\_id, evidence | job with CLOSED\_CONFIRMED | sync | frontend, MCP, Tool 3 (through this operation) |
| job\_scraping.summary | Counts and items for the daily and evening reports | date range | new jobs, per portal, failed and quarantined, coverage warnings | sync | Tool 7 |

**Idempotency keys.** run\_discovery: mailbox id plus poll window (the 30-minute slot, or the backfill range). ingest\_listing: portal plus external id, or the canonical URL when there is no external id. enrich\_job: job id plus enrichment attempt window. retry\_item: the original item's key plus the retry number. A repeated call returns the existing result and creates no new rows.

**Permissions.** Single-user now. Reads and writes are scoped by candidate\_profile\_id. Operations that change the mailbox (moving mail to Trash) run only inside run\_discovery, never as a separate caller-facing operation.

**Approval gates.** None of these operations sends or submits anything. job\_scraping.review\_duplicate with MERGE\_INTO is always an explicit user decision; an LLM or the orchestrator may propose but not decide it.

### Events emitted (for the orchestrator)

| Event | When | Carries |
| --- | --- | --- |
| JOB\_DISCOVERED | A new job is persisted (or a stub is enriched) | job id, candidate\_profile\_id, raw company name, enrichment state |
| JOB\_UPDATED | A canonical job gains a source or a filled field | job id, what changed |
| JOB\_POSSIBLE\_DUPLICATE | A fuzzy match is flagged | job id, other job id |
| WALKIN\_SUSPECTED | A listing looks like a walk-in | job id, extracted details (or what is missing) |
| JOB\_EXPIRED | A job passes the unseen threshold | job id |
| DISCOVERY\_RUN\_COMPLETED | A discovery\_run closes | run id, counts |
| ALERT\_SOURCE\_SILENT | A source sends nothing for 48 hours | portal, alert, last seen |
| MAILBOX\_RECONNECT\_NEEDED | The alert mailbox breaker trips | mailbox id |

Events are idempotent: the same change produces one event. The orchestrator uses JOB\_DISCOVERED to start the extract-facts stage in Tool 2: Qualification & Decision and company resolution in Tool 4: Company Intelligence.

### What this tool reads from other tools

- Tool 0: mailbox\_connections (ALERT\_INBOX role), work\_items, component\_health, user\_settings, the mail layer over IMAP, the worker queue for local LLM fallbacks.
- Tool 2: candidate\_preferences (target roles, locations, remote preference, experience level, employment type) for the alert recipe and the enrichment prefilter. Read as table data; when Tool 2 is absent the preferences can be entered by hand.
- Tool 4: nothing is read; Tool 1 hands over the raw company name and Tool 4 resolves it.
- Tool 6: nothing is read; Tool 1 hands over suspected walk-ins.

### The summary operation

job\_scraping.summary returns, for a date range: new jobs found (total and per portal), duplicates found, stubs and enriched count, emails read and listings failed, open quarantined emails and failed items, silent alert sources, and the number of unresolved-company jobs. Tool 7 only calls it and formats.

### Standalone use

The tool runs with every other tool absent. Listings can be added by hand with job\_scraping.ingest\_listing, and the alert inbox can be polled with job\_scraping.run\_discovery. Preferences for the alert recipe can be typed in. Without Tool 4, jobs keep their raw company name and stay UNRESOLVED. Without Tool 2, jobs stay stubs or enriched and are simply listed. Without Tool 7, failed and quarantined items stay visible in the Attention Center. Without the local worker, only the local LLM fallback and walk-in detail extraction wait; everything else runs in the cloud.

## Tool data and schema

The full schema revision 0002 (principles, all new tables, enums and changes) lives in Tool 0. This section lists what Tool 1 owns or uses. Tool 1 owns the changes to discovery\_runs and the posting fields of jobs; the jobs table itself is shared. The changes ship in the single reviewed Alembic revision 0002\_workflow\_revision.

### Tables and who owns them

| Table | Role for Tool 1 | Owner |
| --- | --- | --- |
| discovery\_runs | One row per poll; extended (below) | Tool 1 (changes) |
| jobs | Canonical job; the posting fields below are Tool 1's | Shared; Tool 1 owns the posting fields, Tool 2 owns match\_score caching |
| job\_sources | One row per portal listing; unique (platform, external\_job\_id), is\_active; unchanged | Tool 1 (uses, no change) |
| mailbox\_connections | Alert inbox connection (role ALERT\_INBOX), cursor last\_uid, sender\_allowlist, status; Tool 1 reads and updates the cursor and last\_polled\_at | Tool 0 |
| work\_items | POLL\_MAILBOX, QUARANTINED\_EMAIL, FAILED\_ITEM and the retries and attempts of this tool | Tool 0 |
| component\_health | ALERT\_MAILBOX breaker; also JEV and LLM\_PROVIDER when classification or fallback fails | Tool 0 |
| user\_settings | The settings in the settings table of the workflow section | Tool 0 |
| walkin\_drives | Tool 1 creates a drive when date and venue are both found, with raw\_company\_name; the table and its changes are Tool 6's | Tool 6 |
| candidate\_preferences | Read only, for the alert recipe and enrichment prefilter | Tool 2 |

The frozen schema already covers: job\_sources UNIQUE(platform, external\_job\_id) and is\_active; jobs.last\_seen\_at and is\_active; jobs.experience\_min and experience\_max; jobs.salary\_min and salary\_max.

### Changes to existing tables

**discovery\_runs**

| Column | Type | Notes |
| --- | --- | --- |
| mailbox\_connection\_id | integer FK, nullable | Which mailbox was polled; SET NULL on delete |
| emails\_read | integer, default 0 | Alert emails fetched in the run |
| listings\_failed | integer, default 0 | Listings that failed parsing or were incomplete |
| duplicates\_found | integer, default 0 | Exact and strong duplicates attached to existing jobs |

All existing columns stay as they are in the frozen schema.

**jobs** (posting fields)

| Column | Type | Notes |
| --- | --- | --- |
| company\_id | integer FK, now nullable | Confidential or ambiguous postings stay unresolved; FK stays RESTRICT. Tool 4 fills it. |
| raw\_company\_name | varchar(255) | The name as printed in the alert; the only company data Tool 1 stores |
| resolution\_status | ResolutionStatus, default UNRESOLVED | RESOLVED, UNRESOLVED, NEEDS\_REVIEW; set to RESOLVED by Tool 4 |
| enrichment\_state | EnrichmentState, default STUB | STUB or ENRICHED |
| remote\_type | RemoteType, default UNKNOWN | ONSITE, HYBRID, REMOTE, UNKNOWN |
| closure\_state | JobClosureState, default OPEN | OPEN, EXPIRED\_UNVERIFIED, CLOSED\_CONFIRMED |
| possible\_duplicate\_of\_job\_id | integer FK, nullable | Fuzzy duplicate flag; SET NULL on delete |
| extracted\_facts | JSONB | Required and preferred skills, seniority, minimum experience text. Written by Tool 2 (EXTRACT\_JOB\_FACTS); listed here because it sits on the shared jobs table. |

jobs.match\_score stays as a cached latest value written by Tool 2; the authoritative scores are in Tool 2's job\_matches table.

**walkin\_drives** (creation only; changes owned by Tool 6): company\_id is nullable and raw\_company\_name and additional\_source\_urls are added, so Tool 1 can create a drive before the company is resolved and attach several portals to one drive.

### Enums used (defined in Tool 0)

RemoteType, EnrichmentState, ResolutionStatus, JobClosureState (values above); WorkItemStatus, WorkItemOutcome and AttentionTier for the work items; ComponentStatus for the breaker; MailboxRole (ALERT\_INBOX) and MailboxStatus (ACTIVE, PAUSED, ERROR) for the connection.

### Work items and vocabulary used

| work\_type | Created when | Attention tier |
| --- | --- | --- |
| POLL\_MAILBOX | A poll is due or the user presses check now | none (cloud light job) |
| QUARANTINED\_EMAIL | Unknown template or an empty extraction twice | NORMAL |
| FAILED\_ITEM | A listing fails after 3 attempts, is incomplete, or a walk-in is ambiguous | LOW |
| FAILED\_ITEM (reconnect mailbox) | The ALERT\_MAILBOX breaker trips | URGENT |

Subject types used: JOB, MAILBOX. Idempotency keys follow the rule in the Tool interface section.

## Open questions and future extensions

**Resolved since the source design**

- Gmail only, or IMAP and Outlook too: mailbox access is IMAP with app passwords, so any provider with IMAP works. Gmail-specific labels use IMAP's X-GM-LABELS extension.
- Storage for failed or unparsed listings and quarantined emails: they are work\_items (QUARANTINED\_EMAIL, FAILED\_ITEM) in the Attention Center.
- Mailbox connection record: table mailbox\_connections, owned by Tool 0, with the password held outside the database.
- Job fields for enrichment state, last-seen time and the possible-duplicate flag: added in schema revision 0002 (see Tool data and schema); last\_seen\_at already existed.
- Deriving pipeline stage per job without a queue table: the work\_items table and the orchestrator's events cover it (see Tool 0).

**Open questions**

- Is fetching a public job detail page at a low rate acceptable for the enrichment step, given each portal's terms? Until confirmed, enrichment stays optional and rate-limited.
- How long should failed-parse snippets be kept (proposed 14 days, against 30 days for other failure evidence)?
- Which IMAP behaviour does the chosen mail provider give for moving mail to Trash and for message ids? Test with the real alert inbox before the build.
- Jev access and pricing must be verified before the template and walk-in classification depends on it; until then the rule-based result or needs review applies.
- Which local LLM handles the extraction fallback? Decided after testing (see Tool 0, LLM routing).
- Which portals carry alert emails in Phase 1A beyond LinkedIn, Naukri and Indeed?

**Future extensions**

- More source adapters: company career pages and other portals, and later opt-in portal logins.
- A forwarding address per user, so the platform never touches the inbox.
- Automatic parser repair when a template changes.
- Mailbox push (IMAP IDLE) in place of polling, if the host allows it.
