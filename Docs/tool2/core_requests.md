# Tool 2 core requests

No core files were modified. These are the minimal changes that would remove the
workarounds documented in `assumptions.md`.

## CR1. Expose persistence to plugin handlers

**Why:** `CallContext.services` is a `Runtime` with registry, queue, events, approvals,
pause and breakers only. A plugin that owns data (Tool 2) must build its own session
factory and store.

**Minimal change:** add an optional `store`/`services` mapping or a
`runtime.sessions: async_sessionmaker` field, set in `build_platform`, so plugins can
obtain a session factory instead of importing `jhp.db.session` directly.

## CR2. Add a mailbox send counter

**Why:** the 30/day mailbox ceiling is defined in Tool 0 but not queryable.

**Minimal change:** expose `runtime.mailbox.sent_today(candidate_profile_id)` or a
`MailboxSendLog` query service. Tool 2 currently counts scheduled EMAIL applications
against a Tool 2 setting.

## CR3. Add `application_url` to `jobs` (or expose it through Tool 1)

**Why:** the frozen `jobs` table has no application URL; Tool 2 reads
`job_sources.source_url`.

**Minimal change:** either add `jobs.application_url` in a future revision or have Tool
1's public `queries` facade return the best application URL.

## CR4. A settings-changed / preferences-changed event

**Why:** re-evaluation should be event-driven. Tool 0 does not define one.

**Minimal change:** emit `CANDIDATE_PREFERENCES_CHANGED` / `SETTINGS_CHANGED` after a
settings write. Tool 2 already declares stages for both names and also re-scores inline
from `set_preferences`.

## CR5. A cloud-runner callback for worker results

**Why:** there is no worker runner in this repository, so nothing invokes
`handlers.extract_job_facts` after a worker uploads facts.

**Minimal change:** on worker completion, dispatch the cloud handler for the work type
with the stored payload plus the worker `result`. Tool 2's handler is ready for that
shape.

## CR6. Frontend shell and generated client

**Why:** the brief's frontend deliverable requires a shell, generated TS client and test
runner, none of which exist.

**Minimal change:** land the shell described in `Platform_Application_Architecture.md`
and run `make gen`. Tool 2's `frontend.json` already names the screens and operations.

## CR7. A "waiting since" timestamp for thin jobs

**Why:** Stage 2 defers thin jobs and lists them for review after
`qualification.stage2_wait_hours`. With no scheduler, Tool 2 measures the wait from
`jobs.updated_at` (falling back to `posted_at`), which moves whenever any field changes.

**Minimal change:** expose a `jobs.discovered_at`/`first_seen_at` column (or have Tool 1
set `jobs.updated_at` only for content changes), so the wait measures discovery age
rather than last edit.
