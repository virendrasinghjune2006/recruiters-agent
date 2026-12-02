# AI Job Hunting Platform: Application Architecture (the Wrapper)

Oct 19, 2026 · Draft 1 · Wraps Tool 0 to Tool 7

## 1. Purpose

One application that holds all eight tools, where every tool can be used three ways without extra work:

1. **Frontend**: a screen module for the tool inside one web app.
2. **Automation**: orchestrator stages, work handlers and tick hooks that run the tool without a human.
3. **MCP server**: the tool's operations exposed to any MCP client or LLM.

A new tool is added by dropping in one folder (a **plugin**). The wrapper discovers it and wires it into REST, MCP, LLM function calling, the orchestrator, the frontend navigation and settings. No wrapper code changes.

### Design goals

- One implementation of every operation. Three thin adapters (REST, MCP, LLM functions) generated from the same schemas, as Tool 0 requires.
- Every tool runs standalone and can be switched off by a flag.
- Fits the confirmed hosting: one Render free web service, Supabase PostgreSQL, cron-job.org tick, one local worker.
- Safety lives in the wrapper (approval gates, caps, pause, audit), so no caller can bypass it: not the frontend, not an LLM, not MCP.

### What I assumed

I have Tool 0 and Tool 1 in full. For Tools 2 to 7 I used Tool 0's index, tool map, stage table, settings catalog and schema revision 0002. Operation names for those tools are **inferred** and marked so. When you finish a tool document, its operation table replaces my guess; nothing else here changes.

---

## 2. The big idea: a modular monolith with plugins

One deployable backend process (the wrapper) hosts the Platform Core (Tool 0) and loads seven tool plugins. Each plugin declares what it contributes. The wrapper turns those declarations into every surface.

```
                         SURFACES (callers)
  ┌──────────┐ ┌───────────┐ ┌─────────────┐ ┌──────────┐ ┌───────────┐
  │ Frontend │ │ MCP       │ │ LLM agent   │ │ Telegram │ │ Scheduler │
  │ (React)  │ │ clients   │ │ (functions) │ │ (Tool 7) │ │ cron-job  │
  └────┬─────┘ └─────┬─────┘ └──────┬──────┘ └────┬─────┘ └─────┬─────┘
       │ REST        │ MCP          │ fn calls    │ webhook     │ /tick
  ┌────▼─────────────▼──────────────▼─────────────▼─────────────▼──────┐
  │  ADAPTERS (generated from the Operation Registry, no logic)         │
  ├─────────────────────────────────────────────────────────────────────┤
  │  CALL PIPELINE  auth → enablement → pause/breaker → idempotency →   │
  │                 approval gate → handler → audit → envelope          │
  ├─────────────────────────────────────────────────────────────────────┤
  │  OPERATION REGISTRY (every tool.operation, schemas, mode, callers)  │
  ├───────────┬───────────┬───────────┬───────────┬─────────┬───────────┤
  │ T1 Job    │ T2 Qualif.│ T3 Apply  │ T4 Company│ T5 Out- │ T6 Walk-  │ T7 Notify
  │ Scraping  │ & Decision│ Playwright│ Intel     │ reach   │ ins       │ & Report
  │  plugin   │  plugin   │  plugin   │  plugin   │ plugin  │ plugin    │ plugin
  ├───────────┴───────────┴───────────┴───────────┴─────────┴───────────┤
  │  PLATFORM CORE (Tool 0): work queue · events · orchestrator ·       │
  │  settings · Attention Center · health/breakers · mail · storage ·   │
  │  LLM routing (Jev + local) · audit                                  │
  └───────────────┬──────────────────────────────────┬──────────────────┘
                  │ SQLAlchemy / asyncpg             │ pull protocol
          ┌───────▼────────┐                 ┌───────▼─────────┐
          │ Supabase PG    │                 │ Local worker    │
          │ + Storage      │                 │ (Playwright,    │
          └────────────────┘                 │  local LLM)     │
                                             └─────────────────┘
```

Rules that keep it clean:

