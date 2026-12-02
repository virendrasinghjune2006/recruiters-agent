# Tool 0: Platform Core & Orchestrator

Oct 18, 2026 · @Veerindra singh thakur

## Overview and status

This document is the shared foundation of the AI Job Hunting Platform. It holds everything that cuts across the tools: the architecture, the tool contract, the orchestrator, the work queue, the local worker, hosting, scheduling, mailbox and file access, LLM routing, the generic failure and approval model, the settings framework and the full schema revision 0002. Every other tool document refers back to it.

The application is built as independent tools, one at a time. An orchestrator (rule-based now, an LLM later) and later assembly connect them. Each tool is a service with a clear operation contract that three callers can use in the same way: the frontend (REST), an LLM (function calling) and MCP servers.

Status: the tool documents are drafts. The schema review is done (revision 0002 below), hosting is confirmed, mailbox access is decided (IMAP and SMTP) and the browser tool is resolved (Playwright). Open items are listed in Risks and open questions.

### Index of the 8 documents

| Doc | Title | What it covers |
| --- | --- | --- |
| 0 | Tool 0: Platform Core & Orchestrator | This document: shared layer, orchestrator, tool contract, schema |
| 1 | Tool 1: Job Scraping | Job discovery from mail alerts and platform scraping |
| 2 | Tool 2: Qualification & Decision | Scoring, resume pick, apply decision, approval, manual list |
| 3 | Tool 3: Application (Playwright) | Applying through the browser, answer bank, pauses |
| 4 | Tool 4: Company Intelligence | Company record, research, contacts and contact selection; Part B company discovery from Google Maps (to be designed) |
| 5 | Tool 5: Outreach & Messaging | Cold email and WhatsApp, follow-ups, reply tracking, application lifecycle |
| 6 | Tool 6: Walk-ins | Walk-in drives as a separate tool |
| 7 | Tool 7: Telegram Notifications & Reporting | All user notifications, reports, approval prompts, the reply-with-answer flow |

### Deferred on purpose

- Hiring Analysis and the weekly summary (kept out of all tool documents for now).
- Portal-login automation (portals are not logged in to in Phase 1A; later, opt-in).
- The LLM choice for local tasks (decided after testing).
- Tool 4 Part B, company discovery from Google Maps (a placeholder, to discuss later).
- How walk-in information is obtained for Tool 6 (unknown for now).

## Decision log

These decisions cut across tools. Each tool document holds the detail for its own area.

### Architecture

- The application is built as independent tools, one at a time (decision of 2026-10-18). An orchestrator (rule-based now, an LLM later) and later assembly connect them.
- Every tool exposes the same operations to three callers: the frontend (REST), an LLM (function calling) and MCP servers. Adapters are thin and hold no business logic.
- Jobs come from portal alert emails first. The platform does not log in to portals in Phase 1A; portal logins come later, opt-in.
- Each user has two mailboxes: an alert inbox (read over IMAP, then processed mail moved to Trash) and an application mailbox (send over SMTP, read replies over IMAP).
- The cloud does the light work: API, database calls, Telegram, rule-based processing and Jev classification. Heavy work (browser runs, local LLM steps) runs on a local machine the user sets up. It pulls tasks, resumes by itself when it connects, and pauses when the connection drops.
- PostgreSQL holds all business state. Files such as resumes and evidence screenshots live in file storage (Drive or Supabase Storage, to be confirmed).
- Phase 1A is single-user, with the multi-user shape kept: every per-user table carries candidate\_profile\_id.
- Two AI agents with narrow roles share one browser capability (Playwright).

### Mail, calendar and files

- Mailbox access uses IMAP and SMTP with app passwords, not the Gmail API or Google sign-in. Passwords live in the environment or secret storage and never in the database.
- No Calendar API. Interview, assessment and walk-in events are sent as .ics invites by email to the user's own address, only after one-click approval.
- File storage is an open question. Recommendation: Supabase Storage in Phase 1A, Drive as an option.

### Hosting (confirmed)

- Render free web service for the API and Telegram webhook; Supabase Free PostgreSQL (Neon Free as the alternative); cron-job.org calling a tick endpoint every 10 minutes; optional Healthchecks.io; weekly database dump by the local worker.

### AI

- Classification uses Jev, a decision-only model that returns structured decisions with probabilities. Rules and code stay first; code applies the confidence thresholds.
- Local LLM tasks cover extraction, research, form mapping, and drafting. Every AI output is schema-validated and every AI step has a rule-based or template fallback.
- Browser tool: Playwright. The earlier question about a browser tool called "jev" is resolved: Jev is the decision model.

### Safety

- Agents never invent facts; every typed value traces to a stored source.
- An action whose result is unknown is unconfirmed and never retried automatically.
- An expired approval is never treated as consent.
- Replies to recruiters, legal declarations and first messages to founders need the user's approval.
- Externally visible operations (send, submit) are approval-gated by settings, not by the caller.
- Scoring and decisions are code. AI only extracts, drafts and classifies.

### User control and defaults

- Every user preference is a toggle or option in the frontend settings, with defaults. Existing columns hold the settings that fit them; the rest go in user\_settings.
- Both auto modes (applications and outreach) start off.
- Resolved defaults: minimum match score to qualify 70; auto-apply score threshold 80; daily application cap 15; daily outreach cap 10; morning report 09:00 IST; evening summary 19:00 IST. Batches of normal items merge into the reports by default.
- One Attention Center collects everything that needs the user. It is a filtered view of work\_items, and Telegram follows it.

### Product

- Walk-ins are a separate tool. Easy Apply stays manual in Phase 1A, through one page of links.
- Applications are job-based; outreach is paced per company.
- Hiring Analysis and the weekly summary are deferred.

## Architecture

The cloud keeps the platform responsive at all times. The local worker pulls the heavy tasks from the queue, runs them, and posts the results back through the cloud API. The worker never touches the database.

&#91;embedded content: platform architecture · cloud, local worker, mail and files\]

Read the diagram left to right: you and the scheduler reach the cloud API; the cloud and the local worker meet only through the queue (pull); mail and files sit outside both. Every tool runs on this same base.

### Tool map

| Tool | Role | Runs where | Main tables |
| --- | --- | --- | --- |
| Tool 0: Platform Core & Orchestrator | Shared layer, queue, worker protocol, orchestrator, settings | Cloud, with the local worker client | work\_items, worker\_devices, user\_settings, mailbox\_connections, component\_health |
| Tool 1: Job Scraping | Mail alert parsing and platform scraping, deduplication | Cloud (LLM fallback parsing local) | jobs, job\_sources, discovery\_runs |
| Tool 2: Qualification & Decision | Fact extraction, scoring, resume pick, apply decision, approval, manual list | Cloud (fact extraction local) | job\_matches, applications, candidate\_preferences, resumes |
| Tool 3: Application (Playwright) | Form runs through the browser, answer bank, pauses | Local (email applications in the cloud) | agent\_runs, answer\_bank, agent\_actions |
| Tool 4: Company Intelligence | Company resolution, research, contacts, contact selection | Cloud for matching, local for research | companies, company\_sources, contacts |
| Tool 5: Outreach & Messaging | Cold email, WhatsApp links, follow-ups, reply tracking, lifecycle | Cloud (drafting local) | outreach\_messages, applications, application\_events |
| Tool 6: Walk-ins | Walk-in drives, eligibility, reminders | Cloud | walkin\_drives, walkin\_candidate\_status |
| Tool 7: Telegram Notifications & Reporting | Notifications, reports, approval prompts, answer flow | Cloud | report\_snapshots, notification\_log |

## Tool contract and interfaces

Every tool is a service with a fixed operation contract, so the frontend, an LLM and MCP servers can all call the same operations. Each tool document has a `Tool interface` section that follows this contract. Operation lists are marked "proposed, to be refined when this tool is built".

### What an operation is

Each operation has:

