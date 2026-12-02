# Tool 3 progress

## Phases completed

1. **Recon** — plugin contract, registry, pipeline, queue, orchestrator ticks, settings,
   Tool 1/2 models, revision 0002 and the worker path. Documented in `recon.md`.
2. **Engine** — 11 files under `engine/`: types, answers, fields, plan, budget, review
   gate, confirmation, email template, failures, reformat, exports. Deterministic, no
   network access.
3. **Ports and adapters** — snapshots/`Store` protocol, `DbStore`, `MemoryStore`,
   `schemas.py`, settings, events, evidence, SMTP/IMAP mailbox, Playwright session,
   LLM boundary and prompts.
4. **Service** — run validation/adoption, browser queue, review gate, submit dispatch,
   worker-result ingestion, email send/ambiguity, questions, answer bank, resume, approve,
   cancel, manual, unconfirmed resolution, pauses, summary, watchdog, job closure.
5. **Operations and plugin** — every required operation plus `application.create`, the
   internal `application.watchdog`/`application.job_closed` stages, caller restrictions,
   frontend manifest, MCP spec and worker handler.
6. **Worker integration** — `RUN_APPLICATION` registered in
   `worker/jhp_worker/handlers.py`; Playwright remains optional and lazy.
7. **Integration** — `application` added to `TOOLS_ENABLED` defaults and `.env.example`;
   Makefile test/typecheck targets include Tool 3; pytest testpaths include its tests.
8. **Documentation** — `recon.md`, `assumptions.md`, `core_requests.md`, this file,
   `frontend.md`.

## Tests and checks

Run from `backend/`:

- `python -m ruff check jhp/tools/application ../worker` — passed.
- `python -m ruff format --check jhp/tools/application ../worker` — passed.
- `python -m mypy jhp/tools/application --follow-imports=silent` — passed.
- `python -m pytest jhp/tools/application/tests -q` — 45 passed.
- `PYTHONPATH=../worker python -m pytest tests jhp/tools/qualification/tests
  jhp/tools/application/tests -q` — 235 passed.

The worker package is not installed in the base backend environment, so the combined
suite needs `PYTHONPATH=../worker` or `make install-worker`; this is the existing
environment assumption, not a Tool 3 failure.

## Known limits

- No cloud work runner exists; email runs inline and browser runs wait for the local
  worker.
- Playwright and SMTP/IMAP are exercised through fakes in tests; real credentials and a
  browser binary are environment prerequisites.
- The operation lint forces `application.answer_bank.*` names (see `core_requests.md`).
- Evidence retention has no scheduled deletion job.
- The queue has no per-work-type terminal policy for a worker that crashes after the
  SUBMIT click. Tool 3 never retries a possible submission itself, but a lease retry
  could re-run that phase until the queue treats it as `UNCONFIRMED` (`core_requests.md`).
- A login or captcha pause closes the browser; resuming needs an interactive local
  session or a credential handoff that this repository does not provide.
- No `.git`; all changes are uncommitted by design.
- Generated `tools.json`, `manifest.json` and `openapi.json` include the final operation
  names (`application.answer_bank.*` and no stale answer-bank aliases).