- Tools never import each other. They talk through **operations** and **events** only (Tool 0 rule 4).
- Adapters never hold logic. The call pipeline is the only place that enforces safety.
- The frontend, MCP and Telegram are all just callers with different identities and scopes.

---

## 3. Repository layout

```
jobhunt/
├─ backend/
│  ├─ jhp/
│  │  ├─ app.py                  # composition root: loads plugins, mounts adapters
│  │  ├─ core/                   # TOOL 0
│  │  │  ├─ plugin.py            # ToolPlugin protocol + loader
│  │  │  ├─ operations/          # @operation decorator, registry, envelope, pipeline
│  │  │  ├─ events/              # outbox, bus, event types
│  │  │  ├─ orchestrator/        # stage engine (reads plugin stages)
│  │  │  ├─ queue/               # work_items service, claim, heartbeat, watchdog
│  │  │  ├─ attention/           # Attention Center service
│  │  │  ├─ approvals/           # approval gate + expiry
│  │  │  ├─ settings/            # catalog loader, validation, defaults
│  │  │  ├─ health/              # component_health, circuit breakers
│  │  │  ├─ mail/                # IMAP / SMTP layer, mailbox_connections
│  │  │  ├─ storage/             # Supabase Storage / Drive provider
│  │  │  ├─ llm/                 # Jev client, local-LLM task contracts
│  │  │  └─ audit/
│  │  ├─ adapters/
│  │  │  ├─ rest.py              # one FastAPI route per operation
│  │  │  ├─ mcp.py               # one MCP server per tool + a gateway
│  │  │  ├─ llm_functions.py     # function definitions from the same schemas
│  │  │  ├─ worker_api.py        # claim / heartbeat / complete endpoints
│  │  │  └─ cli.py               # optional: run any operation from a terminal
│  │  └─ tools/
│  │     ├─ job_scraping/        # TOOL 1  (same shape for every tool, see §4)
│  │     ├─ qualification/       # TOOL 2
│  │     ├─ application/         # TOOL 3
│  │     ├─ company_intel/       # TOOL 4
│  │     ├─ outreach/            # TOOL 5
│  │     ├─ walkins/             # TOOL 6
│  │     └─ notifications/       # TOOL 7 (also owns the Telegram webhook)
│  └─ alembic/                   # 0002_workflow_revision, then one branch per tool
├─ worker/                       # local worker client (no DB access, calls worker_api)
├─ frontend/
│  └─ src/
│     ├─ shell/                  # layout, nav, auth, Attention badge, pause switch
│     ├─ platform/               # Attention Center, Settings, Health, Audit, Console
│     └─ modules/                # one folder per tool (§8)
├─ generated/                    # tools.json, openapi.json, TS client (never hand-edited)
└─ docs/                         # the 8 tool documents + this file
```

### Shape of every tool package (identical for all seven)

```
tools/job_scraping/
├─ plugin.py        # the manifest: what this tool contributes
├─ schemas.py       # pydantic input/output models (source of all JSON schemas)
├─ operations.py    # @operation functions (thin: validate, call service, return envelope)
├─ service.py       # business logic, once
├─ queries.py       # PUBLIC read facade other tools may call (never import models)
├─ models.py        # SQLAlchemy models for tables this tool owns
├─ handlers.py      # cloud-side work handlers (POLL_MAILBOX ...)
├─ stages.py        # orchestrator stages this tool contributes
├─ events.py        # event types this tool emits
├─ settings.py      # setting specs, defaults, validation
├─ worker/          # handlers that run on the local machine (optional)
├─ frontend.json    # screens + nav entries for the shell
├─ prompts/         # MCP prompt templates (optional)
└─ tests/           # contract, standalone and failure-case tests
```

`import-linter` enforces: `tools.X` may import `core` and its own files only; cross-tool reads go through `tools.Y.queries`, and cross-tool actions go through operations or events.

---

## 4. The plugin contract

Every tool exposes one object. The wrapper reads it at startup.