- A name in the form `tool.operation`, for example `job_scraping.run_discovery`.
- A JSON-schema input and a JSON-schema output.
- A caller list: frontend, LLM, MCP, orchestrator.
- A mode: sync (the result comes back in the call), or queued (the call returns a work\_item id and the worker completes it).
- An idempotency key rule: how repeated calls with the same input are recognised, so a retry never repeats an effect. Queued operations use the work\_items idempotency\_key.
- A permission note: single-user now; the multi-user shape is kept because every call carries candidate\_profile\_id.
- Error results in the outcome vocabulary: RETRY, NEEDS\_INPUT, NEEDS\_REVIEW, MANUAL, FAILED, UNCONFIRMED.

### Rules

1. One implementation, three adapters. The service layer holds the business logic once. Three thin adapters expose it: REST for the frontend, an MCP server, and LLM function definitions generated from the same schemas.
2. No adapter holds business logic. Adapters only validate against the schema, call the service and map the result.
3. Destructive or externally visible operations (send, submit) are approval-gated by settings, not by the caller. An LLM or the orchestrator cannot skip an approval that the settings require.
4. Tools do not call each other's internals. They use each other's operations, or hand over through work\_items and database state.
5. A tool runs standalone with the other tools absent. Its inputs can be supplied by hand (for example a job entered manually, or a company name typed in).
6. Every operation writes an audit event with its caller and reason.
7. Every tool offers a `summary` operation that returns the counts and items Tool 7 needs for the daily and evening reports. Tool 7 only calls and formats.

### Result envelope

| Field | Meaning |
| --- | --- |
| ok | true when the operation finished its work |
| outcome | Empty on success; otherwise RETRY, NEEDS\_INPUT, NEEDS\_REVIEW, MANUAL, FAILED or UNCONFIRMED |
| work\_item\_id | Set for queued operations and for any operation that raised an Attention item |
| data | The output matching the operation's output schema |
| error | Code and short message when outcome is not empty |

### Events

A tool emits events when its state changes, so the orchestrator can start the next stage. Examples: JOB\_DISCOVERED, JOB\_QUALIFIED, APPLICATION\_SUBMITTED, REPLY\_RECEIVED. An event carries its type, subject type and id, and candidate\_profile\_id. Events are stored as audit records (application\_events where they concern an application, work\_items results elsewhere) and are idempotent: the same change produces one event.

### Tool 0 operations

The core exposes these operations itself (proposed).

| Operation | Purpose | Mode | Callers |
| --- | --- | --- | --- |
| core.enqueue\_work | Create a work\_item with an idempotency key | sync | orchestrator, tools |
| core.claim\_work | Worker claims the next due item and gets a lease | sync | worker |
| core.heartbeat\_work | Renew a lease, save a checkpoint | sync | worker |
| core.complete\_work | Post a result or an outcome | sync | worker |
| core.list\_attention | List open Attention Center items by tier | sync | frontend, LLM, MCP |
| core.resolve\_attention | Resolve an item with a decision | sync | frontend, LLM, MCP |
| core.get\_settings, core.set\_setting | Read and change settings with validation | sync | frontend, LLM, MCP |
| core.set\_pause | Global pause switch and component pause or resume | sync | frontend, LLM, MCP |
| core.tick | Process due schedules, expiry and the watchdog | sync (fast), starts background work | scheduler |
| core.component\_health | Read component states | sync | frontend, LLM, MCP |

## Orchestrator

The orchestrator is a caller of tool operations. It has no business rules of its own: scoring, deciding, sending and so on stay inside the tools. It only decides which operation to call next, and creates work\_items for it.

### Phase 1: rule-based pipeline

The orchestrator is driven by events and by the 10-minute tick. A stage runs when its trigger event is seen (or when the tick finds eligible records), and it creates work\_items through the tool's operation. The idempotency key makes a repeated trigger harmless.

| Stage | Tool | Trigger event | work\_type | Result event |
| --- | --- | --- | --- | --- |
| 1. Scrape | Tool 1: Job Scraping | Tick (poll due) | POLL\_MAILBOX | JOB\_DISCOVERED |
| 2. Extract facts | Tool 2: Qualification & Decision | JOB\_DISCOVERED | EXTRACT\_JOB\_FACTS | JOB\_FACTS\_READY |
| 3. Qualify and decide | Tool 2: Qualification & Decision | JOB\_FACTS\_READY | none (sync) or ATTENTION\_APPROVAL | JOB\_QUALIFIED, APPLICATION\_APPROVED |
| 4. Apply | Tool 3: Application (Playwright) | APPLICATION\_APPROVED | RUN\_APPLICATION | APPLICATION\_SUBMITTED |
| 5. Company intelligence | Tool 4: Company Intelligence | JOB\_QUALIFIED | RESEARCH\_COMPANY | COMPANY\_RESEARCHED, CONTACT\_SELECTED |
| 6. Outreach | Tool 5: Outreach & Messaging | APPLICATION\_SUBMITTED and CONTACT\_SELECTED | DRAFT\_MESSAGE, SEND\_MESSAGE | OUTREACH\_SENT |
| 7. Follow-up | Tool 5: Outreach & Messaging | Tick (silence period over) | DRAFT\_MESSAGE, SEND\_MESSAGE | FOLLOW\_UP\_SENT |
| 8. Replies | Tool 5: Outreach & Messaging | Tick (mailbox poll due) | POLL\_MAILBOX, REFINE\_REPLY\_CLASSIFICATION | REPLY\_RECEIVED |
| 9. Walk-ins | Tool 6: Walk-ins | Tick | WALKIN\_REMINDER | WALKIN\_ALERTED |
| 10. Notify and report | Tool 7: Telegram Notifications & Reporting | Any event with an Attention item; report times | GENERATE\_REPORT | REPORT\_SENT |

Stage names are proposed and may change as tools are built. Stages for a tool that is not built yet are simply skipped.

### Pause and manual override

- The global pause switch (automation\_paused) stops new automated work. The orchestrator creates no new work\_items while it is on. In-flight runs reach a safe checkpoint and stop.
- A paused component (circuit breaker) stops only the stages that depend on it. Other stages keep running.
- The user can override any stage by hand: run an operation from the frontend, skip a job, or mark an application as manually applied (event type MANUAL\_APPLIED or USER\_OVERRIDE).
- The frontend can call any tool operation directly, with or without the orchestrator. A manual call goes through the same approval gates and the same audit trail.
- Daily caps, sending windows and approval rules are enforced inside the tools, so the orchestrator cannot exceed them.

### Later: LLM agent

An LLM agent can replace or sit beside the rule-based pipeline. It calls the same operations through function calling or MCP, with the same schemas, the same approval gates and the same caps. It gets no extra permissions. The rule-based pipeline stays as the fallback when the LLM is unavailable.

## Work queue and pull protocol

All heavy work is represented as work items in one generic queue table in PostgreSQL (work\_items, see Schema revision 0002). The local worker never touches the database; it talks only to the cloud API.

A work item holds: its type, the subject (job, company, application, contact, walk-in, message or mailbox), status, outcome, priority, a run-after time, the claim (worker device and lease expiry), the last heartbeat, attempt count, an idempotency key, the minimum payload needed, a checkpoint, and the result or outcome in the outcome vocabulary.

Task types for the worker: extract job facts (LLM), research a company, run an application, draft an outreach message or reply, refine a reply classification, and back up the database.

### Protocol

1. Register. The user installs the worker and signs it in with a device token. The worker declares what it can do (browser, LLM) and how many tasks it may run at once (1 by default).
2. Claim. The worker asks the API for the next item. The API returns the highest-priority due item that matches the worker's abilities and grants a lease of a few minutes.
3. Heartbeat. While working, the worker renews its lease at a regular interval and may save a checkpoint, such as answers given or the page reached.
4. Complete. The worker posts the result or an outcome (needs input, failed, unconfirmed). The cloud validates and saves it.
5. Release. If the worker goes silent, the lease expires and the watchdog decides what happens next.

### Security

