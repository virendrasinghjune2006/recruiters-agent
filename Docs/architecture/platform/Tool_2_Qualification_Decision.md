## Tool 2: Qualification & Decision

Oct 18, 2026

### Tool overview

Tool 2 decides which discovered jobs are worth pursuing and how each one proceeds: it scores jobs against the candidate, picks the best resume, and decides between auto-apply, approval, manual or not pursued. It sits after Tool 1 (Job Scraping) and before Tool 3 (Application).

**Purpose.** Qualification gives every job a score, a decision and plain reasons. The apply decision turns a qualified job into an Application record with a mode, enforces limits and duplicates, runs the approval flow and the manual apply list, and hands approved work to Tool 3.

**Scope.** Prefilter and full scoring, resume selection, re-scoring, Application creation, path and mode classification, daily limits and pacing, duplicate prevention, approval and expiry, the manual apply list, start checks and handoff.

**Receives from other tools**
- From Tool 1 (Job Scraping): new jobs (with raw company name and posting fields), and job closure state.
- From Tool 4 (Company Intelligence): company type and research data, read when available. Tool 2 reads it but does not produce it.
- From the user: profile, skills, preferences, resumes, approvals and overrides.

**Hands over to other tools**
- To Tool 4: a prefilter-passed job triggers company research there.
- To Tool 3 (Application): approved or auto Applications that passed the start checks, as execution requests.
- To Tool 5 (Outreach & Messaging): submitted Applications, as a trigger for outreach.
- To Tool 6 (Walk-ins): jobs on the walk-in path are never handled here; they go to Tool 6.
- To Tool 7 (Telegram Notifications & Reporting): approval prompts to deliver, counts of pending approvals and manual items through the summary operation.

**Boundaries**
- Tool 2 does not fill or submit forms (Tool 3), does not send recruiter outreach (Tool 5), does not discover jobs or resolve companies (Tools 1 and 4), and does not deliver notifications (Tool 7).
- Qualification never uses anything unrelated to job fit (age, gender, religion and similar) in a score.
- Failure handling, retries, outcome vocabulary, the Attention Center, the approval and expiry model and the settings framework are defined in Tool 0 (Platform Core & Orchestrator). This tool describes only its own cases.

**Former workflow parts carried by this tool**
- Job Qualification and Candidate Matching (two-stage scoring, resume selection, re-evaluation).
- Application Decision (Application creation, paths, modes, limits, duplicates, approval, manual list, portal logins as a later path, start checks).

---

### Workflow: Qualification

#### Purpose and scope

Qualification decides whether a job is relevant to the candidate, with a score and plain reasons for every decision.

It does:
- Apply cheap hard rules to every new job (prefilter).
- Score jobs in full once enough data exists.
- Produce a decision (qualified, review or rejected), a per-factor breakdown and rejection reasons.
- Pick the best resume for a qualified job.
- Re-score open jobs when candidate data changes.

It does not (boundaries):
- Decide whether to apply or whether approval is needed (see the Application Decision workflow below).
- Open application pages or touch a browser.
- Use anything unrelated to job fit (age, gender, religion and similar) in a score.

#### Two-stage design

A free code-only prefilter runs first, so costly company research and deep analysis are spent only on jobs that survive it.

| Stage | When | Data used | Cost | Output |
| --- | --- | --- | --- | --- |
| 1. Prefilter | Right after discovery | Thin alert data: title, location, snippet | Code only, free | Pass, fail or unsure, with reasons |
| 2. Full qualification | After enrichment (and company research if available) | Full description, company, candidate data | One local LLM extraction plus code scoring | Score, decision, breakdown |

A job that passes Stage 1 is what triggers company research in Tool 4 (Company Intelligence), through the event JOB_PREFILTER_PASSED.

#### Inputs and triggers