```python
class ToolPlugin(Protocol):
    id: str                          # "job_scraping"  (namespace for operations)
    number: int                      # 1
    title: str                       # "Job Scraping"
    operations: list[Operation]      # the tool contract from Tool 0
    events: list[EventType]          # events it emits
    stages: list[StageSpec]          # orchestrator contributions
    work_handlers: list[WorkHandler] # cloud or worker handlers per work_type
    settings: list[SettingSpec]      # catalog entries with defaults + validators
    components: list[str]            # health components it depends on
    summary_operation: str           # "job_scraping.summary" (Tool 7 calls it)
    frontend: Path                   # frontend.json
    mcp: McpSpec                     # exposure policy, prompts, resources
```

### Example: Tool 1 manifest (built from your document)

```python
plugin = ToolPlugin(
    id="job_scraping", number=1, title="Job Scraping",
    operations=[run_discovery, ingest_listing, enrich_job, get_job, list_jobs,
                review_duplicate, list_failed, retry_item, dismiss_item,
                get_alert_recipe, get_coverage, list_runs, expire_stale,
                mark_closed, summary],
    events=["JOB_DISCOVERED", "JOB_UPDATED", "JOB_POSSIBLE_DUPLICATE",
            "WALKIN_SUSPECTED", "JOB_EXPIRED", "DISCOVERY_RUN_COMPLETED",
            "ALERT_SOURCE_SILENT", "MAILBOX_RECONNECT_NEEDED"],
    stages=[Stage(id="scrape", trigger=OnTick(due="poll_due"),
                  call="job_scraping.run_discovery", work_type="POLL_MAILBOX")],
    work_handlers=[WorkHandler("POLL_MAILBOX", runs_on="cloud", fn=poll_mailbox),
                   WorkHandler("EXTRACT_LISTING_FALLBACK", runs_on="worker", fn="worker.extract_fallback")],
    settings=[...],                       # the 9 settings in your Tool 1 table
    components=["ALERT_MAILBOX", "JEV", "LLM_PROVIDER"],
    summary_operation="job_scraping.summary",
    mcp=McpSpec(expose="all", prompts=["daily_job_review"]),
)
```

### What the wrapper does with it

| Plugin field | Wrapper turns it into |
| --- | --- |
| operations | REST routes, MCP tools, LLM function definitions, TS client, Operation Console forms |
| events | Event types the bus accepts and the orchestrator can subscribe to |
| stages | Rows in the orchestrator's stage table |
| work_handlers | Entries in the cloud runner or the worker's handler map |
| settings | Settings screen sections, validation, defaults, `user_settings` keys |
| components | Circuit breakers and health rows |
| summary_operation | The list Tool 7 calls for the morning and evening reports |
| frontend | Navigation entries, lazy-loaded routes |
| mcp | The tool's own MCP server and its place in the gateway |

---

## 5. Operation registry and call pipeline

### Defining an operation

```python
@operation(
    name="job_scraping.run_discovery",
    input=RunDiscoveryIn, output=RunDiscoveryOut,
    mode="queued", work_type="POLL_MAILBOX",
    effect="write",                      # read | write | external
    callers={"frontend", "llm", "mcp", "orchestrator"},
    idempotency=lambda i, ctx: f"poll:{i.mailbox_connection_id}:{slot_30m(ctx.now)}",
    scopes=["jobs:write"],
)
async def run_discovery(ctx: CallContext, inp: RunDiscoveryIn) -> Result: ...
```

`effect="external"` marks anything with an outside effect: submit an application, send an email, send an .ics invite, send a Telegram message. These always pass the approval gate.

### Registry export

At build time `make gen` writes `generated/tools.json` (every operation with JSON schemas), `openapi.json` and the TypeScript client. CI fails if the three drift. The LLM function definitions and the MCP tool list are read from the same registry at runtime.

### The call pipeline (the same for every caller)

