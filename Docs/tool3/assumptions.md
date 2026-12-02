# Tool 3 assumptions

1. **No git, no worktrees.** The repository has no `.git` directory, so all Tool 3 changes
   are written directly in the workspace and remain uncommitted. Integration is in place
   rather than merged from a branch.
2. **Revision 0002 is the schema.** `answer_bank`, `agent_runs`, `agent_actions`,
   `AnswerCategory` and `AgentRunStatus` already exist. Tool 3 adds no migration.
3. **Tool 2 owns application creation.** `application.create` is an operator convenience
   for an existing `job_id`; it cannot invent a job because `applications.job_id` is NOT
   NULL. Normal flow is Tool 2 qualification → `READY_TO_APPLY`.
4. **`application.run` is synchronous and cloud-side.** It validates the approved
   application, adopts or creates the work item, and either queues the browser phase or
   executes the email path immediately. There is no cloud browser runner in this repo.
5. **Tool 2's open item is adopted.** Tool 2 creates `RUN_APPLICATION` with
   `qualification:run_application:{app_id}:attempt:{n}` and emits `APPLICATION_STARTED`.
   Tool 3 finds that item, enriches its payload and moves it to `WAITING_FOR_WORKER`. A
   `PAYLOAD_NOT_READY` retry covers the small claim race; Tool 3 does not emit a second
   start event for the same attempt.
6. **Operation namespace follows the core lint.** The spec names `answer_bank.list`,
   `answer_bank.upsert` and `answer_bank.delete_answer`, but `lint_plugin` rejects any
   operation not prefixed with the plugin id. Tool 3 therefore registers
   `application.answer_bank.*`; the core request to relax the lint is recorded in
   `core_requests.md`.
7. **Submit and send are never caller-controlled.** `application.run` only prepares a run.
   A browser submit is released by the review gate (auto-apply, mode and first-N form
   type counters); an email send follows the same review rule. The actual click/send is
   recorded, not parameterised by the caller.
8. **Two-phase browser execution.** FILL returns `ready_to_submit`; review may pause; the
   cloud records `SUBMIT_ATTEMPTED` before SUBMIT. SUBMIT reopens the page and deterministically
   refills it from approved facts, reusable answers, job-specific answers and review
   corrections; the checkpoint is evidence and context, not a source of new facts. It
   clicks once. No confirmation becomes `UNCONFIRMED`; a possible submit is never retried
   by Tool 3.
9. **Email is cloud-side.** `mailbox.py` uses stdlib SMTP/IMAP and environment secrets.
   `Message-ID` is the proof. `SEND_ATTEMPTED` is written before the send. An SMTP
   dialogue that fails after the message may have left is `UNCONFIRMED`, never resent.
10. **Reference tokens.** An `applications.reference_token` is generated and persisted when
    absent so replies can be matched. It is included in the body and the
    `X-JHP-Reference` header.
11. **Answer reuse.** Only `reusable` answers are considered globally. Job-specific answers
    (including review corrections) live on the run payload and match exactly; they never
    leak to another job. Sensitive categories are flagged and default to the secure link.
12. **Review counters.** `application.form_type_counters` starts empty. The first five
    successful applications per form type require review. A failure resets that form type
    to zero. Force review also applies when `mode != AUTO` or `auto_apply_enabled` is false.
13. **Pauses.** Questions, reviews and manual applications are work items with
    `status=WAITING_FOR_USER`; an ambiguous result is an `UNCONFIRMED` work item. A run
    may pause more than once in one attempt (for example a captcha before submit followed
    by another review), so each new pause gets its own round key; a duplicate worker
    callback updates the open row instead of creating another. Every pause checkpoints
    and closes the browser. The spec's short pause that keeps a browser open is simplified
    to a checkpointed retry.
14. **Manual mode.** `mode=MANUAL` creates `MANUAL_APPLY` and keeps `APPLICATION_STARTED`.
    `mark_manual_done` moves it to `APPLIED`. No browser is launched.
15. **Status mapping.** Start/queued → `APPLICATION_STARTED`; confirmed page/email →
    `APPLIED`; ambiguous → `UNCONFIRMED`; structural failure, cancel or an unanswered pause
    with no submit/send attempt → `NOT_PURSUED`. If an unanswered pause expires after
    `SUBMIT_ATTEMPTED` or `SEND_ATTEMPTED`, it becomes `UNCONFIRMED` instead of
    `NOT_PURSUED`. A manual row keeps `APPLICATION_STARTED` until the user reports back.
16. **Playwright is optional.** It is imported lazily only when a worker executes
    `RUN_APPLICATION`. `jhp[browser]` installs it; the worker reports a retryable browser
    failure (then manual fallback) when it is missing.
17. **Evidence.** The default is local filesystem storage under `var/evidence` with a
    provider and external id. Supabase and Google Drive are adapter slots; retention is a
    documented setting, and no deletion job exists in this repository.
18. **Settings fallbacks.** Tool 3 reads `maximum_daily_applications`, `auto_apply_enabled`
    and the mailbox ceiling through its store; it does not register duplicate settings.
    `DbStore` falls back to Tool 2/user settings when the owner tool is disabled.
19. **Reminders and Telegram delivery belong to Tool 7.** Tool 3 emits
    `APPLICATION_REMINDER` and exposes `application.summary`; it does not send chat
    messages itself.
20. **Health breakers are a platform service.** Tool 3 leaves an adapter slot through
    `ctx.services`; it does not edit `jhp/core/**`.
