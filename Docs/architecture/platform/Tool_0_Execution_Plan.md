# Tool 0: Platform Core & Orchestrator: Execution Plan

Oct 19, 2026 · Draft 1 · Implements Tool 0 and the wrapper in `Platform_Application_Architecture.md`

## 1. Goal and definition of done

**Goal:** build the foundation that every other tool plugs into, so that adding Tool 1 means adding one folder.

**Tool 0 is done when:**

1. Schema revision `0002_workflow_revision` is migrated to Supabase from the local machine.
2. A dummy `echo` plugin works through REST, MCP, LLM function definitions and the Operation Console, and gets the same envelope from all of them.
3. The work queue, leases, watchdog and retries behave as specified, tested with a local worker.
4. Settings, pause switch, component breakers and the Attention Center work end to end.
5. The tick runs from cron-job.org on Render and drives the orchestrator.
6. The frontend shell shows Attention, Settings, Health and Audit, and builds its navigation from plugin manifests.
7. A weekly backup from the worker produces a restorable dump.

**Out of scope for Tool 0:** any tool's business logic, Telegram delivery (Tool 7), portal logins, the LLM orchestrator agent.

---

## 2. Phase overview

Estimates are working days for one developer. Adjust to your real hours per day.

| Phase | Title | Days | Depends on | Demo at the end |
| --- | --- | --- | --- | --- |
| 0 | Decisions and accounts | 1 | none | Accounts live, decisions recorded |
| 1 | Repo skeleton and tooling | 2 | 0 | App boots, CI green |
| 2 | Database and revision 0002 | 4 | 1 | Migration runs on a scratch DB, then Supabase |
| 3 | Operation framework and plugin loader | 4 | 1 | `echo.ping` callable in-process |
| 4 | Work queue, events, watchdog | 5 | 2, 3 | Item claimed, heartbeated, completed, expired |
| 5 | Settings, health, pause | 3 | 2, 3 | Setting change validated and audited; breaker trips |
| 6 | Attention Center and approval gate | 4 | 4, 5 | Approval card created, resolved, expired |
| 7 | Orchestrator engine and tick | 3 | 4, 5 | Event triggers a stage; tick runs on schedule |
| 8 | Adapters: REST, worker API, MCP, LLM, CLI | 4 | 3, 6 | `echo` callable from all surfaces |
| 9 | Mail, storage and LLM routing layers | 4 | 5 | IMAP test passes; storage upload; Jev stub with fallback |
| 10 | Local worker client | 4 | 4, 8 | Worker runs a handler and survives a disconnect |
| 11 | Frontend shell | 6 | 8 | Shell with Attention, Settings, Health, Console |
| 12 | Deploy, hardening, acceptance | 4 | all | Full smoke test on Render and Supabase |
| | **Total** | **48** | | |

Phases 3 and 2 can run in parallel; 9 and 10 can run in parallel after 8. A realistic calendar is about 9 to 10 weeks at 5 days a week, longer if part-time.

---

## 3. Phase details

### Phase 0: Decisions and accounts (1 day)

Settle the open items that block code, and create the accounts.

- Decide: add `platform_events` (outbox plus audit) to 0002. Recommended yes.
- Decide: approval-pending result is `ok=false, outcome=NEEDS_INPUT, work_item_id`.
- Decide: MCP and LLM callers may only propose send or submit actions.
- Decide: file storage in Phase 1A (recommended Supabase Storage).
- Create: Supabase project (plus a scratch project or local Postgres for tests), Render service, cron-job.org account, Healthchecks.io (optional), GitHub repo.
- Re-check free-tier limits for Render, Supabase and cron-job.org (the Tool 0 hosting notes say to verify before building).
- Confirm the frozen schema file (`AI_Job_Hunting_Current_Schema.md`) is the base, since 0002 is written against it.

**Exit:** a short decisions note added to the repo; accounts and secrets stored safely.

### Phase 1: Repo skeleton and tooling (2 days)

- Monorepo layout from the architecture file: `backend/jhp`, `worker`, `frontend`, `generated`, `docs`.
- Python 3.12, FastAPI, SQLAlchemy 2.x with asyncpg, Alembic, pydantic v2, pytest, ruff, mypy.
- `import-linter` contract: tools import only `core` and themselves.
- Docker Compose with Postgres for local development and tests.
- `Makefile`: `make dev`, `make test`, `make gen`, `make migrate`.
- CI (GitHub Actions): lint, type check, tests against Postgres, `make gen` drift check.
- Frontend scaffold: Vite, React, TypeScript, Tailwind, generated API client wired to `generated/openapi.json`.
- Health endpoint `/health`.

**Exit:** `make dev` starts API and frontend; CI passes on an empty plugin set.