| # | Step | What it enforces |
| --- | --- | --- |
| 1 | Authenticate | Who is calling: user session, MCP token, device token, Telegram chat id, tick secret, orchestrator. Resolves `candidate_profile_id`. |
| 2 | Caller check | Is this caller in the operation's `callers` list, and does the token's scope allow it? |
| 3 | Enablement | Is the tool switched on? If not, return a clear "tool disabled" error. |
| 4 | Pause and breaker | `automation_paused` blocks new automated work. A paused component blocks only the operations that depend on it. Manual user calls still go through. |
| 5 | Idempotency | Repeat call with the same key returns the stored result; no repeated effect. |
| 6 | Approval gate | For `effect="external"`, read settings (auto mode, approval mode, caps, windows). If approval is needed, create an `ATTENTION_APPROVAL` work item and return it instead of acting. |
| 7 | Handler | Business logic in the service. Queued operations create a `work_item` and return its id. |
| 8 | Audit | Event with caller, reason, input hash, outcome. |
| 9 | Envelope | `{ok, outcome, work_item_id, data, error}` from Tool 0's vocabulary. |

Because steps 2 to 6 live here, an LLM or MCP client cannot skip an approval the settings require, and the orchestrator cannot exceed a daily cap.

---

## 6. Automation layer

Automation is three pieces, all owned by the wrapper and fed by plugin declarations.

### 6.1 Event bus (outbox)

The host sleeps and the process can restart, so events are written to the database before anything reacts to them. The orchestrator reads unprocessed events on every tick and also right after the producing call commits (fast path). One change produces one event (the idempotency rule from Tool 0).

### 6.2 Orchestrator engine

The engine has no tool logic. It loads every plugin's `stages` and runs them:

```python
Stage(
    id="qualify.extract_facts",
    trigger=OnEvent("JOB_DISCOVERED"),            # or OnTick(due=...)
    call="qualification.extract_facts",
    args=lambda e: {"job_id": e.subject_id},
    idempotency="extract:{job_id}",
    requires_components=["LLM_PROVIDER"],
)
```

Per event or tick the engine: checks tool enabled, checks `automation_paused` and component breakers, calls the operation through the call pipeline as caller `orchestrator`, and records the result. Stages of tools that are disabled or not built are skipped silently.

### 6.3 Work handlers: cloud or worker

Each `work_type` is registered with `runs_on="cloud"` or `runs_on="worker"`.

- **Cloud handlers** are claimed by the cloud's light-job runner inside the tick.
- **Worker handlers** live in `tools/<tool>/worker/`. The local worker loads only these, talks only to `worker_api` (claim, heartbeat, complete) and never touches the database. Install is `pip install jhp[worker]`, which excludes SQLAlchemy.

### 6.4 Stage table for all tools

Stages 1 to 10 are Tool 0's table, assigned to their plugin.

| Plugin | Stage | Trigger | Handler runs on |
| --- | --- | --- | --- |
| T1 | Scrape | Tick (poll due) | Cloud |
| T2 | Extract facts | JOB_DISCOVERED | Worker (LLM) |
| T2 | Qualify and decide | JOB_FACTS_READY | Cloud (sync) |
| T3 | Apply | APPLICATION_APPROVED | Worker (browser); email applications in cloud |
| T4 | Research company | JOB_QUALIFIED | Cloud match, worker research |
| T5 | Outreach | APPLICATION_SUBMITTED + CONTACT_SELECTED | Worker draft, cloud send |
| T5 | Follow-up | Tick (silence over) | Same |
| T5 | Replies | Tick (mailbox poll due) | Cloud, worker refinement |
| T6 | Walk-in reminders | Tick | Cloud |
| T7 | Notify and report | Any Attention item, report times | Cloud |
| T0 | Watchdog, expiry, retention, backup | Tick | Cloud, backup on worker |

### 6.5 Scheduling

Unchanged from Tool 0: cron-job.org calls `/tick` every 10 minutes with a secret. The tick enqueues what is due and answers inside 30 seconds. Schedules are data, so changing a setting changes timing without touching the scheduler.

---

## 7. MCP layer: one server per tool, plus a gateway

Each plugin gets its own MCP server. A gateway server aggregates all of them.

| Server | Path | Contains |
| --- | --- | --- |
| Per tool | `/mcp/job_scraping`, `/mcp/qualification`, `/mcp/application`, `/mcp/company_intel`, `/mcp/outreach`, `/mcp/walkins`, `/mcp/notifications` | Only that tool's operations, prompts and resources |
| Core | `/mcp/core` | Attention Center, settings, pause switch, component health |
| Gateway | `/mcp/all` | Every enabled tool, namespaced |