- Each machine has its own revocable device token, stored only as a hash.
- Payloads carry only what the task needs.
- The worker holds no database credentials.
- Any outward action (submit, send) is recorded before it happens.

### Claiming rules

- Order: lower priority number first, then earliest run\_after.
- Only items whose status is PENDING or READY and whose run\_after has passed are claimable.
- Cloud-side work (light jobs) is also stored as work\_items but claimed by the cloud itself, not by a worker.

## Pause, resume and catch-up

When the local machine disconnects, its heartbeats stop and the lease expires (after about 3 minutes). The watchdog then handles each task by how far it got.

| State when the worker stopped | What happens |
| --- | --- |
| Not started, or no outward action taken | Returned to the queue |
| Mid-run with a checkpoint, nothing submitted | Paused as waiting for the worker; resumes from the checkpoint when a worker claims it |
| Submit or send attempted | Marked unconfirmed; never re-queued; the user is asked |

On reconnect the worker claims tasks by priority, and a catch-up governor stops it from flooding anything:

- Daily caps, spacing and sending windows still apply.
- Start checks run again (is the job still open, has the approval expired).
- Stale items, such as expired, closed or rejected ones, are dropped.
- Priority order: time-sensitive items first, then approved applications by score, then research, then background refinements.

Other rules:

- A sleeping machine counts as offline.
- If the machine stays offline for 24 hours (a setting), the user is notified once.
- The user can optionally limit the hours the worker is allowed to run (worker\_devices.active\_hours).
- The global pause switch stops new work; in-flight runs reach a safe checkpoint and stop (proposed; see open questions).

## What runs where

Time-sensitive features stay in the cloud, so they keep working when the local machine is off. Jev classification runs in the cloud. Local LLM tasks run on the user's machine. Email applications and approved sends run in the cloud over SMTP.

| Task | Tool | Where | When the worker is offline |
| --- | --- | --- | --- |
| Mailbox polling, alert parsing, deduplication, prefilter | Tool 1 | Cloud | Runs as normal |
| Agency or employer and company type classification (Jev) | Tool 1, Tool 4 | Cloud | Runs as normal |
| Job fact extraction (LLM) | Tool 2 | Local | Queued; jobs still appear from rule-based data |
| Qualification scoring | Tool 2 | Cloud | Runs once facts exist |
| Application decisions, approvals, manual apply list | Tool 2 | Cloud | Runs as normal |
| Application form runs (Playwright) | Tool 3 | Local | Queued; resumes from checkpoint |
| Email applications and approved sends | Tool 3, Tool 5 | Cloud | Run as normal using approved or plain-template text |
| Company resolution (matching) | Tool 4 | Cloud | Runs as normal |
| Company research | Tool 4 | Local | Queued |
| Message drafting (LLM) | Tool 5 | Local | Queued; a plain template is offered meanwhile |
| Reply detection and rule-based classification, Jev classification | Tool 5 | Cloud | Interview and offer alerts still arrive |
| LLM refinement of reply classification | Tool 5 | Local | Queued |
| Walk-in detection (Jev), processing and reminders | Tool 6 | Cloud | Runs as normal |
| Attention Center, Telegram, reports | Tool 7 | Cloud | Runs as normal |
| Database backup (weekly dump) | Tool 0 | Local | Waits |

## Hosting

The stack is confirmed. Free tiers change often; the facts below come from searches on 15 October 2026 and must be re-checked before building.

| Component | Choice | Why | The catch |
| --- | --- | --- | --- |
| API and Telegram webhook | Render free web service | 750 free instance hours a month covers one service running all month | Sleeps after 15 minutes without traffic and takes about a minute to wake; sources differ on whether a card is required |
| Database | Supabase Free PostgreSQL | 500 MB on an always-on shared instance; pauses only after about a week with no activity, which regular polling prevents | 500 MB cap; no automatic backups; two free projects |
| Database alternative | Neon Free | 1 GB per project (changed on 1 October 2026; older pages still say 0.5 GB); compute sleeps after 5 minutes idle | 100 compute-hours per project a month, so frequent polling could use it up |
| Scheduler | cron-job.org | Free, unlimited jobs, as often as once a minute | 30-second request limit; only the last 50 runs are kept per job |
| Missed-run monitor (optional) | Healthchecks.io free | 20 monitored jobs | Alerts only; it does not run anything |
| Files and evidence | Drive or Supabase Storage (to be confirmed) | Keeps database size down; Supabase Storage has 1 GB free in the same project | Drive needs Google sign-in; see Mailbox and file access |
| Backups | Weekly database dump by the local worker | Supabase's free plan has no automatic backups | Needs the worker to be online |

Notes:

- If Supabase's connection pooler in transaction mode is used with asyncpg, prepared-statement caching must be disabled.
- Migrations run with `alembic upgrade head` from the local machine against the database; nothing migrates automatically at startup.
- Not recommended: Fly.io (no free tier for new users), Koyeb (one free service with 0.1 vCPU and 512 MB, sleeps after an hour, and needs a card with a hold since February 2026), Render's free PostgreSQL (expires 30 days after creation) and Railway (one-time trial credit only).
- Size estimate (to check against revision 0002): with 50 to 60 jobs a day and no raw email bodies stored, the database should grow slowly enough for a 500 MB plan to last a good while.

### Sources

- Render: platforms with a real free tier
- State of free hosting 2026
- Koyeb free tier details
- Neon free plan FAQ
- Supabase and Neon free plans compared
- Free cron services in 2026

## Scheduling and wake-ups

A free host can sleep, so the schedule lives in data and one external timer drives it.

- One timer: cron-job.org calls the cloud's tick endpoint every 10 minutes, protected by a secret.
- The tick only starts work. It checks what is due (mailbox polls, reminders, status changes, reports, expiry, the watchdog, retention) from the schedule data and the work queue, then runs it in the background. It answers within the scheduler's 30-second limit.
- Keeping the service awake: the regular pings count as traffic, and a service running all month uses about 744 of the 750 free hours in a 31-day month. Check the host's terms on keep-alive pings before relying on this.
- Precision: things fire at the first tick after their set time, so up to 10 minutes late. Two-hour interview reminders and the daily report tolerate that. Mailbox polls follow the same rule.
- Telegram and UI requests wake the service by themselves.
- Schedules are data, not many cron entries, so changing a setting changes timing without touching the scheduler.
- Missed ticks: an optional monitor (Healthchecks.io) alerts when no tick has arrived for about 30 minutes. The next tick catches up; reports follow the lateness limit set in Tool 7.
- Backup trigger (optional): a scheduled GitHub Actions workflow can act as a second timer, though it runs at best every 5 minutes and can be delayed or disabled on inactive repositories. The weekly database dump is normally done by the local worker.

## Mailbox and file access

### Mail over IMAP and SMTP

Mailbox access uses IMAP and SMTP with app passwords, not the Gmail API or Google sign-in. App passwords need 2-Step Verification on the Google account.

- Secrets: passwords live in the environment or secret storage and never in the database. The table mailbox\_connections stores only non-secret metadata, including secret\_ref, which is the name of the secret.
- Alert inbox (Tool 1): read over IMAP; processed mail is moved to Trash over IMAP. Gmail labels, where used, go through IMAP's Gmail extension (X-GM-LABELS).
- Application mailbox (Tool 3 for email applications, Tool 5 for outreach and replies): sends through SMTP, reads replies over IMAP, and threads messages with the headers In-Reply-To, References and Message-ID.
- mailbox\_connections is shared. Tool 0 owns the table. Tool 1 uses the ALERT\_INBOX role and Tool 5 the APPLICATION\_MAILBOX role.
- Failure: a failed or revoked app password trips the circuit breaker for that mailbox and raises an urgent "reconnect mailbox" Attention item.
- Send ceiling: the application mailbox has a total daily send ceiling (30 by default); replies and approved applications go first.

### Calendar invites

There is no Calendar API. Interview, assessment and walk-in events are sent as .ics calendar-invite attachments by email from the application mailbox to the user's own address, only after the user's one-click approval. A rescheduled item sends an updated invite with the same UID.