### Phase 2: Database and revision 0002 (4 days)

- Load the frozen schema as the baseline revision (0001) in a scratch database.
- Write `0002_workflow_revision` from Tool 0's Schema revision section:
  - 11 new tables: `work_items`, `worker_devices`, `job_matches`, `walkin_candidate_status`, `outreach_messages`, `answer_bank`, `mailbox_connections`, `user_settings`, `report_snapshots`, `notification_log`, `component_health`.
  - Plus `platform_events` if approved in Phase 0.
  - New enums, additions to existing enums, and all column changes to `jobs`, `walkin_drives`, `companies`, `contacts`, `applications`, `agent_runs`, `candidate_preferences`, `automation_settings`, `resumes`, `discovery_runs`.
- Enum additions use `ALTER TYPE ... ADD VALUE IF NOT EXISTS` in an autocommit block, before statements that use them.
- Hand review of the autogenerated output. Set the changed default (`maximum_daily_applications` to 15) and add `automation_paused`.
- All indexes and constraints from the spec for `work_items` (claiming index, Attention index, lease index, the `requires_user` check).
- Models for the tables Tool 0 owns: `work_items`, `worker_devices`, `user_settings`, `mailbox_connections`, `component_health`, `platform_events`. Other tools add their own models later.
- Tests: apply 0002 to a copy of the baseline, check constraints, check upgrade on a database with sample rows.
- Dump the real Supabase database, then run `alembic upgrade head` from the local machine.

**Exit:** revision applied on scratch and on Supabase; backup taken before the real run.

### Phase 3: Operation framework and plugin loader (4 days)

- `Operation` definition and `@operation` decorator: name, input and output pydantic models, mode (sync or queued), effect (read, write, external), callers, scopes, idempotency function.
- Operation registry and the result envelope (`ok`, `outcome`, `work_item_id`, `data`, `error`) with the outcome vocabulary.
- `CallContext` (caller identity, `candidate_profile_id`, time, request id).
- Call pipeline with the nine steps: authenticate, caller check, enablement, pause and breaker, idempotency, approval gate, handler, audit, envelope. Steps 4 and 6 start as stubs and are completed in Phases 5 and 6.
- `ToolPlugin` protocol, plugin loader driven by `TOOLS_ENABLED`, and plugin lint (must have `summary`, settings with defaults, schemas, no cross-tool imports).
- A dummy `echo` plugin with a read operation, a queued operation and an external-effect operation, to test every path without any real tool.
- Unit tests for the pipeline using `echo`.

**Exit:** `echo.ping`, `echo.queue_job` and `echo.send_thing` run in-process through the pipeline.

### Phase 4: Work queue, events, watchdog (5 days)

- `core.enqueue_work` with the unique idempotency key.
- `core.claim_work`: ordering (priority, then `run_after`), only PENDING or READY items, capability match, lease of a few minutes, concurrency limit per device.
- `core.heartbeat_work`: renew lease, save checkpoint.
- `core.complete_work`: validate and store result or outcome.
- Retry and backoff: `attempt_count`, `max_attempts`, `run_after` moves forward on RETRY.
- Event outbox on `platform_events`: write with `dedupe_key`, mark processed, read unprocessed.
- Watchdog sweep (`WATCHDOG_SWEEP`): expired lease and no outward action goes back to the queue; checkpoint without submit goes to WAITING_FOR_WORKER; "submit or send attempted" goes to UNCONFIRMED and is never re-queued.
- The UNCONFIRMED rule: record the attempt before the outward action.
- Catch-up governor: caps, start checks, stale item drop, priority order.
- Tests: concurrent claims, lease expiry, double complete, repeated watchdog sweep, idempotent enqueue.

**Exit:** a fake worker script claims, heartbeats and completes; killing it triggers the correct watchdog outcome for each state.

### Phase 5: Settings, health, pause (3 days)