### Mapping rules

- Operation `job_scraping.run_discovery` becomes MCP tool `job_scraping_run_discovery` (dots are not valid in many clients). Description comes from the operation docstring; input schema is the operation's JSON schema.
- Only operations whose `callers` include `mcp` are exposed. The `McpSpec.expose` setting can narrow this further (`all`, `read_only`, or a list).
- **Resources** (read-only context): `attention://open`, `settings://catalog`, `jobs://today`, `report://latest`. These are views, not operations.
- **Prompts**: reusable workflows such as `daily_job_review` ("list today's top matches, summarise, propose approvals").
- Results use the standard envelope, so a client sees `NEEDS_INPUT` plus a `work_item_id` when an approval is pending and can tell the user where to approve it.

### Safety for MCP and LLM callers

- External-effect operations (send, submit) never act directly from MCP. They create the approval item and return it. The user approves in the frontend or Telegram.
- Duplicate merge, legal declarations, first founder messages and similar items are user-only decisions. Their operations list only `frontend` and `telegram` as deciding callers; MCP may propose.
- Token scopes (below) let you hand an agent read-only access to one tool.

### Transports

- **Streamable HTTP** mounted inside the Render process (same service as the API, so no extra free service is needed). The first request after sleep takes about a minute; MCP clients should use a generous timeout, or call `/health` first.
- **stdio proxy** for local clients: `python -m jhp.adapters.mcp --tool job_scraping` runs on your machine and forwards to the cloud REST API using your token. This keeps Claude Desktop or any local agent working without exposing extra ports.

---

### 7.1 Using the platform from any LLM

Any LLM can use the tools. There are two routes, and both come from the same registry and go through the same call pipeline (§5):

| Route | Use when | How it works |
| --- | --- | --- |
| **MCP** (primary) | The LLM client speaks MCP (Claude, most agent frameworks and IDE agents) | Connect to `/mcp/<tool>` or `/mcp/all`. The client discovers the tools itself. |
| **Function-calling definitions** | The LLM API has no MCP support, or you write your own agent loop (the later LLM orchestrator) | `generated/tools.json` gives OpenAI-style and Anthropic-style tool definitions. Your loop passes them to the model and forwards each tool call to the REST endpoint (or the in-process service). |

MCP does the same job as function calling for the model; it just standardises discovery and transport. So MCP stays the main route and the function-calling export is a fallback. A third option costs nothing: the generated `openapi.json` can be given to any tool that imports an OpenAPI spec.

Whichever route is used, the LLM gets only the scopes on its token, and send or submit operations still stop at the approval gate.

---

## 8. Frontend layer: one shell, one module per tool

A single React + TypeScript + Tailwind app. The shell reads `GET /api/platform/manifest` (enabled plugins and their `frontend.json`) and builds navigation and lazy routes from it. A disabled or missing tool simply does not appear.

### Shell (always present, Tool 0)

| Area | What it holds |
| --- | --- |
| Top bar | Global pause switch, worker status (online, last seen, active task), Attention badge by tier, component warnings |
| Attention Center | The one filtered view of `work_items` where `requires_user` and not resolved; filters by tool, tier, category; one-click approve, reject, edit |
| Settings | Auto-built from every plugin's `SettingSpec`, grouped by tool, with defaults and validation; both auto modes start off |
| Health and workers | `component_health`, breaker state with resume buttons, `worker_devices`, mailbox connections |
| Audit timeline | Events per job, application or company |
| Operation Console | Pick any operation, get a form generated from its JSON schema, run it. Goes through the same gates as everything else. Useful before a tool has its own screens, and for manual override. |

### Per-tool modules

Each module is `frontend/src/modules/<tool>/` with `index.ts` (module manifest), `routes.tsx`, generated API hooks, and components. Screens proposed (inferred for Tools 2 to 7):

