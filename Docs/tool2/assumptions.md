# Tool 2 assumptions

Each entry records the decision, why, and how to change it.

## A1. No git repository / worktree

The workspace has no `.git`. The brief's worktree/branch rules cannot be followed.
All work is written in place under the allowed paths. If the repository is initialised
later, move these files to a `tool2-qualification` branch.

## A2. Absent Tool 1 / Tool 4 facades

`ports.JobReader` and `ports.CompanyReader` are protocols. `SqlJobReader` and
`SqlCompanyReader` read the shared core tables read-only; no Tool 1 or Tool 4 model is
imported. When Tool 1 exposes a public facade, build it inside `DbStore` behind the
`JobReader` protocol and return the same `JobSnapshot` shape. Scoring treats company type
as unknown and neutral when Tool 4 data is absent.

## A3. Application URL

The frozen `jobs` table has no application URL. Tool 2 uses the first active
`job_sources.source_url` (preferring `COMPANY_WEBSITE`, then other platforms), or an
email address found in the description. Change it in `ports._job_snapshot`.

## A4. Settings storage

Core `SettingsService` is used for `user_settings` and for scalar
`candidate_preferences` / `automation_settings` columns. JSON preference fields
(`preferred_roles`, `preferred_locations`, `employment_types`,
`preferred_company_types`) are not SettingSpec scalars, so `DbStore` reads/writes the
`candidate_preferences` row directly. This is still through Tool 2's repository, not
raw SQL in operations.

Enum setting values are stored with the database's uppercase values (`SOFT`, `HARD`,
`APPROVAL_REQUIRED`). API inputs accept either case and normalise to uppercase.

## A5. Review band and weights

`qualification.review_band` defaults to 10 points. `qualification.scoring_weights`
defaults to `{"role_fit": 30, "skills_overlap": 30, "experience_fit": 15,
"location": 15, "other": 10}` and must sum to 100 (validated on read and write).

## A6. Salary

`salary_mode=SOFT` is the default. Hard mode only disqualifies when **both** the job
salary and the candidate minimum are known. An unstated salary always passes.

## A7. Experience

`candidate_profiles.total_experience_years` is converted to months. Ranges use their
minimum ("0-2 years" → 0). A job minimum above candidate + tolerance is a hard
disqualifier. Tolerance defaults to 6 months.

## A8. Stage 2 "enough data"

A job is extractable when its description has at least
`qualification.min_description_chars` (default 400) characters or its enrichment state is
`ENRICHED`. The threshold is a `user_settings` key. The local worker has no database or
settings access, so the cloud ingest (`service.ingest_extracted_facts`) enforces the
guard: a thin job returns `RETRY` (Tool 0's retry/backoff applies) until
`qualification.stage2_wait_hours` (default 48) have passed since the job was last
updated, after which it is listed as an `ATTENTION_QUESTION` review item instead of
retrying forever.

## A9. Extraction fallback

`worker.extract_facts_from_text` validates the LLM schema. Invalid output is retried
once. If the LLM is unusable (`LlmUnavailable`) the rule-based keyword extractor is used
and the facts record `"extraction_method": "keyword_fallback"`. If the worker is offline
the `EXTRACT_JOB_FACTS` work item simply stays queued (Tool 0 owns catch-up).

## A10. Extraction persistence and events

The local worker never touches the database. The enqueued `EXTRACT_JOB_FACTS` payload
carries `job_id`, `title`, `description` and `enrichment_state`, so the worker can
extract without any query. `handlers.extract_job_facts` is the cloud-runner callback that
persists worker output to `jobs.extracted_facts` and emits `JOB_FACTS_READY`. In this
repository no runner exists, so tests call the handler and
`service.ingest_extracted_facts` directly. A job that passes Stage 1 emits
`JOB_PREFILTER_PASSED`; an unsure job emits `JOB_PREFILTER_UNSURE`, and both queue
extraction so "unsure continues to Stage 2 once data is available".

## A11. One Application per job, and walk-ins

Uniqueness is enforced by the database constraint and by `MemoryStore`'s lock. A walk-in
job returns `skipped=True` and creates **no** Application (Tool 6 owns it).

## A12. No resume

The Application is created (status `QUALIFIED`, mode `APPROVAL_REQUIRED`) together with an
`ATTENTION_QUESTION` work item asking for a resume. Start checks also refuse to run until
a resume exists. This keeps the job visible instead of silently dropping it.

## A13. Manual applications and limits

Manual applications (mode `MANUAL` or method `JOB_PLATFORM`) are excluded from the daily
automated cap. A separate `qualification.portal_application_cap` (default 5) is recorded
for the future portal path; no portal browser automation is built.

## A14. Mailbox ceiling

Tool 0 has no mailbox send counter exposed in this repository. Tool 2 uses
`qualification.mailbox_daily_ceiling` (default 30) and counts email applications scheduled
today. Approved email applications are prioritised over auto ones when the ceiling binds.
When Tool 0 exposes a counter, replace `DbStore.count_email_scheduled_today`.

## A15. Scheduling and "next allowed slot"

`schedule_applications` records an `APPLICATION_SCHEDULED` application event with
`scheduled_for`. `start_application` starts due applications. The daytime window defaults
to 09:00–19:00 in the candidate's timezone (`qualification.timezone`, default
`Asia/Kolkata`), and the gap is uniform random between
`qualification.pacing_gap_seconds.min_seconds` and `.max_seconds` (default 120–600).
Overflow waits for the next window and is never dropped unless the job closes.

## A16. Approval expiry

Core setting `approval_expiry_days` (default 7) is used. An expired approval is **not**
consent: the attention item is resolved `EXPIRED` and the Application becomes
`NOT_PURSUED`. `requeue_application` only works while the job is still open.

## A17. Preferences changes trigger re-scoring

Tool 0 does not emit a settings-changed event in this repository. `set_preferences`
calls `rescore_open_jobs` inline. The plugin manifest also declares stages for
`CANDIDATE_PREFERENCES_CHANGED` and `SETTINGS_CHANGED` if a future Tool 0 emits them.

## A18. Frontend

There is no frontend shell, package manager, generated client or test runner. Tool 2
ships `frontend.json` plus `frontend.md` describing the seven screens and the operations
each uses. React source is intentionally not invented against a non-existent client.

## A19. Absent core changes

No core file is modified. Requests that would improve integration are listed in
`core_requests.md`.