### File storage (open question)

The user's stated preference is Google Drive for files such as resumes and evidence screenshots. Notes:

- Drive needs Google sign-in (OAuth). While a Google project's consent screen is in Testing status, refresh tokens expire after 7 days; In production status avoids that.
- An alternative that needs no Google sign-in is Supabase Storage (1 GB free, in the same project as the database).
- Resumes must be reachable by the cloud (it sends email applications), so they cannot live only on the local machine.
- Recommendation: use Supabase Storage in Phase 1A and keep Drive as an option. The documents say "file storage (Drive or Supabase Storage, to be confirmed)".
- The schema supports both: resumes.storage\_provider and resumes.external\_file\_id, with file\_path kept.
- Evidence retention (30 days by default) deletes files through whichever storage is chosen.

## LLM routing

Two kinds of model do two kinds of work. Rules and code come first for both.

### Jev (classification, cloud)

Jev is a decision-only model from TypeSafe. It returns structured decisions (yes or no, a category, a score) with probabilities as JSON. It generates no prose and does no reasoning. It is reachable through TypeSafe's waitlist, Vercel's AI Gateway and OpenRouter, and may run in the cloud. Access and pricing must be verified before depending on it.

- Code applies the confidence thresholds. Low confidence means "needs review".
- Jev tasks: reply classification (Tool 5), agency versus employer and company type (Tool 4), walk-in detection (Tool 6), email template and job category classification (Tool 1), contact type (Tool 4), and similar bounded choices.
- Fallback when Jev is unavailable: the rule-based result, or needs review.

### Local LLM (generation and reasoning, local machine)

Scheduled on the user's local machine through the work queue. Tasks: job fact extraction (Tool 2), company research (Tool 4), form mapping and answer reformatting (Tool 3), outreach and reply drafting (Tool 5), and any task that needs generated text or reasoning. Which model to use is decided after testing.

### Offline behaviour

| Task | Where | When the worker or Jev is unavailable |
| --- | --- | --- |
| Job fact extraction | Local queue | Jobs wait with prefilter-only status; they still appear in the list |
| Walk-in field extraction | Local queue | Rule-based dates and venues are used; unclear ones go to review |
| Company research | Local queue | Waits |
| Form mapping and answer reformatting | Local queue | Waits |
| Outreach and reply drafting | Local queue | A plain template is offered instead |
| Reply classification | Rules and Jev in the cloud first; local LLM refinement | Rules still raise interview and offer alerts |
| Alert-email parsing fallback | Local queue | The email is quarantined for review |

### Guardrails

- Every AI output is schema-validated and code checks it before use.
- Nothing is invented; every value traces to a stored source.
- Every AI step has a rule-based or template fallback.
- Testing plan (later): compare candidate local models on a sample set per task (extraction accuracy, form-mapping errors, speed on typical hardware), then choose per task. A small cloud API budget for time-critical tasks stays an open option.
- Component health tracks LLM\_PROVIDER and JEV, so a failing model trips a circuit breaker.

## Failure, recovery and approval model

This section unifies how every tool fails, recovers and asks for approval, so the system behaves the same everywhere and the user has one place to look. It defines the generic rules. Each tool document owns its own failure cases, retries and special cases and maps them to these outcomes. How items reach the user (delivery, quiet hours, reminders, dedupe) is owned by Tool 7.

It does not invent failure rules for individual tools, fix problems itself beyond the safe retries here, or ever treat an expired approval as consent.

### Outcome vocabulary

Every failure ends in exactly one outcome.

| Outcome | Meaning | Example |
| --- | --- | --- |
| RETRY | Transient problem; the system tries again with backoff | Mailbox timeout |
| NEEDS\_INPUT | Work pauses until the user answers | Unknown form question |
| NEEDS\_REVIEW | Work continues or waits, and an item is flagged for the user | Ambiguous company, uncertain reply |
| MANUAL | Handed to the user as a task | Portal Easy Apply link |
| FAILED | Terminal; recorded with its reason and shown in the failed table | Unsupported form |
| UNCONFIRMED | An outward action may or may not have happened; never retried automatically | Submit clicked, no confirmation found |

### Safety rule for outward actions (UNCONFIRMED rule)

Anything with an outside effect, such as submitting an application, sending a message or sending a calendar invite, is never retried automatically when its result is unknown.

- The attempt is recorded before the action.
- If the outcome cannot be confirmed, the item becomes UNCONFIRMED.
- Only the user decides whether to try again.

### Retries and leases

- A work item has attempt\_count and max\_attempts (3 by default). RETRY outcomes use backoff by moving run\_after forward.
- A claim is a lease. A missing heartbeat expires the lease and the watchdog acts.
- Retry counts and breaker state changes are recorded, so repeated runs cannot reset them by accident.

### Stuck-work watchdog

- Each run and each claimed task sends a heartbeat. A missing heartbeat expires the claim.
- If no outward action had started, the work is re-queued.
- If a "submit attempted" or "send attempted" record exists, the item becomes UNCONFIRMED and is never re-queued.
- If the local machine stays offline for 24 hours (a setting), the user is notified once.
- Watchdog actions are safe to repeat. The sweep runs on the tick (WATCHDOG\_SWEEP).

### Circuit breakers and auto-pause

When a component keeps failing, the system stops hammering it.

- Components covered (table component\_health): ALERT\_MAILBOX, APPLICATION\_MAILBOX, RESEARCH\_WORKER, TELEGRAM, STORAGE, LLM\_PROVIDER, JEV, and each portal or form type.
- Trigger: 3 consecutive failures by default (a setting). Bounce spikes and repeated captchas also trip a breaker.
- Effect: the component pauses and the user is notified once. It stays paused until the user resumes it; it does not retry on its own after a cooldown.
- Isolation: other components keep running.
- Global pause switch (automation\_paused): stops all new automated work. In-flight runs reach a safe checkpoint and stop.

### Urgency tiers

Every Attention item has an attention\_tier. Delivery rules per tier are owned by Tool 7.

| Tier | What belongs here |
| --- | --- |
| URGENT | Time-bound or high-impact items: interview invites, assessments, offers, walk-ins inside the urgency window, items expiring within 24 hours, a disconnected mailbox |
| BLOCKING | A live run waiting for the user: application pauses and questions |
| NORMAL | Approvals, reviews, unmatched replies, manual items |
| LOW | Failures with no deadline |

### The Attention Center

One page holds everything that needs the user, instead of separate lists in each tool. It is a filtered view of work\_items: rows where requires\_user is true and resolved\_at is null.

- Contents (work\_types): ATTENTION\_APPROVAL, ATTENTION\_REVIEW, ATTENTION\_QUESTION, UNMATCHED\_REPLY, QUARANTINED\_EMAIL, MANUAL\_APPLY, WHATSAPP\_TO\_SEND, FAILED\_ITEM, plus paused runs and unconfirmed actions.
- Each item shows its category, source tool, urgency, creation time, expiry, a link to the underlying record, and one-click actions.
- Telegram follows the Attention Center: notifications are generated from its items, so nothing is notified twice. An item leaves the page when resolved; its history stays in the audit trail.
- Idempotency: each item has a key (source tool, record and reason), so the same problem produces one item, not many.

### Approval model

Every approval follows the same pattern.

- Card: what is proposed, why, and the evidence behind it.
- Actions: approve, reject, edit or change, each one click.
- Reminders: according to the item's tier.
- Expiry: 7 days by default (a setting, work\_items.expires\_at). An expired item is marked not pursued or skipped; it is never approved automatically.
- Audit: the decision, who made it, when, and any edits are recorded.
- Auto modes (applications and outreach) only skip the card when their conditions are met, and never for items that always need approval, such as founders and medium-confidence contacts when required.
- Approval gates belong to the operation, not the caller (see Tool contract).

### Retention

