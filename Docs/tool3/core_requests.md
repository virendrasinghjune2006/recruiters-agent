# Tool 3 core requests

Tool 3 does not edit `jhp/core/**`, Tool 1, Tool 2 internals, the worker core or existing
migrations. The following platform changes are needed to remove the remaining gaps.

1. **Answer-bank operation namespace.** `lint_plugin` requires every operation to start
   with its plugin id. That makes the requested names `answer_bank.list`,
   `answer_bank.upsert` and `answer_bank.delete_answer` invalid, so Tool 3 currently
   registers `application.answer_bank.*`. Either allow an operation to declare a
   non-plugin prefix in `Operation`/`lint_plugin`, or confirm the prefixed names are the
   public contract. The frontend manifest and tests already use the prefixed names.
2. **Cloud work runner.** There is no generic runner that claims `READY`/`PENDING` work
   items and executes cloud handlers, nor one that dispatches `RUN_APPLICATION` to a local
   worker. Email is inline and browser work waits for the worker. A production runner
   should claim by capability (`browser`) and call
   `handlers.ingest_run_result(ctx, result)` on completion.
3. **Tool 2 handoff timing.** Tool 2 emits `APPLICATION_STARTED` after inserting the work
   item. Tool 3 adopts it; a `PAYLOAD_NOT_READY` result is retried. A platform transaction
   that inserts the item before emitting the event would remove the race entirely.
4. **Worker capability advertisement.** The worker API should expose which local
   capabilities are installed (`browser`, `llm`) so cloud dispatch can avoid sending
   `RUN_APPLICATION` to a worker without Playwright. Tool 3 reports a retryable failure
   and falls back to manual today.
5. **Evidence retention job.** `application.evidence_retention_days` is registered, but no
   scheduler deletes expired evidence. A platform retention job should call the evidence
   provider; Tool 3 only writes evidence.
6. **Health breaker wiring.** Tool 3 does not have a formal health-service protocol. The
   platform should expose a typed `ctx.services.health.record_failure("APPLICATION", ...)`
   so repeated browser crashes pause the component globally rather than only per run.
7. **Shared mailbox secret resolution.** `SmtpImapMailbox` reads secrets from environment
   variables named by `secret_ref`. If the platform adds a secret manager, it should be
   injected rather than read from `os.environ` inside the adapter.
8. **Generated artefacts.** `generated/tools.json`, `generated/manifest.json` and
   `generated/openapi.json` must be regenerated after enabling the plugin in an environment
   with the full dependency set. They were regenerated after the final operation list.
9. **Worker lease expiry after a submit click.** Tool 3 records `SUBMIT_ATTEMPTED` before
   it requeues the SUBMIT phase and never retries a worker result that may have submitted.
   The queue must also treat a lease expiry or worker crash during that phase as
   `UNCONFIRMED`, not as a normal retry, or a second click is possible. The queue currently
   has no per-work-type terminal policy for this.
10. **Interactive sign-in and captcha.** A pause closes the browser and checkpoints the run.
    A page that needs a human sign-in cannot be completed through the current worker API
    (there is no live browser control or credential handoff). A local interactive session
    or a credential/vault flow is needed before those pauses can be resumed reliably.
11. **Evidence file transport.** Screenshots are returned as base64 in the worker result.
    Large forms can exceed a worker response limit. A signed upload URL or evidence
    provider handshake would avoid embedding binary data in the queue result.
