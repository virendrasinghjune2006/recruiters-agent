# Tool 3 recon

> Historical architecture snapshot. The legacy `backend/jhp` paths below are
> not current repository paths.

## What exists

- Tool 3 is a plugin under `backend/jhp/tools/application/`. The plugin contract lives in
  `jhp/core/plugin.py`: `ToolPlugin`, operation decorators, `StageSpec`, `WorkHandler`,
  event declarations, settings specs and the frontend manifest path.
- `jhp/core/registry.py` collects operations from a module. Operation names must start
  with the plugin id (`<tool>.<name>`); the loader lints this and several other rules
  before a tool can be enabled.
- `TOOLS_ENABLED` (default in `jhp/config.py`, documented in `.env.example`) drives the
  plugin loader. Tool 2 was `echo,qualification`; Tool 3 is now included.
- The pipeline (`jhp/core/pipeline.py`) validates input, enforces caller lists and scopes,
  checks enablement, pauses and breakers, resolves idempotency, applies the external-effect
  approval gate and then calls the handler. A handler may return an `Envelope`.
- Tool 2 owns `applications`, `application_events`, `resumes` and the handoff. It creates
  one `RUN_APPLICATION` work item and emits `APPLICATION_STARTED` from
  `qualification.start_application`. Tool 3 therefore *adopts* that open work item rather
  than creating a duplicate. Adoption also reuses Tool 2's event key to avoid an event
  loop.
- The queue (`jhp/core/services/work_queue.py`) owns work-item leases, checkpoints and the
  `UNCONFIRMED` status. A worker result is delivered to the cloud `on_result` callback.
- The worker (`worker/jhp_worker/`) maps `work_type` to a local handler. Tool 2 already
  registers `EXTRACT_JOB_FACTS`; Tool 3 registers `RUN_APPLICATION` through a lazy import
  so Playwright is only needed when a browser run happens.
- Revision 0002 already has the Tool 3 tables: `answer_bank`, `agent_runs`,
  `agent_actions`, plus `AnswerCategory` and `AgentRunStatus`. No new migration is needed.
- Tool 2's `applications` row provides `job_id`, `mode`, `method`, `application_url`,
  `selected_resume_id`, `reference_token`, status and timestamps. Tool 3 writes only its
  guarded fields (status, reference token, applied/outward times, events).

## Tool 3 design

- `engine/` holds pure rules: field mapping, plans, answer matching, review gate,
  confirmation, budget, email composition, failure policy and reformatting. `now` is
  injected by the service.
- `ports.py` defines immutable snapshots and the `Store` contract. `repository.DbStore`
  implements it with SQLAlchemy; `memory_store.MemoryStore` is the test/demo twin.
- `service.py` owns every workflow. It is deterministic, idempotent where it changes
  state, and returns typed schema objects or `Envelope` failures.
- `browser.py` is the only Playwright import point. `worker.py` is the local execution
  entry point; `mailbox.py` is stdlib SMTP/IMAP; `evidence.py` stores screenshots with a
  provider and external id.
- Browser runs have two phases. FILL fills, verifies and returns `ready_to_submit` with a
  checkpoint and evidence. The cloud may pause for review, then records
  `SUBMIT_ATTEMPTED` and requeues for SUBMIT. SUBMIT reopens, refills, verifies, clicks once
  and reports a confirmation or `unconfirmed`.
- Email runs are inline in the cloud. `SEND_ATTEMPTED` is recorded before SMTP; a
  `Message-ID` is the confirmation; an ambiguous SMTP failure is `UNCONFIRMED` and never
  retried automatically.

## Platform gaps found

- No general cloud work runner exists in this repository. Email is executed inline, and
  browser work waits for the local worker. A production cloud runner must dispatch
  `RUN_APPLICATION` and invoke `ingest_worker_result`.
- The operation lint requires the plugin id prefix, so the answer bank operations are
  registered as `application.answer_bank.*` rather than `answer_bank.*` (see
  `core_requests.md`).
- The core pause/breaker service was not modified. Tool 3 records health through the
  queue and application status, and leaves a health-breaker adapter slot documented for
  the platform.