Inputs: the job (and its enrichment), its company (read from Tool 4's data), the candidate profile, skills, preferences and resumes, and the automation settings (minimum match score, default 70).

Triggers
- Stage 1 runs on every new job after Tool 1 hands it over (and after company resolution in Tool 4 where the company is known).
- Stage 2 runs when a job passes Stage 1 and has enough data (after enrichment).
- Re-evaluation runs when candidate data, settings or job data change (see the re-evaluation section).

#### Stage 1 prefilter rules

Only information that is present can fail a job. A missing value never rejects it; it makes the result unsure.

| Rule | Fails when | Notes |
| --- | --- | --- |
| Role | Title matches none of the user's target roles, or contains an excluded word | Excluded words are a per-user list (excluded_role_words) |
| Location | Not in the user's locations and not remote when the user accepts remote | Per-user setting |
| Experience | Required minimum exceeds the user's experience plus the tolerance | See the experience rule below |
| Employment type | Does not match the user's accepted types | Full-time, internship and so on |
| Excluded company | Company is on the user's blocklist (excluded_companies) | |
| Salary | Below the minimum, only if the user set salary as a hard filter | Unknown salary never fails |

Results are pass, fail (with every failing reason saved) or unsure. Unsure continues to Stage 2 once data is available.

#### Stage 2 scoring

The LLM extracts facts and never gives a score; code computes the score from the facts. This keeps scores consistent and easy to debug.

**Step 1: extraction.** The local LLM reads the full description and returns structured fields: required skills, preferred skills, minimum years of experience, seniority, responsibilities summary, employment type. Anything not stated stays empty, and the output is schema-validated. Skills are mapped to canonical names (for example "ML" to machine learning). The result is stored in jobs.extracted_facts.

**Step 2: scoring.** Starting weights, tunable:

| Factor | Points | Basis |
| --- | --- | --- |
| Role fit | 30 | Title and responsibilities against target roles |
| Skills overlap | 30 | Share of required skills the candidate has; preferred skills count less |
| Experience fit | 15 | Full when within the candidate's experience, reduced up to the tolerance |
| Location or remote | 15 | Match with location or remote preference |
| Other preferences | 10 | Salary, company type and similar |

Hard disqualifiers override the score: experience beyond tolerance, excluded role or company, location mismatch, employment type mismatch.

#### Decision

- At or above the user's minimum match score (default 70): qualified.
- Within 10 points below it: review (listed for the user, not discarded).
- Otherwise: rejected, with reasons.

Every decision stores the per-factor points, the missing skills and plain-language reasons.

#### Missing information, experience and salary

- Unknown is not a fail. A missing value scores neutral and adds an unsure flag to the result.
- **Experience tolerance.** A job may ask for somewhat more experience than the candidate has. In the user's example, a candidate with 6 months of experience may apply to a job asking for 1 year, but not to one asking for more than 1 year. This is a per-user setting for how far above their experience a job may ask (experience_tolerance_months), and the default is 6 months. A range such as "0-2 years" uses its minimum.
- **Salary** is a per-user preference with three modes: ignore, soft (affects the score slightly) and hard (below the minimum is a disqualifier). The default is soft. In hard mode an unstated salary still passes, because absent information cannot disqualify.

#### Resume selection

- A user with one resume: it is the default and is always selected.
- A user with several: each resume is scored against the job using its skills and role tags, and the highest wins.
- If scores tie or all are weak, the user's default resume is used and the choice is flagged.
- The chosen resume and the reason are recorded, and the user can override it at the approval step (see the Application Decision workflow).

#### Re-evaluation and score versioning

Open jobs without an application are re-scored when something that affects the score changes.
- Candidate changes: preferences, skills, resumes or the minimum match score.
- Job changes: enrichment adds data to a stub job.
- Company changes: research updates the company type (in Tool 4).

Each score is a versioned snapshot, so earlier decisions stay visible. An application keeps the score it was created with, even if the job is later re-scored.

#### Decision points: code vs AI

| Decision | Owner | How |
| --- | --- | --- |
| Prefilter rules | Code | Preference comparisons |
| Extracting skills, experience and seniority from a description | AI (local LLM) | Structured extraction; empty when not stated; rule-based keyword fallback if the LLM is unavailable |
| Mapping skills to canonical names | Code | Synonym table; unknown skills kept as written |
| Score, bands and hard disqualifiers | Code | Fixed formula and thresholds |
| Reason text shown to the user | Templates (local LLM optional) | Built from the stored breakdown; adds no facts |
| Resume selection | Code | Tag and skill overlap |

#### Failures and human review

| Failure | Handling |
| --- | --- |
| Candidate profile or preferences incomplete | Hold qualification; ask the user to complete the profile (NEEDS_INPUT) |
| Job data too thin even after enrichment | Mark unsure and list for review (NEEDS_REVIEW) |
| LLM extraction invalid or empty | Retry once; then list for review with the reason |
| Local worker offline when extraction is needed | The EXTRACT_JOB_FACTS work item waits in the queue until the worker is back (see Tool 0, Pause, resume and catch-up) |
| Borderline score | Review bucket for the user |
| No resume available | Qualify the job but flag that a resume is needed |

The user can override any decision from the review list. The generic retry, lease and outcome rules are in Tool 0.

#### Idempotency and audit

- Scoring the same job against the same candidate data and rules always gives the same result, so repeating it creates no conflicting records.
- A new score is written only when an input changed, identified by a version of the inputs (inputs_hash).
- Each result stores the rules version, the extracted job facts, the per-factor points and the reasons, so any decision can be explained later.

#### Outputs, state changes and handoff

The output is a qualification result for each job: decision, score, breakdown, reasons and selected resume.

State changes
- A qualification result saved or versioned for the job (job_matches).
- A research request triggered in Tool 4 when a job passes Stage 1.
- No Application is created here.

Handoff to the Application Decision workflow: qualified jobs with score, reasons and recommended resume, plus the review list for user decisions.

#### Settings

| Setting | Default | Stored in | Area |
| --- | --- | --- | --- |
| Minimum match score to qualify | 70 | candidate_preferences.minimum_match_score | Tool 2, Qualification |
| Review band below the minimum | 10 points | user_settings | Tool 2, Qualification |
| Experience tolerance | 6 months | candidate_preferences.experience_tolerance_months | Tool 2, Qualification |
| Salary mode | soft | candidate_preferences.salary_mode | Tool 2, Qualification |
| Excluded role words | empty | candidate_preferences.excluded_role_words | Tool 2, Qualification |
| Excluded companies | empty | candidate_preferences.excluded_companies | Tool 2, Qualification |
| Scoring weights | 30 / 30 / 15 / 15 / 10 | user_settings | Tool 2, Qualification |

---

### Workflow: Application Decision

#### Purpose and scope

This workflow decides whether and how a qualified job proceeds to an application, so automation never applies to something it should not.

It does:
- Create the Application record for a qualified job.
- Classify the application path and choose a mode (auto, approval, manual or not pursued).
- Enforce daily limits, pacing and duplicate rules.
- Run the approval flow and expiry.
- Maintain the manual apply list.
- Run start checks, then hand over to Tool 3 (Application).

It does not (boundaries):
- Fill or submit forms (Tool 3).
- Re-score jobs (the re-evaluation section).
- Send recruiter outreach (Tool 5).
- Deliver approval prompts to Telegram (Tool 7 delivers them; this tool creates the approval item).

All rules here are deterministic code; no AI is involved in these decisions.

#### When an Application is created

An Application is created when the Qualification workflow marks a job as qualified, or when the user approves a job from the review list. Rejected jobs get no Application.

It is created with its decision already in its status (ready, needs approval, manual or not pursued), so nothing sits in limbo.

It holds: the user and canonical job, the score snapshot from qualification, the selected resume, the application URL, the application method and the mode. Every status change writes an immutable application event.

Status mapping to the schema (revision 0002): approval pending is QUALIFIED with mode APPROVAL_REQUIRED plus an ATTENTION_APPROVAL work item; READY_TO_APPLY means approved and ready; APPLICATION_STARTED means a Tool 3 run is active; NOT_PURSUED covers rejected, expired and disqualified; a portal-native manual application uses method JOB_PLATFORM with mode MANUAL.

#### Application paths

The path decides how a job can be applied to, and therefore which modes are possible.

| Path | Example | Phase 1A handling |
| --- | --- | --- |
| External form, no login | Company career page, Greenhouse, Lever | Eligible for Tool 3 (Application) |
| Apply by email | "Send your resume to hr@..." | Eligible; sent from the application mailbox over SMTP |
| Portal-native apply | LinkedIn Easy Apply, Naukri one-click | Manual list for now; automation comes later (see the portal logins section) |
| Walk-in | Drive at a venue | Tool 6 (Walk-ins), never Tool 3 |
| Unknown or unsupported | Odd forms, heavy captcha | Manual list with a direct link |

The path is detected by code from the application URL and the listing data.

#### Mode rules and thresholds

There are two score thresholds: the minimum score to qualify (default 70, from the Qualification workflow) and a higher auto-apply threshold (default 80). The auto-apply threshold is a per-user setting (automation_settings.minimum_apply_match_score).

| Mode | When |
| --- | --- |
| Auto | Auto-apply is on, the score is at or above the auto-apply threshold, the path is supported, a resume and a valid URL exist, and daily limits allow it |
| Approval required | Qualified but below the auto-apply threshold, or auto-apply is off. This is the default |
| Manual | Unsupported path or portal-native apply |
| Not pursued | The user rejected it, it expired, or it was disqualified |

Auto-apply is off by default until the user turns it on.

#### Daily limits and pacing

- Daily cap: 15 automated and email applications per day by default, editable by the user in the UI. Manual applications made by the user are not counted.
- Total send ceiling: email applications also count toward the application mailbox's total daily send ceiling (30 by default, adjustable; defined in Tool 0). Replies and approved applications go first.
- Spacing: a randomized gap between applications, within a daytime window, rather than a burst.
- Order: highest score first.
- Overflow: jobs over the cap wait for the next day and are never dropped, unless the job closes first.

#### Duplicate prevention

Applications are job-based: one Application per user per canonical job.
- The same job on several portals is one canonical job (Tool 1), so it gets one Application.
- A repost matched to the same canonical job is the same job and is not applied to again.
- A different job at the same company is a new job and gets its own Application. There is no company-level cooldown, so a company that posts regularly is applied to for each relevant job.
- A failed Application is retried on the same record, never by creating a second one.
- Once an Application is submitted, the job is never applied to again unless the user explicitly confirms.

#### Approval flow and expiry

Each pending approval shows the job, score, reasons, chosen resume and application path.

Actions: approve, reject, change resume, or mark as manual. Several can be approved at once.

Where: the approvals list in the UI (an Attention Center view of work_items with type ATTENTION_APPROVAL), with a Telegram notification delivered by Tool 7 that links back to it. One-click approval delivery and the secure link rules are owned by Tool 7.

Expiry: a pending approval expires after 7 days by default (configurable), because the job is likely stale by then. An expired approval is marked not pursued, and the job can be put back in the queue if it is still open. The generic approval and expiry model is in Tool 0.

Pause: a global switch (automation_settings.automation_paused) stops all automated applications immediately.

#### Manual apply list

Portal-native jobs and unsupported jobs go to one page, so the user can apply to many jobs in one sitting instead of hunting for each apply link. This is a temporary measure until portal automation is built. Rows are work_items of type MANUAL_APPLY.

Each row shows: job title, company, score, the resume to use, and a direct link to the application page.

Actions: mark as applied or skip. Marking as applied creates a user-reported application event (MANUAL_APPLIED), labelled as manual so reports can tell it from automated ones.

Order: highest score first, then newest. Closed or expired jobs drop off the list automatically.

#### Portal logins as a later path

Automating Easy Apply and similar flows needs the user's logged-in portal accounts (LinkedIn, Indeed, Naukri). This is planned as soon as possible after Phase 1A, and the user may choose to enable it.

Design constraints
- The user logs in once themselves, including any two-step verification. The login session lives in a browser profile on the user's local machine; passwords are never stored in the cloud database.
- A separate, lower daily cap and human-like pacing apply to portal applications.
- Any captcha or security challenge stops the run and asks the user.
- It is opt-in per portal, with a plain warning: these portals restrict automated use in their terms, so the account could be limited or suspended. The user accepts that risk knowingly.

The detailed browser behaviour belongs to Tool 3 (Application).

#### Start checks and handoff

Immediately before execution, code re-checks everything that may have changed:
1. The job is still open.
2. The mode permits it (the user approved, or auto-apply conditions still hold) and automation is not paused.
3. The daily limit is not exceeded.
4. The selected resume file exists and the application URL is valid.
5. No other Application exists for this job.

If all pass, one execution request is created with an idempotency key made of the Application ID and attempt number, and handed to Tool 3 (a RUN_APPLICATION work item). Which machine runs the browser is decided in Tool 0 and Tool 3.

#### Failures and recovery

| Situation | Handling |
| --- | --- |
| No resume available | Hold the application; ask the user to add one (NEEDS_INPUT) |
| Invalid or missing application URL | Move to the manual list with a note |
| Unsupported path | Manual list with a direct link |
| Daily limit reached | Defer to the next day |
| Job found closed at start check | Mark closed and not pursued |
| Approval expired | Mark not pursued; can be re-queued |
| Duplicate Application detected | Block; record an event; no execution |
| User rejects | Mark not pursued; keep the reason |

#### Idempotency and audit

- There is exactly one Application per user per canonical job, enforced by a uniqueness rule in the database (UNIQUE(candidate_profile_id, job_id)).
- Status changes are guarded, so a double click or a repeated approval cannot start two executions.
- Each execution request carries an idempotency key (Application ID plus attempt number).
- Every decision and status change is an immutable application event with its reason, actor (system or user) and time.

#### Outputs, state changes and handoff

The output is an Application with a decided mode, or an entry on the manual list.

State changes
- Application created and moved through ready, approval, manual, expired or not-pursued states.
- Application events recorded for each change.
- Manual list entries created and cleared.

Handoff
- To Tool 3 (Application): approved or auto Applications that passed the start checks, as execution requests.
- To Tool 5 (Outreach & Messaging): submitted Applications, as a trigger for outreach.
- To Tool 7 (Telegram Notifications & Reporting): counts of pending approvals and manual items for the daily report, through the summary operation.

#### Settings

| Setting | Default | Stored in | Area |
| --- | --- | --- | --- |
| Auto-apply threshold | 80 | automation_settings.minimum_apply_match_score | Tool 2, Application Decision |
| Auto-apply enabled | off | automation_settings.auto_apply_enabled | Tool 2, Application Decision |
| Application mode default | approval required | automation_settings.application_mode | Tool 2, Application Decision |
| Daily application cap | 15 | automation_settings.maximum_daily_applications | Tool 2, Application Decision |
| Global pause | off | automation_settings.automation_paused | Tool 2, Application Decision |
| Approval expiry | 7 days | user_settings | Tool 2, Application Decision |
| Pacing window and gap | daytime window, randomized gap | user_settings | Tool 2, Application Decision |
| Portal application cap and opt-in per portal | lower cap, off | user_settings | Tool 2, Application Decision |