- Failed items and their evidence (screenshots, raw snippets, failed parse details) are kept for 30 days by default, then cleared (a setting).
- The audit trail of events is not cleared. Only bulky evidence and raw failure details expire.
- Evidence in file storage is deleted through the storage connection when it expires.

### Decision points: code vs AI

Everything here is deterministic code: outcome assignment, tiering, breakers, the watchdog and expiry. AI is not used to decide how failures are handled.

### Idempotency and audit

- Watchdog actions are safe to repeat.
- Every outcome, approval, expiry and breaker change is an event with its reason and actor.
- Each tool's own failure catalog (situation to outcome) lives in that tool's document.

## Conflicts resolved

Cross-tool conflicts found while writing the designs, and how each is resolved.

| # | Conflict | Resolution | Owner |
| --- | --- | --- | --- |
| 1 | Quiet hours versus applications waiting for the user | A Blocking tier: notify immediately by day, hold during quiet hours with the run checkpointed | Tool 7, Tool 3 |
| 2 | Batch messages (09:00, 18:00) overlap the reports | A user setting: merge batches into the morning and evening reports (two messages a day, the default) or send separate batches at 09:00 and 18:00 | Tool 7 |
| 3 | Applications, outreach, follow-ups and replies all send from one mailbox | A total daily send ceiling for the application mailbox (30 by default, adjustable) on top of the per-type caps; replies and approved applications go first | Tool 5, Tool 3 |
| 4 | Reply matching needs a reference token that the application email lacked | Tool 3's email template carries the reference token (applications.reference\_token) | Tool 3, Tool 5 |
| 5 | Telegram privacy rules were scattered over several designs | One policy: salary, demographic, legal and document content go through the secure link, not the chat; the user can change this | Tool 7 |
| 6 | "Silence" for follow-ups was not defined | Measured from the last outward message (applications.last\_outward\_at) | Tool 5 |
| 7 | Mailbox poll intervals are not multiples of the 10-minute tick | Each poll runs at the first tick after it is due | Tool 0 |
| 8 | Alert inbox and application mailbox access | IMAP and SMTP with app passwords; no Gmail API | Tool 0 |
| 9 | Calendar events needed a Calendar API | .ics invites by email, after one-click approval | Tool 5, Tool 0 |
| 10 | Auto-apply threshold proposed as 85 versus schema default 80 | 80 (schema default wins) | Tool 2 |
| 11 | Daily application cap proposed as 15 versus schema default 10 | 15 (user decision); schema default changes to 15 | Tool 2 |
| 12 | Morning report time 08:30 versus schema default 09:00 | 09:00 IST | Tool 7 |
| 13 | "All LLM work runs locally" versus time-critical classification | Jev classification in the cloud; generation and reasoning on the local machine | Tool 0 |

## Settings framework and master catalog

The user's rule: every "user preference" is a toggle or option in the frontend settings, with defaults. Existing columns in automation\_settings, notification\_settings and candidate\_preferences hold the settings that fit them. Everything else goes in user\_settings (key and JSONB value, one row per candidate and key). Defaults live in a defaults file and values are validated in code. Each tool document lists its own settings in a table; this catalog collects them with area labels that use tool names. Defaults are starting values to tune on real use.

### Where a setting lives

| Place | Used for |
| --- | --- |
| candidate\_preferences | Minimum match score (70), commute distance, experience tolerance, salary mode, excluded words and companies |
| automation\_settings | Auto-apply and auto-outreach switches, auto-apply score threshold (80), daily application cap (15), daily outreach cap (10), application mode, global pause |
| notification\_settings | Telegram and alert toggles, morning report time (09:00) |
| user\_settings | Everything else in the catalog below |

### Catalog

| Area | Setting | Default |
| --- | --- | --- |
| Tool 1: Job Scraping | Alert inbox poll interval | 30 minutes |
| Tool 1: Job Scraping | Onboarding backfill | 7 days |
| Tool 1: Job Scraping | Retries before an item is marked failed | 3 |
| Tool 1: Job Scraping | Days unseen before a job is marked expired | 30 |
| Tool 1: Job Scraping | Silent alert source warning | 48 hours |
| Tool 4: Company Intelligence | Contact re-verification age | 90 days |
| Tool 4: Company Intelligence | Medium-confidence contacts | Require approval |
| Tool 4: Company Intelligence | Research budget per company | 10 minutes, 25 pages |
| Tool 4: Company Intelligence | Retry cooldown after no result | 30 days |
| Tool 2: Qualification & Decision | Minimum match score | 70 |
| Tool 2: Qualification & Decision | Experience tolerance | 6 months |
| Tool 2: Qualification & Decision | Salary mode | Soft |
| Tool 2: Qualification & Decision | Review band below the minimum score | 10 points |
| Tool 2: Qualification & Decision | Excluded role words and companies | Empty |
| Tool 2: Qualification & Decision | Auto-apply | Off |
| Tool 2: Qualification & Decision | Auto-apply score threshold | 80 |
| Tool 2: Qualification & Decision | Daily application cap | 15 |
| Tool 2: Qualification & Decision | Approval expiry | 7 days |
| Tool 3: Application (Playwright) | Run budget | 15 minutes, 60 actions |
| Tool 3: Application (Playwright) | Reminders for pauses and unconfirmed actions | 24 and 72 hours |
| Tool 3: Application (Playwright) | Applications reviewed before a form type runs unattended | 5 |
| Tool 3: Application (Playwright) | Telegram answers allowed for sensitive categories | No, secure link only |
| Tool 4: Company Intelligence | Contact mode | Primary only |
| Tool 4: Company Intelligence | Maximum contacts when several are allowed | 2 |
| Tool 4: Company Intelligence | Wait before contacting alternates | 5 days |
| Tool 4: Company Intelligence | Company outreach cooldown | 14 days |
| Tool 4: Company Intelligence | Approval for the first message to a founder | On |
| Tool 5: Outreach & Messaging | Approval mode | Approve each |
| Tool 5: Outreach & Messaging | Approvals before auto mode is offered | 10 |
| Tool 5: Outreach & Messaging | Daily email outreach cap | 10 |
| Tool 5: Outreach & Messaging | Daily WhatsApp cap | 5 |
| Tool 5: Outreach & Messaging | Warm-up for a new mailbox | 7 days at 3 a day |
| Tool 5: Outreach & Messaging | Per-company-domain daily cap | 1 |
| Tool 5: Outreach & Messaging | Spacing between sends | 5 to 15 minutes, randomized |
| Tool 5: Outreach & Messaging | Sending window | 10:00 to 18:00 IST, weekdays |
| Tool 5: Outreach & Messaging | Delay after an application | 1 day (at least 2 to the same address) |
| Tool 5: Outreach & Messaging | WhatsApp enabled | On |
| Tool 5: Outreach & Messaging | Resume in messages | Attach |
| Tool 5: Outreach & Messaging | Bounces before automatic pause | 3 in a day |
| Tool 5: Outreach & Messaging | Total daily send ceiling, application mailbox | 30 |
| Tool 5: Outreach & Messaging | Application mailbox poll interval | 15 minutes |
| Tool 5: Outreach & Messaging | First follow-up after silence | 7 days |
| Tool 5: Outreach & Messaging | Maximum follow-ups | 2 |
| Tool 5: Outreach & Messaging | Gap between follow-ups | 7 days |
| Tool 5: Outreach & Messaging | Days before marking no response | 30 |
| Tool 5: Outreach & Messaging | Interview reminders | Day before and 2 hours before |
| Tool 5: Outreach & Messaging | Assessment reminder | 1 day before the deadline |
| Tool 5: Outreach & Messaging | Calendar invites (.ics) | On, with one-click approval |
| Tool 6: Walk-ins | Reachability mode | Preferred cities |
| Tool 6: Walk-ins | Distance from home city | 50 km (candidate\_preferences.maximum\_commute\_km) |
| Tool 6: Walk-ins | Role filter | Target roles |
| Tool 6: Walk-ins | Urgency window | 3 days |
| Tool 6: Walk-ins | Reminder times | Evening before and morning of |
| Tool 6: Walk-ins | Re-check source before the drive | On |
| Tool 6: Walk-ins | Next-morning attended or skipped prompt | On |
| Tool 7: Telegram Notifications & Reporting | Quiet hours | 22:00 to 08:00 IST |
| Tool 7: Telegram Notifications & Reporting | Merge batches into the reports | On |
| Tool 7: Telegram Notifications & Reporting | Batch times when sent separately | 09:00 and 18:00 |
| Tool 7: Telegram Notifications & Reporting | Morning report time | 09:00 IST |
| Tool 7: Telegram Notifications & Reporting | Evening summary | On, 19:00 IST |
| Tool 7: Telegram Notifications & Reporting | Sections on or off | All on |
| Tool 7: Telegram Notifications & Reporting | Top jobs shown | 10 |
| Tool 7: Telegram Notifications & Reporting | Quiet-day one-line message | On |
| Tool 7: Telegram Notifications & Reporting | Report retention | 90 days |
| Tool 7: Telegram Notifications & Reporting | Latest a missed report is still generated | 6 hours late |
| Tool 0: Platform Core | Failures before a breaker pauses a component | 3 |
| Tool 0: Platform Core | Evidence retention | 30 days |
| Tool 0: Platform Core | Hours offline before the local machine alert | 24 |
| Tool 0: Platform Core | Global pause switch (automation\_paused) | Off |
| Tool 0: Platform Core | Worker tasks run at once | 1 |
| Tool 0: Platform Core | Worker allowed running hours | Always |
| Tool 0: Platform Core | Tick interval | 10 minutes |

