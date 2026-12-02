# Tool 2 recon

> Historical architecture snapshot. The current implementation uses `Backend/`
> and `Backend/job_intelligence/`; the legacy `backend/jhp` paths below are kept
> only as historical evidence.

Date: 2026-10-19

## Repository reality

The repository currently contains **Tool 0 only**. The following things assumed by the
build brief do **not** exist yet:

| Expected | Found |
| --- | --- |
| `backend/jhp/core/operations/` package | Flat modules: `core/registry.py`, `core/pipeline.py`, `core/envelope.py`, `core/context.py` |
| `core/events/`, `core/queue/`, `core/settings/`, `core/attention/`, `core/approvals/`, `core/health/`, `core/storage/`, `core/llm/`, `core/mail/` | Implemented as `core/runtime.py` protocols plus `jhp/core/services/*.py` |
| `backend/jhp/tools/job_scraping/` | Absent |
| `backend/jhp/tools/company_intel/` | Absent |
| Local worker runtime (`worker_api`, `worker/` package) | Absent (only `WorkerDevice`/work-item tables and queue methods exist) |
| REST / MCP / function-calling adapters | Absent |
| `frontend/` shell, generated TS client | Absent |
| `Makefile`, CI config, `import-linter` config | Absent |
| Git repository / worktrees | Absent (no `.git`) |

## Actual Tool 0 contracts

### Plugin

`jhp.core.plugin.ToolPlugin` fields:

```python
id: str
number: int
title: str
operations: list[Operation]
events: list[EventType]
stages: list[StageSpec]
work_handlers: list[WorkHandler]
settings: list[SettingSpec]
components: list[str]
summary_operation: str
frontend: Path | None
mcp: McpSpec
```

- `EventType(name, subject_type=None, description="")`
- `StageSpec(id, trigger, call, args=None, idempotency=None, requires_components=(), description="")`
- `OnEvent(event)` / `OnTick(due)`
- `WorkHandler(work_type, runs_on="cloud", fn=None, target=None, description="")`
- `SettingSpec(key, area, type, default, choices, minimum, maximum, tool_id, group, description)`
- `McpSpec(expose="all" | "read_only" | sequence, prompts=[], resources=[])`
- `PluginLoader.load([tool_id])` imports `jhp.tools.<id>.plugin` and expects a module
  attribute named `plugin`; `lint_plugin` enforces namespacing, callers, queued work
  type + idempotency, summary flag, setting defaults and enum choices.

### Operation

`jhp.core.registry.operation(...)` keyword arguments:

```python
name, input, output=None, mode="sync"|"queued", effect="read"|"write"|"external",
callers=(), scopes=(), work_type=None, idempotency=None, requires_components=(),
summary=False, description=None
```

Handlers are `async def handler(ctx, payload) -> BaseModel | Envelope | dict | ...`.
`collect_operations(module)` scans module globals for `__jhp_operation__`.

Pipeline order: lookup → input validation → caller check → scopes → tool enablement →
automation pause / breakers → idempotency → approval gate → queued enqueue or handler →
audit → envelope. `CallContext.services` is the `Runtime` and is set by the pipeline.

### Envelope

`Envelope.success(data=...)`, `Envelope.failure(code, message)`,
`Envelope.pending_approval(work_item_id)`, `Envelope.problem(outcome, code, message, ...)`.
`Outcome = RETRY | NEEDS_INPUT | NEEDS_REVIEW | MANUAL | FAILED | UNCONFIRMED`.

### Callers

`Caller = FRONTEND | LLM | MCP | ORCHESTRATOR | TELEGRAM | SCHEDULER | WORKER | CLI`.
`Caller.is_manual` is true only for `FRONTEND | TELEGRAM | CLI`; the global pause blocks
every other caller.

### Runtime services available to a handler

`ctx.services` = `Runtime(registry, tools, pause, breakers, idempotency, approvals,
queue, events)`. It has **no settings service, session factory or storage layer**. Tool 2
therefore owns a lazily-built database store (`repository.DbStore`) that uses
`jhp.db.session.session_factory()` and the core `SettingsService`, and exposes a
`MemoryStore` for tests and standalone operation.

### Orchestrator

`Orchestrator._run_stage` calls the stage operation with caller `ORCHESTRATOR` and
`candidate_profile_id` copied from the event. Tick stages get no candidate; Tool 2 tick
operations accept an optional `candidate_profile_id` in their payload and fall back to the
event/context. Stage `idempotency` is **not** used by the orchestrator; operation-level
idempotency and Tool 2's own hash/unique guards provide idempotence.

## Actual models (revision 0002)

`jhp/tools/qualification/models.py` already contains every Tool 2 table and column
(shared candidate/profile tables live in `jhp/core/models/`):

- `JobMatch` (`job_matches`): candidate, job, stage, decision, score, breakdown, reasons,
  rules_version, inputs_hash, selected_resume_id, created_at;
  `UNIQUE(candidate_profile_id, job_id, stage, inputs_hash)`.
- `Application` (`applications`): mode, method, status, URL, resume, match_score, notes,
  `UNIQUE(candidate_profile_id, job_id)`.
- `ApplicationEvent`: type, from/to status, source, description, metadata, created_at.
- `Resume`: file metadata, tags (`skill_tags`, `role_tags`), `is_default`.
- `CandidatePreference`: roles, locations, remote, employment types, salary, minimum
  match score, tolerance, salary mode, excluded words/companies.
- `AutomationSetting`: auto-apply, thresholds, daily cap, application mode, global pause.
- `UserSetting`: JSON key/value store.
- `WorkItem`: the queue and Attention Center (`ATTENTION_APPROVAL`, `MANUAL_APPLY`).
- `Job.extracted_facts` and `Job.match_score` exist.

`jobs` has **no `application_url` column**. The only URL available in the frozen schema is
`job_sources.source_url`. Tool 2 therefore reads the first active `JobSource.source_url`
as the application URL, and detects an email application from the description.

`companies.company_type` exists and is read when present. There is no Tool 4 facade; the
`CompanyReader` port falls back to this core column and returns unknown when absent.

## Consequences for this build

1. No git worktree can be created (no repository). All work is written in place under the
   allowed Tool 2 paths.
2. No worker runtime exists. Tool 2 declares `EXTRACT_JOB_FACTS` as a worker work handler
   and ships a pure worker function; it also ships a cloud-side handler function for the
   runner that will later receive the worker result.
3. No REST/MCP/function adapters exist. The Operation Registry is the single source, so
   the manifest is adapter-ready; contract tests exercise service, registry/operation
   metadata and in-process pipeline envelopes instead of absent HTTP adapters.
4. No frontend shell exists. Tool 2 ships `frontend.json` and a self-contained module
   manifest/screens description, but no React build can be type-checked in this repo.
5. No `Makefile`. Verification uses the repo's actual tooling: `ruff`, `mypy`, `pytest`.