- Settings catalog loader: plugins contribute `SettingSpec` (key, type, default, validator, area, where stored).
- Routing of each setting to its home: `candidate_preferences`, `automation_settings`, `notification_settings` or `user_settings`.
- `core.get_settings` and `core.set_setting` with validation and audit.
- Defaults file assembled from the Tool 0 catalog (min score 70, auto-apply 80, daily apply cap 15, outreach cap 10, tick 10 minutes, breaker threshold 3, evidence retention 30 days and the rest of Tool 0's rows).
- `component_health` and circuit breakers: count consecutive failures, pause at the threshold, notify once, stay paused until resumed.
- `core.set_pause` for the global switch and per-component resume; `core.component_health`.
- Pipeline steps 3 and 4 completed: enablement and pause or breaker check.

**Exit:** a failing `echo` component trips its breaker; the global pause stops orchestrator calls but not manual ones.

### Phase 6: Attention Center and approval gate (4 days)

- Attention service as a filtered view of `work_items` (`requires_user` and `resolved_at` null).
- `core.list_attention` with filters (tool, tier, category) and `core.resolve_attention` with a decision.
- Tiers (URGENT, BLOCKING, NORMAL, LOW), attention idempotency key (source tool, record, reason).
- Approval model: card data (what, why, evidence), actions (approve, reject, edit), expiry in 7 days, expired items never approved.
- Approval gate in the pipeline (step 6): read settings, decide whether approval is needed, create the `ATTENTION_APPROVAL` item and return the pending envelope.
- Audit of decision, actor, time, edits.
- Tests: `echo.send_thing` cannot run without approval from any caller; auto mode skips the card only when conditions are met; an expired approval is not consent.

**Exit:** approval created through MCP-style call, approved through `resolve_attention`, effect happens once.

### Phase 7: Orchestrator engine and tick (3 days)

- `StageSpec` model: `OnEvent` and `OnTick` triggers, operation to call, argument builder, idempotency template, required components.
- Engine: read unprocessed events and tick-due records, call operations as caller `orchestrator` through the pipeline, skip stages for disabled tools, paused components or global pause.
- `core.tick`: process due schedules, expiry, watchdog sweep, retention, orchestrator events; answers inside 30 seconds and starts background work for the rest.
- Tick endpoint with a secret; catch-up for missed ticks.
- Manual override operations (skip a job, mark manually applied) as a documented extension point for Tool 2 and Tool 3.
- Tests: duplicate events cause one stage run; a stage of a disabled tool is skipped; tick finishes within the time limit on a loaded queue.

**Exit:** an `echo.event_a` triggers `echo.step_b` through the engine, once, even if the event is delivered twice.

### Phase 8: Adapters (4 days)

- REST: one route per operation generated from the registry; OpenAPI export; error mapping from outcomes.
- `worker_api`: `/worker/v1/register`, `claim`, `heartbeat`, `complete` with device-token auth.
- MCP: one server per plugin, a core server, and the `/mcp/all` gateway; tool naming (`tool_operation`), resources (`attention://open`, `settings://catalog`), prompts; Streamable HTTP mounted in the app.
- stdio MCP proxy that forwards to the cloud REST API.
- LLM function definitions exported to `generated/tools.json` (OpenAI-style and Anthropic-style).
- Optional CLI: `jhp run <operation> --json`.
- Token scopes for MCP and agent tokens.
- Contract tests: the same input through service, REST, MCP and function adapter returns the same envelope. CI fails on drift.

**Exit:** `echo` callable from curl, an MCP client, a function-calling script and the CLI with identical results.

### Phase 9: Mail, storage and LLM routing layers (4 days)

Only the interfaces and one working implementation each, because Tools 1, 3, 5 and 7 build on them.

- Mail layer: `mailbox_connections` service, secret lookup by `secret_ref`, IMAP read by UID cursor, move to Trash, SMTP send, header threading support, connection test. Failed or revoked password trips the mailbox breaker and raises the urgent reconnect item.
- Test against the real alert inbox and application mailbox: check Trash behaviour and message ids (an open question in Tool 1).
- Storage layer: provider interface with Supabase Storage implementation, upload, signed URL, delete; evidence retention hook. Drive left as a later option.
- LLM routing: Jev client interface with timeout, schema validation, confidence threshold in code and a rule-based fallback; local LLM task contract (input schema, output schema, validator) used by worker tasks.
- Component health entries for ALERT_MAILBOX, APPLICATION_MAILBOX, STORAGE, LLM_PROVIDER, JEV.

**Exit:** IMAP poll and SMTP send tested on the real accounts; a file stored and fetched; Jev stub returns structured output or falls back.

### Phase 10: Local worker client (4 days)

- Package `worker/` installable with `pip install jhp[worker]` (no SQLAlchemy, no DB credentials).
- Register with a device token, declare capabilities (browser, LLM) and concurrency.
- Loop: claim, run handler, heartbeat at a set interval, save checkpoint, complete.
- Handler map loaded from plugins' `worker/` folders; includes the `BACKUP_DATABASE` handler (weekly dump).
- Respect `active_hours`; stop cleanly on pause; resume from checkpoint.
- Offline behaviour: detect lost connection, back off, reconnect.
- Tests: kill the worker mid-task and verify lease expiry and resume; claim only matching capabilities.

**Exit:** worker runs an `echo` handler, survives a network drop, and produces a restorable database dump.

### Phase 11: Frontend shell (6 days)

- Auth stub and token handling (enforcement deferred, shape kept).
- Manifest endpoint `/api/platform/manifest` and dynamic navigation and lazy routes from plugin `frontend.json`.
- Top bar: global pause switch, worker status, Attention badge by tier, component warnings.
- Attention Center: list, filters, one-click actions, expiry and tier display.
- Settings screen generated from the catalog, grouped by tool, with defaults and validation messages.
- Health and workers page: components and breakers with resume, worker devices, mailbox connections.
- Audit timeline from `platform_events`.
- Operation Console: schema-driven forms for any operation, results shown as the envelope.
- Empty states and error states for each page.

**Exit:** with only `echo` enabled, every page works and the console can run all three `echo` operations including an approval round trip.

### Phase 12: Deploy, hardening, acceptance (4 days)

- Render: one web service with API, MCP, worker API, webhook route placeholder, tick, static frontend. Secrets in environment.
- Supabase: pooler settings with asyncpg prepared-statement cache off; connection limits.
- cron-job.org job calling `/tick` every 10 minutes with the secret; Healthchecks.io monitor (optional).
- Cold-start check: the first request after sleep; MCP client timeout guidance.
- Backups: first manual dump, weekly worker dump, one restore drill into a scratch database.
- Security pass: tokens hashed, device token revocation, scope checks, no secrets in logs.
- Load check: tick with a few hundred work items; claim contention with two workers.
- Run the acceptance checklist below; fix; tag `tool-0-v1`.

**Exit:** all acceptance tests pass on the real hosting.

---

## 4. Acceptance checklist

| # | Check | Passes when |
| --- | --- | --- |
| 1 | Migration | `alembic upgrade head` works from a clean baseline and from a database with data |
| 2 | Contract | Same envelope from service, REST, MCP, function adapter, CLI |
| 3 | Idempotency | Repeating any queued operation creates no new work item or effect |
| 4 | Approval gate | No caller can run an external-effect operation without the required approval |
| 5 | Pause | Global pause stops orchestrator work; manual calls still run through gates |
| 6 | Breaker | Three failures pause a component, user is notified once, only resume restarts it |
| 7 | Watchdog | Each of the three worker-stop states ends in the right status; repeat sweep changes nothing |
| 8 | Unconfirmed | An attempted send is never re-queued |
| 9 | Orchestrator | Duplicate events cause one stage run; disabled tool stages are skipped |
| 10 | Tick | Finishes inside 30 seconds and catches up after a missed tick |
| 11 | Worker | Resumes from checkpoint after reconnect; no DB credentials on the machine |
| 12 | Mail | IMAP read, move to Trash and SMTP send verified on the real mailboxes |
| 13 | Frontend | Navigation built from manifests; Attention, Settings, Health, Audit, Console work |
| 14 | Backup | Weekly dump restores into a scratch database |
| 15 | Standalone | App runs with only `echo` enabled, and later with only Tool 1 enabled |

---

## 5. Risks and how the plan handles them

| Risk | Handling |
| --- | --- |
| Free-tier limits changed since the notes (Render, Supabase, cron-job.org) | Re-check in Phase 0; the one-process layout can split into services later |
| Render cold start (about a minute) breaks MCP or webhook clients | Generous timeouts, health ping, tick traffic keeps it warm (check host terms) |
| Revision 0002 is large and has enum changes | Hand review, scratch-database rehearsal, dump before the real run |
| App password or IMAP behaviour differs from assumption | Test real accounts in Phase 9, before Tool 1 starts |
| Jev access and pricing unverified | Interface plus rule-based fallback; no dependency in Tool 0 |
| Scope creep into tool logic | Only the `echo` plugin in Tool 0; real tools start after the exit demo |
| Single developer, long plan | Every phase ends with a demo; Phases 9 and 11 can be trimmed to minimum viable if time is tight |

### If time is short: minimum cut

Keep Phases 1 to 8, the minimal worker from Phase 10, and a reduced shell (Attention, Settings, Health) from Phase 11. Defer the Operation Console polish, CLI, stdio proxy and storage layer. Tool 1 can then start, because it needs only the registry, queue, settings, mail layer and Attention Center. Keep the mail layer from Phase 9 in the cut since Tool 1 depends on it.

---

## 6. What Tool 1 needs from Tool 0 before it starts

| Needed | From phase |
| --- | --- |
| Operation framework, plugin loader, lint | 3 |
| `work_items` queue and watchdog (POLL_MAILBOX, QUARANTINED_EMAIL, FAILED_ITEM) | 4 |
| Settings catalog and `user_settings` | 5 |
| ALERT_MAILBOX breaker | 5, 9 |
| Attention Center for quarantined and failed items | 6 |
| Tick and orchestrator | 7 |
| REST and MCP adapters | 8 |
| IMAP read, move to Trash, cursor | 9 |
| Local worker for the LLM fallback | 10 |
| Shell to host the Jobs module | 11 |