The tool documents may add keys that are not yet listed here; each addition is recorded in the tool's own settings table and copied into this catalog when the tool is built.

## Schema revision 0002

This is the one reviewed revision against the frozen schema (AI\_Job\_Hunting\_Current\_Schema.md). It ships as one Alembic revision, `0002_workflow_revision`. Each tool document lists the tables it owns or uses; this section is the complete copy.

### Principles kept from the frozen schema

- PostgreSQL; SQLAlchemy 2.x with asyncpg; integer identity primary keys; TIMESTAMPTZ in UTC.
- Native PostgreSQL enums for controlled sets; NUMERIC for business numbers; JSONB only for flexible data.
- PostgreSQL is the integrity authority. No hard-delete workflows; no generic soft delete.
- External IDs are kept separate from internal keys.
- Authentication models exist but enforcement is deferred.
- Secrets belong in the environment or secret storage, never in tables.
- Deduplication stays service-layer logic.
- Changes ship as one reviewed Alembic revision `0002_workflow_revision`: autogenerate is allowed, manual review is required, and there is no auto-migrate at startup. Deployment runs `alembic upgrade head`, which on a free host is run from the local machine against the database.
- New enum values are added with `ALTER TYPE ... ADD VALUE IF NOT EXISTS` in an autocommit block.

### Already covered by the frozen schema (no change)

- applications UNIQUE(candidate\_profile\_id, job\_id): job-based duplicate prevention.
- STAFFING\_AGENCY and STARTUP company types; company\_sources.raw\_name as aliases.
- contacts: confidence, source, source\_url, first and last seen, is\_verified.
- job\_sources UNIQUE(platform, external\_job\_id) and is\_active; jobs.last\_seen\_at and is\_active; jobs experience\_min and experience\_max, salary\_min and salary\_max.
- application\_events (event\_type VARCHAR, metadata JSONB) as the immutable history; agent\_actions vocabulary.
- candidate\_preferences.minimum\_match\_score (qualify threshold, default 70) and maximum\_commute\_km.
- automation\_settings: minimum\_apply\_match\_score (auto-apply threshold), maximum\_daily\_applications, maximum\_daily\_outreach, auto\_apply\_enabled, auto\_outreach\_enabled, application\_mode.
- notification\_settings: Telegram and alert toggles, daily\_report\_time.
- resumes.target\_category and is\_default; the ApplicationMethod and ApplicationMode enums (portal-native manual is JOB\_PLATFORM plus MANUAL).
- Chat tables, users and tokens: unaffected.

### New tables (11)

#### work\_items

The generic queue, schedule, pause and checkpoint store, and the Attention Center.

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK, nullable for global tasks, RESTRICT |
| work\_type | VARCHAR(60) NOT NULL. Vocabulary: EXTRACT\_JOB\_FACTS, RESEARCH\_COMPANY, RUN\_APPLICATION, DRAFT\_MESSAGE, SEND\_MESSAGE, REFINE\_REPLY\_CLASSIFICATION, POLL\_MAILBOX, GENERATE\_REPORT, WALKIN\_REMINDER, WATCHDOG\_SWEEP, BACKUP\_DATABASE; attention types ATTENTION\_APPROVAL, ATTENTION\_REVIEW, ATTENTION\_QUESTION, UNMATCHED\_REPLY, QUARANTINED\_EMAIL, MANUAL\_APPLY, WHATSAPP\_TO\_SEND, FAILED\_ITEM |
| subject\_type | VARCHAR(40), nullable: JOB, COMPANY, APPLICATION, CONTACT, WALKIN, MESSAGE, MAILBOX |
| subject\_id | INTEGER, nullable |
| status | WorkItemStatus NOT NULL |
| outcome | WorkItemOutcome, NULL |
| priority | SMALLINT NOT NULL default 100 (lower runs first) |
| run\_after | TIMESTAMPTZ NOT NULL default now() |
| expires\_at | TIMESTAMPTZ, nullable |
| claimed\_by\_device\_id | FK to worker\_devices, SET NULL |
| lease\_expires\_at | TIMESTAMPTZ |
| last\_heartbeat\_at | TIMESTAMPTZ |
| attempt\_count | INTEGER default 0 |
| max\_attempts | INTEGER default 3 |
| idempotency\_key | VARCHAR(200) NOT NULL UNIQUE |
| requires\_user | BOOLEAN default false |
| attention\_tier | AttentionTier, NULL |
| resolved\_at | TIMESTAMPTZ |
| resolution | VARCHAR(50) |
| payload | JSONB: the minimum data the task needs |
| checkpoint | JSONB |
| result | JSONB |
| error\_code | VARCHAR(100) |
| error\_message | TEXT |
| created\_at, updated\_at, completed\_at | TIMESTAMPTZ |

Constraints: attempt\_count >= 0; max\_attempts >= 1; requires\_user implies attention\_tier NOT NULL.

Indexes: partial (status, run\_after, priority) WHERE status IN (PENDING, READY) for claiming; partial (requires\_user, resolved\_at) for the Attention Center; (subject\_type, subject\_id); partial (lease\_expires\_at) WHERE status IN (CLAIMED, RUNNING); (candidate\_profile\_id).

#### worker\_devices

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| name | VARCHAR(100) |
| token\_hash | TEXT UNIQUE (the device token is stored only as a hash) |
| capabilities | JSONB (browser, llm) |
| max\_concurrency | SMALLINT default 1 |
| active\_hours | JSONB, NULL |
| last\_seen\_at | TIMESTAMPTZ |
| created\_at | TIMESTAMPTZ |
| revoked\_at | TIMESTAMPTZ |

#### job\_matches (owned by Tool 2)

One row per candidate, job, stage and inputs version. Matching is per candidate, which is why it cannot live only on the shared jobs table. jobs.match\_score stays as a cached latest value; job\_matches is authoritative.

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| job\_id | FK |
| stage | MatchStage (PREFILTER, FULL) |
| decision | MatchDecision (PASS, FAIL, UNSURE, QUALIFIED, REVIEW, REJECTED) |
| score | NUMERIC(5,2), NULL (0 to 100) |
| breakdown | JSONB |
| reasons | JSONB |
| rules\_version | VARCHAR(30) |
| inputs\_hash | VARCHAR(64) |
| selected\_resume\_id | FK, NULL (SET NULL) |
| created\_at | TIMESTAMPTZ |

