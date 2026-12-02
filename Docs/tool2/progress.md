# Tool 2 progress

## Phase A — Recon
- Read Tool 0 core, services, models, migrations and tests.
- Saved recon in `recon.md`, assumptions in `assumptions.md`, requests in
  `core_requests.md`, and the design appendix in
  `docs/Tool_2_Qualification_Decision.md`.

## Phase B — Engine
- Pure, injectable modules in `jhp/tools/qualification/engine/`: `types`, `text`,
  `experience`, `skills`, `prefilter`, `scoring`, `reasons`, `resume_select`,
  `path_detect`, `mode`, `limits`, `start_checks`, plus `skills_synonyms.json`.
- No database, network, wall clock or randomness; `now`/`rng` are injected.

## Phase C — Ports and stores
- `ports.py` protocols (`JobReader`, `CompanyReader`, `Store`) with immutable snapshots
  and read-only SQL adapters. No Tool 1/4 model is imported.
- `repository.DbStore` and `memory_store.MemoryStore` implement the same contract.
- Writes to `jobs` are restricted to `extracted_facts` and the `match_score` cache.

## Phase D — Qualification service
- `service.py`: prefilter, fact ingest, full scoring, match storage/versioning,
  overrides, preferences, resumes, rescoring and summary.

## Phase E — Application decision
- One Application per candidate/job, mode decision, resume selection, approval and
  manual work items, scheduling, start checks, Tool 3 handoff, expiry and requeue.

## Phase F — Operations
- 29 namespaced operations in `operations.py`, generated from one registry.
- Decision operations are limited to `frontend`/`telegram`; MCP/LLM can read and
  propose but never decide. Extraction is queued with an idempotency key.

## Phase G — Plugin manifest
- `plugin.py`: 13 stages, worker work handler, settings, MCP spec, summary operation and
  frontend path. `lint_plugin(plugin) == []`.

## Phase H — Frontend contract
- `frontend.json` + `frontend.md` describe the screens and the operations they call (no
  React source is invented against a missing shell; see assumptions A18).

## Phase I — Tests
- `jhp/tools/qualification/tests/`: `conftest`, `test_engine`,
  `test_service_qualification`, `test_application_decision`, `test_plugin_contract`.

## Phase J — Verification and audit
- Checks (run from `backend/`):
  - `python -m pytest jhp/tools/qualification/tests -q` → 131 passed
  - `python -m ruff check jhp\tools\qualification` → clean
  - `python -m mypy jhp\tools\qualification --follow-imports=silent` → clean
    (32 source files).
- Full-repo `python -m mypy jhp` reports pre-existing errors in shared
  `jhp/core/services/*` (`events.py`, `settings.py`, `work_queue.py`, `attention.py`).
  Core edits are out of scope, so the Tool 2-scoped command above is the green gate.
- Late audit fixes:
  - `worker.validate_facts` now accepts the `extraction_method` metadata, so a real
    worker result round-trips through `ingest_extracted_facts` (previously rejected).
  - Stage 1 `UNSURE` now emits `JOB_PREFILTER_UNSURE` and queues Stage 2, so
    "unsure continues to Stage 2 once data is available" holds.
  - The queued `EXTRACT_JOB_FACTS` payload now carries `title`, `description` and
    `enrichment_state`, so the local worker needs no database access.
  - The Stage 2 "enough data" guard (`qualification.min_description_chars`) is enforced:
    thin jobs return `RETRY`, and after `qualification.stage2_wait_hours` they are listed
    as an `ATTENTION_QUESTION` review item.
- Backend suite note: after the merge and the worker-gap fix, the combined suite
  (`pytest backend/tests backend/jhp/tools/qualification/tests -q`) is green
  (189 passed). Earlier intermittent failures were stale shared-Postgres state and
  did not involve Tool 2.
- No `git` repository exists in the workspace, so all work is written in place
  (assumption A1); there are no separate commits to regenerate.

## Merge into the platform
- `TOOLS_ENABLED` now defaults to `echo,qualification`; the plugin loads on startup
  and the manifest exposes all 29 operations.
- Qualification tests are part of the main suite:
  `python -m pytest backend/tests backend/jhp/tools/qualification/tests -q` →
  190 passed.
- `tzdata` is a runtime dependency so the pacing time zone resolves on Windows and
  slim Linux images.
- CI runs ruff and scoped mypy on the tool; `make check` includes both.
- `DbStore` read paths were smoke-tested against the migrated Postgres schema.
- The qualification tests use `MemoryStore`; the API call
  `POST /api/operations/qualification.summary` was verified against the real
  database through the normal pipeline.
- Merge fix: `worker.run_extract_job_facts` now accepts the shared worker handler
  contract `(payload, checkpoint)`; a regression test calls it the way the local
  runner does.
- Worker gap closed: `jhp_worker` registers `EXTRACT_JOB_FACTS` and lazily calls
  the qualification extractor. On the cloud side, `core.complete_work` looks up
  the plugin's `WorkHandler.on_result` and ingests the result. Exceptions requeue
  with `RESULT_INGEST_FAILED`; a domain-failure `Envelope` from the callback
  (for example `RETRY` + `NOT_ENOUGH_DATA` for a thin job) requeues with that
  outcome/code instead of leaving the item `COMPLETED`. `tests/test_worker_dispatch.py`
  covers registration, the two-argument contract, successful ingest, outcome
  skip, exception requeue and domain-failure requeue.
- A queued operation can declare `queue_payload=`; the pipeline runs it before
  creating the work item. Qualification uses it to copy `title`, `description`
  and `enrichment_state` from the job, so the local worker truly needs no
  database access even when an operator calls with only `job_id`.
- Real-worker smoke test: a job with a 570-character description stored its
  extracted facts and emitted `JOB_FACTS_READY`; a thin job stayed `PENDING` with
  `RETRY` / `NOT_ENOUGH_DATA` and stored no facts.