| Tool | Screens |
| --- | --- |
| T1 Job Scraping | Jobs list and detail, duplicate review, alert recipe and coverage, discovery runs, quarantined and failed items |
| T2 Qualification | Matches and score breakdown, approval queue, manual apply list, preferences, resumes |
| T3 Application | Live run view, pauses and questions, answer bank, unconfirmed actions, form-type trust status |
| T4 Company Intel | Companies, research results, contacts and selection, medium-confidence approvals |
| T5 Outreach | Drafts and approvals, WhatsApp-to-send list, conversations and application lifecycle, mailbox status |
| T6 Walk-ins | Drive list and calendar, eligibility, attended or skipped |
| T7 Notifications | Report archive, notification log, Telegram and quiet-hours settings |

### Frontend rules

- Types and hooks are generated from `openapi.json`. Nobody hand-writes an API call.
- Forms for operations and settings render from JSON schema, so a new operation or setting is usable the day it is added.
- The module talks only to its own tool's operations plus core. Cross-tool views (for example the job detail page showing company and match) call each tool's read operations separately.

---

## 9. Data ownership and migrations

One PostgreSQL database, one schema, strict table ownership.

| Rule | Detail |
| --- | --- |
| Owner module | Each table has one owning tool (Tool 0 and the tool documents already say who). Only the owner writes it. |
| Shared tables | `jobs` (T1 posting fields, T2 `match_score` cache), `applications` (T2 creates, T3 and T5 update lifecycle fields through T2/T5 operations), `companies`, `contacts` (T4). Updates by non-owners go through the owner's operation. |
| Reads | Other tools read through `queries.py` of the owner, which returns plain data objects, never ORM models. |
| Migrations | Revision `0002_workflow_revision` stays as designed (one reviewed revision, run from your machine). Later changes use one Alembic branch per tool (`branch_label="job_scraping"` and so on) so a tool's schema can ship with its plugin. |
| Enabling a tool | Tables exist for all tools after 0002; a disabled tool just has empty tables. |

### One small schema gap to decide

Tool 0 says events are stored as audit records, but there is no general event or audit table in revision 0002 (`application_events` only covers applications). The wrapper needs one for the outbox and the audit trail:

`platform_events(id, candidate_profile_id, event_type, subject_type, subject_id, caller, reason, payload JSONB, dedupe_key UNIQUE, created_at, processed_at)`

Recommendation: add it to 0002 before it ships, since 0002 is not yet migrated.

---

## 10. Configuration and feature flags

```
TOOLS_ENABLED=job_scraping,qualification,notifications     # others skipped
MCP_ENABLED=true
LLM_ORCHESTRATOR_ENABLED=false                             # later phase
WORKER_API_ENABLED=true
```

- A disabled tool: its operations return "tool disabled", its stages are skipped, its screens and MCP server disappear.
- Settings follow Tool 0: columns in `candidate_preferences`, `automation_settings`, `notification_settings`, the rest in `user_settings`, defaults in a defaults file assembled from all plugins.

---

## 11. Security and identities

| Identity | Credential | Scope |
| --- | --- | --- |
| User (frontend) | Session or token (auth models exist, enforcement deferred in Phase 1A) | All operations the frontend caller may use |
| MCP client | Bearer token per client, stored hashed | Per tool and per access level: `jobs:read`, `jobs:write`, `outreach:propose` and so on |
| LLM agent (later) | Same as MCP | Same scopes; no extra permissions |
| Telegram | Chat id allowlist plus webhook secret | Approve, reject, answer. Sensitive categories (salary, demographic, legal, documents) only via the secure link |
| Local worker | Device token, hash stored, revocable | `worker_api` only |
| Scheduler | Tick secret | `/tick` only |

Secrets (app passwords, tokens) stay in the environment or secret storage. `mailbox_connections.secret_ref` holds the name only.

---

## 12. Tool-by-tool wiring

Tool 1 comes from your document. Tools 2 to 7 are **inferred** from Tool 0 and should be replaced by each tool's real operation table.