UNIQUE(candidate\_profile\_id, job\_id, stage, inputs\_hash).

#### walkin\_candidate\_status (owned by Tool 6)

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| walkin\_drive\_id | FK |
| eligibility | EligibilityResult (ELIGIBLE, MAYBE, NOT\_ELIGIBLE) |
| reasons | JSONB |
| user\_status | WalkinUserStatus (NONE, REGISTERED, ATTENDED, SKIPPED) |
| notes | TEXT |
| alerted\_at | TIMESTAMPTZ |
| created\_at, updated\_at | TIMESTAMPTZ |

UNIQUE(candidate\_profile\_id, walkin\_drive\_id).

#### outreach\_messages (owned by Tool 5)

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| application\_id | FK, NULL |
| contact\_id | FK |
| channel | OutreachChannel (EMAIL, WHATSAPP) |
| purpose | OutreachPurpose (OUTREACH, FOLLOW\_UP, REPLY) |
| cycle | SMALLINT default 1 |
| subject | VARCHAR(255) |
| draft\_text | TEXT |
| final\_text | TEXT |
| status | OutreachStatus (DRAFTED, AWAITING\_APPROVAL, SCHEDULED, SENT, FAILED, UNCONFIRMED, REPLIED, BOUNCED, OPTED\_OUT, SKIPPED) |
| approved\_at | TIMESTAMPTZ |
| scheduled\_for | TIMESTAMPTZ |
| sent\_at | TIMESTAMPTZ |
| sent\_by\_user | BOOLEAN default false (WhatsApp one-tap) |
| message\_id\_header | VARCHAR(255) |
| reference\_token | VARCHAR(32) |
| created\_at, updated\_at | TIMESTAMPTZ |

UNIQUE(application\_id, contact\_id, channel, purpose, cycle), partial where application\_id is not null.

#### answer\_bank (owned by Tool 3)

Job-specific answers are stored on the application's work item or event, not here.

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| question\_text | TEXT |
| normalized\_question | TEXT |
| answer\_text | TEXT |
| category | AnswerCategory (ROUTINE, ANSWER\_BANK, LEGAL\_CONSENT, DEMOGRAPHIC, FREE\_TEXT, OTHER) |
| reusable | BOOLEAN default true |
| standing\_consent | BOOLEAN default false (legal and consent statements are reused only when true) |
| source\_application\_id | FK, NULL |
| created\_at, updated\_at | TIMESTAMPTZ |

#### mailbox\_connections (shared; defined here)

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| role | MailboxRole (ALERT\_INBOX, APPLICATION\_MAILBOX) |
| provider | VARCHAR(50) |
| email\_address | VARCHAR(320) |
| imap\_host, imap\_port, smtp\_host, smtp\_port | Connection metadata |
| secret\_ref | VARCHAR(100): the NAME of the secret in environment or secret storage, never the secret |
| status | MailboxStatus (ACTIVE, PAUSED, ERROR) |
| sender\_allowlist | JSONB (alert inbox) |
| last\_uid | BIGINT or cursor |
| last\_polled\_at | TIMESTAMPTZ |
| created\_at, updated\_at | TIMESTAMPTZ |

UNIQUE(candidate\_profile\_id, role).

#### user\_settings

Holds every setting that has no column elsewhere (the master catalog). Defaults live in a defaults file and values are validated in code.

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| key | VARCHAR(100) |
| value | JSONB |
| updated\_at | TIMESTAMPTZ |

UNIQUE(candidate\_profile\_id, key).

#### report\_snapshots (owned by Tool 7)

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| report\_date | DATE |
| report\_type | ReportType (MORNING, EVENING) |
| version | SMALLINT default 1 |
| generated\_at | TIMESTAMPTZ |
| content | JSONB |

UNIQUE(candidate\_profile\_id, report\_date, report\_type, version).

#### notification\_log (owned by Tool 7)

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK |
| channel | VARCHAR(30) |
| dedupe\_key | VARCHAR(200) UNIQUE |
| work\_item\_id | FK, NULL (SET NULL) |
| status | VARCHAR(30) |
| sent\_at | TIMESTAMPTZ |

#### component\_health

| Column | Type and rule |
| --- | --- |
| id | Identity primary key |
| candidate\_profile\_id | FK, NULL (global components) |
| component | VARCHAR(60): ALERT\_MAILBOX, APPLICATION\_MAILBOX, RESEARCH\_WORKER, TELEGRAM, STORAGE, LLM\_PROVIDER, JEV, each portal or form type |
| status | ComponentStatus (ACTIVE, PAUSED) |
| consecutive\_failures | INTEGER default 0 |
| paused\_at | TIMESTAMPTZ |
| paused\_reason | TEXT |
| resumed\_at | TIMESTAMPTZ |

UNIQUE(candidate\_profile\_id, component).

### New enums

| Enum | Values |
| --- | --- |
| WorkItemStatus | PENDING, READY, CLAIMED, RUNNING, PAUSED, WAITING\_FOR\_USER, WAITING\_FOR\_WORKER, COMPLETED, FAILED, UNCONFIRMED, CANCELLED, EXPIRED |
| WorkItemOutcome | RETRY, NEEDS\_INPUT, NEEDS\_REVIEW, MANUAL, FAILED, UNCONFIRMED |
| AttentionTier | URGENT, BLOCKING, NORMAL, LOW |
| MatchStage | PREFILTER, FULL |
| MatchDecision | PASS, FAIL, UNSURE, QUALIFIED, REVIEW, REJECTED |
| EligibilityResult | ELIGIBLE, MAYBE, NOT\_ELIGIBLE |
| WalkinUserStatus | NONE, REGISTERED, ATTENDED, SKIPPED |
| OutreachChannel | EMAIL, WHATSAPP |
| OutreachPurpose | OUTREACH, FOLLOW\_UP, REPLY |
| OutreachStatus | DRAFTED, AWAITING\_APPROVAL, SCHEDULED, SENT, FAILED, UNCONFIRMED, REPLIED, BOUNCED, OPTED\_OUT, SKIPPED |
| AnswerCategory | ROUTINE, ANSWER\_BANK, LEGAL\_CONSENT, DEMOGRAPHIC, FREE\_TEXT, OTHER |
| MailboxRole | ALERT\_INBOX, APPLICATION\_MAILBOX |
| MailboxStatus | ACTIVE, PAUSED, ERROR |
| ReportType | MORNING, EVENING |
| ComponentStatus | ACTIVE, PAUSED |
| RemoteType | ONSITE, HYBRID, REMOTE, UNKNOWN |
| EnrichmentState | STUB, ENRICHED |
| ResolutionStatus | RESOLVED, UNRESOLVED, NEEDS\_REVIEW |
| JobClosureState | OPEN, EXPIRED\_UNVERIFIED, CLOSED\_CONFIRMED |
| ResearchStatus | UNRESEARCHED, RESEARCHED, NO\_RESULT |
| SalaryMode | IGNORE, SOFT, HARD |

### Additions to existing enums

| Enum | New values |
| --- | --- |
| ApplicationStatus | NOT\_PURSUED, UNCONFIRMED, ACCEPTED, DECLINED, NO\_RESPONSE |
| WalkinStatus | RESCHEDULED, EXPIRED |
| ContactType | GENERIC\_MAILBOX |
| AgentRunStatus | NEEDS\_INPUT, UNCONFIRMED |

Notes: approval pending is QUALIFIED with mode APPROVAL\_REQUIRED plus an attention work item. READY\_TO\_APPLY means approved and ready. APPLICATION\_STARTED means a run is active.

### Changes to existing tables