| Tool | Key operations | Emits | Consumes | Runs where | Settings namespace |
| --- | --- | --- | --- | --- | --- |
| **T0 Core** | enqueue_work, claim_work, heartbeat_work, complete_work, list_attention, resolve_attention, get_settings, set_setting, set_pause, tick, component_health | (all audit) | all | Cloud | core.* |
| **T1 Job Scraping** | run_discovery, ingest_listing, enrich_job, get_job, list_jobs, review_duplicate, list_failed, retry_item, dismiss_item, get_alert_recipe, get_coverage, list_runs, expire_stale, mark_closed, summary | JOB_DISCOVERED, JOB_UPDATED, WALKIN_SUSPECTED, JOB_EXPIRED, ALERT_SOURCE_SILENT, MAILBOX_RECONNECT_NEEDED | Tick | Cloud (LLM fallback on worker) | job_scraping.* |
| **T2 Qualification** *(inferred)* | extract_facts, score_job, decide, approve_application, reject_application, list_matches, list_manual_apply, mark_manually_applied, get_preferences, set_preferences, manage_resumes, summary | JOB_FACTS_READY, JOB_QUALIFIED, APPLICATION_APPROVED | JOB_DISCOVERED | Cloud (extraction on worker) | qualification.* |
| **T3 Application** *(inferred)* | run_application, get_run, answer_question, upsert_answer, list_answer_bank, resolve_unconfirmed, approve_form_type, summary | APPLICATION_SUBMITTED, APPLICATION_PAUSED, SUBMIT_UNCONFIRMED | APPLICATION_APPROVED | Worker (email apps in cloud) | application.* |
| **T4 Company Intel** *(inferred)* | resolve_company, research_company, get_company, list_contacts, select_contact, approve_contact, add_contact, mark_do_not_contact, summary (Part B discovery later) | COMPANY_RESOLVED, COMPANY_RESEARCHED, CONTACT_SELECTED | JOB_DISCOVERED, JOB_QUALIFIED | Cloud match, worker research | company_intel.* |
| **T5 Outreach** *(inferred)* | draft_message, approve_message, send_message, mark_whatsapp_sent, poll_replies, link_reply, classify_reply, schedule_follow_up, send_calendar_invite, get_lifecycle, summary | OUTREACH_SENT, FOLLOW_UP_SENT, REPLY_RECEIVED | APPLICATION_SUBMITTED, CONTACT_SELECTED, Tick | Cloud send, worker draft | outreach.* |
| **T6 Walk-ins** *(inferred)* | create_drive, list_drives, assess_eligibility, set_status, send_reminder, summary | WALKIN_ALERTED | WALKIN_SUSPECTED, Tick | Cloud | walkins.* |
| **T7 Notifications** *(inferred)* | send_notification, generate_report, get_report, list_notifications, issue_secure_link, handle_telegram_update, summary | REPORT_SENT, NOTIFICATION_SENT | Any Attention item, report times | Cloud | notifications.* |

### Two special cases

- **Tool 7 is both a tool and a surface.** Its Telegram webhook is a caller like the frontend: it turns a tap or reply into `core.resolve_attention` or `application.answer_question`. It goes through the same pipeline with the identity `telegram`.
- **Tool 7 only calls `summary` operations.** Every tool must provide `summary` (Tool 0 rule 7); the wrapper refuses to load a plugin without one.

---

## 13. Cross-tool data flow (example: one job, end to end)

```
T1 poll mailbox ── JOB_DISCOVERED ──► T2 extract_facts (worker) ── JOB_FACTS_READY ──► T2 score + decide
                                  └─► T4 resolve_company                                    │
                                                                       ┌────────────────────┴───────────┐
                                                              QUALIFIED + approval             auto mode on and conditions met
                                                                       │                                │
                                                       Attention card (T0 → T7 Telegram)               │
                                                                       └──── APPLICATION_APPROVED ◄─────┘
                                                                                      │
                                                  T3 run_application (worker) ── APPLICATION_SUBMITTED
                                                                                      │
                                         T4 CONTACT_SELECTED + T5 draft → approve → send ── OUTREACH_SENT
                                                                                      │
                                                T5 reply poll ── REPLY_RECEIVED ── T7 urgent notification
```

Every arrow is an event or an operation call through the pipeline. No tool reaches into another tool's internals.

---

## 14. Deployment topology

| Component | Hosts | Notes |
| --- | --- | --- |
| Render free web service | One FastAPI process: `/api/v1/*` (REST), `/mcp/*` (MCP), `/worker/v1/*`, `/telegram/webhook`, `/tick`, `/health`, and the built frontend as static files | One process fits the single free service. All adapters share the same registry and pipeline. |
| Supabase | PostgreSQL and Storage | Pooler in transaction mode needs prepared-statement caching off with asyncpg (Tool 0 note) |
| cron-job.org | Calls `/tick` every 10 minutes | Optional Healthchecks.io monitor |
| Local machine | `worker` package: Playwright, local LLM, weekly DB dump | Pull only, device token, no DB credentials |
| Your laptop (optional) | stdio MCP proxy | Forwards to the cloud API |

If the free host becomes limiting, the same code splits cleanly: the API, MCP and worker API are already separate modules, so each can become its own service without changing a tool.

---

## 15. Testing the wrapper

| Test | What it proves |
| --- | --- |
| **Contract test per operation** | The same input through service, REST, MCP (in-process) and LLM function adapter yields the same envelope |
| **Pipeline tests** | Approval gate cannot be bypassed by any caller; caps and pause are enforced; idempotent repeat creates no new rows |
| **Standalone test per tool** | Start the app with only that tool enabled and run its main flow by hand |
| **Plugin lint** | Plugin has `summary`, settings with defaults, schemas for every operation, no cross-tool imports |
| **Failure-case map** | Each failure in the tool's document maps to one outcome from the vocabulary |
| **Worker offline test** | Cloud-only paths still work with no worker; worker tasks queue and resume from checkpoint |

---

## 16. How each tool plugs in during the build

Follows Tool 0's build order. The wrapper itself is finished in step 1; every later step adds one plugin folder.

| Step | Adds | Wrapper changes |
| --- | --- | --- |
| 1 | Tool 0: registry, pipeline, adapters, queue, orchestrator engine, settings, Attention Center shell, shell frontend, Operation Console, minimal worker | This is the wrapper |
| 2 | Tool 1 plugin | None |
| 3 | Tool 2 plugin | None |
| 4 | Tool 7 plugin (Telegram webhook, reports) | None; registers the `telegram` caller identity |
| 5 | Tool 3 plugin (Playwright handlers in `worker/`) | None |
| 6 | Tool 4 plugin | None |
| 7 | Tool 5 plugin | None |
| 8 | Tool 6 plugin | None |
| 9 | LLM orchestrator, MCP gateway hardening, retention, backups, onboarding wizard | Flip flags; add a scoped agent token |

### New-tool checklist

1. Create `tools/<id>/` from the template with the files in §3.
2. Define schemas, operations (with `effect`, `callers`, idempotency), `summary`, events, settings and components.
3. Add stages and work handlers; mark each `runs_on`.
4. Add `frontend.json` and a module folder.
5. Run `make gen`, then the plugin lint and contract tests.
6. Add the id to `TOOLS_ENABLED`.

---

## 17. Open decisions

1. **Event and audit table** (`platform_events`): add to 0002 before it is migrated? Recommended yes.
2. **Approval-pending result**: I propose `ok=false, outcome=NEEDS_INPUT, work_item_id` so callers can tell the user where to approve. Confirm or pick another outcome.
3. **MCP exposure of external-effect operations**: proposed as propose-only (create the approval item). Confirm.
4. **Single process vs separate services**: single process on Render for Phase 1A, with the split-ready module layout above.
5. **Monorepo**: backend, worker and frontend in one repository so schemas and generated clients stay in sync.
6. **Per-tool Alembic branches after 0002**: proposed so a tool's schema ships with its plugin.
7. **CLI adapter**: optional extra caller for scripts and agents; cheap to add since it reuses the registry.
8. **Operation tables for Tools 2 to 7**: replace my inferred ones with yours when those documents are ready.