| Table | Change |
| --- | --- |
| jobs | company\_id becomes NULLABLE (confidential or ambiguous postings stay unresolved; FK stays RESTRICT). Add raw\_company\_name VARCHAR(255); resolution\_status ResolutionStatus default UNRESOLVED; enrichment\_state EnrichmentState default STUB; remote\_type RemoteType default UNKNOWN; closure\_state JobClosureState default OPEN; possible\_duplicate\_of\_job\_id INTEGER FK NULL (SET NULL); extracted\_facts JSONB (required and preferred skills, seniority, minimum experience text) |
| walkin\_drives | company\_id NULLABLE. Add raw\_company\_name VARCHAR(255); additional\_source\_urls JSONB (several portals for one drive; still no separate walk-in sources table) |
| companies | Add research\_status ResearchStatus default UNRESEARCHED; last\_researched\_at; research\_cooldown\_until; employee\_count\_band VARCHAR(30) NULL (used with the STARTUP type to decide what counts as a small company) |
| contacts | Add do\_not\_contact BOOLEAN default false; is\_bounced BOOLEAN default false; last\_verified\_at; evidence\_snippet TEXT; is\_user\_provided BOOLEAN default false; phone\_published\_for\_recruitment BOOLEAN default false; last\_replied\_at; approved\_by\_user\_at (medium-confidence approval). Confidence bands are derived from confidence: 70 and above high, 40 to 69 medium, below 40 low |
| applications | Add reply\_received BOOLEAN default false; reply\_type VARCHAR(50); last\_reply\_at; reference\_token VARCHAR(32) UNIQUE (carried in every outgoing message); last\_outward\_at (silence is measured from here). follow\_up\_at (existing) holds the next follow-up due time |
| application\_events | No structural change. New event\_type vocabulary: ACKNOWLEDGED, REPLY\_RECEIVED, OUTREACH\_SENT, FOLLOW\_UP\_SENT, SUBMIT\_ATTEMPTED, UNCONFIRMED, USER\_OVERRIDE, MANUAL\_APPLIED, NOT\_PURSUED, EXPIRED. Source email message IDs go in metadata |
| agent\_runs | application\_id becomes NULLABLE; add company\_id FK NULL (RESTRICT) for research runs; agent\_type VARCHAR(50) NOT NULL default APPLICATION (values APPLICATION, COMPANY\_RESEARCH); work\_item\_id FK NULL (SET NULL); CHECK that exactly one of application\_id and company\_id is set |
| candidate\_preferences | Add experience\_tolerance\_months SMALLINT default 6; salary\_mode SalaryMode default SOFT; excluded\_role\_words JSONB; excluded\_companies JSONB. minimum\_match\_score default 70 stays; maximum\_commute\_km serves walk-in distance, with 50 km as the fallback setting |
| automation\_settings | Change the default of maximum\_daily\_applications from 10 to 15; add automation\_paused BOOLEAN default false (the global pause switch). discovery\_frequency stays VARCHAR; the alert polling interval is also available as a user\_settings key |
| resumes | Add skill\_tags JSONB and role\_tags JSONB (for job-based resume selection); storage\_provider VARCHAR(30) and external\_file\_id VARCHAR(255) (file storage is Drive or Supabase Storage, to be confirmed; file\_path stays) |
| discovery\_runs | Add mailbox\_connection\_id FK NULL (SET NULL); emails\_read INTEGER default 0; listings\_failed INTEGER default 0; duplicates\_found INTEGER default 0 |
| notification\_settings | Unchanged (daily\_report\_time default stays 09:00). Evening summary, quiet hours, batching and other notification options go in user\_settings |
| candidate\_profiles, candidate\_skills, users, tokens, job\_sources, company\_sources, agent\_actions, chat\_\* | Unchanged |

### Migration notes

- One revision, `0002_workflow_revision`, reviewed by hand after autogenerate.
- Enum additions use `ALTER TYPE ... ADD VALUE IF NOT EXISTS` in an autocommit block, before the statements that use them.
- Existing rows: new NOT NULL columns have defaults; jobs.company\_id relaxation needs no data change.
- Run with `alembic upgrade head` from the local machine; never at application startup.
- Back up the database (dump) before running the revision, since the free plan has no automatic backups.

## Risks and open questions

### Resolved since the earlier drafts

- Schema review: done (revision 0002).
- Hosting: confirmed (Render, Supabase, cron-job.org).
- Mail access: decided (IMAP and SMTP with app passwords).
- Browser tool: resolved (Playwright; Jev is the decision model, not a browser tool).
- Tool split: the platform is built as 8 documents, one per tool, plus the orchestrator.

### Risks

- Alert coverage: some jobs never arrive by email. Mitigated by several narrow alerts and a source layer that can take new adapters.
- Free tiers change often: re-check limits before building, and plan to move to a small paid host if limits bite.
- One local machine is the single place for heavy work. The offline design keeps time-sensitive features in the cloud.
- App passwords: Google may change or restrict them, and they need 2-Step Verification. A revoked password trips the breaker.
- Jev access and pricing are unverified. Every Jev task has a rule-based fallback or needs review.
- Telegram privacy: bot chats are not end-to-end encrypted, which is why sensitive answers use the secure link.
- Portal terms: if portal-login automation is added later, the portals could restrict the account. Scraping Google Maps directly (Tool 4 Part B) may breach Google's terms.
- Data protection and outreach rules would apply if the platform serves other users (India's data protection law). Get advice before opening it up.
- Local LLM quality is unknown until tested.
- Free database has no automatic backups: rely on the weekly dump, which needs the worker online.

### Open questions

- File storage: Supabase Storage in Phase 1A (recommended) or Google Drive (needs OAuth in production status to avoid 7-day token expiry).
- Jev access and pricing: verify through TypeSafe's waitlist, Vercel's AI Gateway and OpenRouter before depending on it.
- Which local LLM to use for each task (after testing).
- Verify free-tier limits (Render, Supabase, Neon, cron-job.org) before build.
- What the global pause does to runs already in flight (proposed: reach a safe checkpoint and stop).
- Telegram only, or also email or push as a second channel (owned by Tool 7).
- Tool 6: how walk-in information is obtained is unknown.
- Tool 4 Part B: company discovery from Google Maps, to discuss later (Places API is the safer route).
- When to start Hiring Analysis and the weekly summary (deferred).

### Future extensions

- The LLM orchestrator agent, calling the same operations through function calling or MCP.
- An MCP server exposing all tools, and assembly of the tools into one product.
- A rule editor for tiers, snooze actions, and automatic root-cause hints for repeated failures.
- Portal-login automation, opt-in.

## Build order

The tools are built one at a time, Tool 0 first. Each tool is usable standalone: with the other tools absent, its inputs can be supplied by hand through its operations (frontend or MCP). The order puts useful results first and leaves the riskiest automation (applications and outreach) until everything beneath it is proven.

1. Tool 0: Platform Core & Orchestrator. Schema revision 0002 (reviewed, migrated from the local machine), settings store, work queue and claim protocol, API with the operation contract and adapters, scheduler tick, watchdog and breakers, a minimal worker client, an Attention Center shell and a rule-based orchestrator skeleton. This is the Foundation step.
2. Tool 1: Job Scraping. Alert inbox connection, parsers, deduplication, prefilter and the jobs list. Usable alone with jobs entered by hand.
3. Tool 2: Qualification & Decision. Fact extraction through the worker, scoring, resume pick, apply decision, approvals and the manual apply list.
4. Tool 7: Telegram Notifications & Reporting. Moved early if useful, because notifications and the daily report make Tools 1 and 2 visible. It depends only on the `summary` operations and the Attention Center. (Order between 3 and 4 can be swapped.)
5. Tool 3: Application (Playwright). Form runs, the answer bank, Telegram pauses and the review gate.
6. Tool 4: Company Intelligence. Company resolution, research, contacts and contact selection. Part B (Google Maps) waits for a decision.
7. Tool 5: Outreach & Messaging. Sending, reply tracking, follow-ups and lifecycle, calendar invites.
8. Tool 6: Walk-ins. After the open question on information sources is answered.
9. Hardening and assembly: the LLM orchestrator, an MCP server, retention, backups and an onboarding wizard.

Each tool is finished when its operations pass their schema tests, its failure cases map to the outcome vocabulary, and it runs standalone.
