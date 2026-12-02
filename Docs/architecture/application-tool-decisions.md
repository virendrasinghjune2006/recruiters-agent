# Job Application Tool — Architecture & Design Decisions

**Status:** Design baseline / locked decisions
**Date:** 2026-10-23

## 1. Purpose

The Job Application Tool is a standalone application-execution service. It receives an application and application URL, uses Playwright to execute the application, and reports the outcome.

It is exposed primarily as an MCP server and secondarily through FastAPI.

The tool does not decide whether a candidate should apply. Approval/selection belongs to the surrounding recruitment system.

## 2. Relationship with Job Scraper

The existing Job Scraper owns the `jobs` table.

For the current email-based scraper, `jobs.url` is already the application URL. Do not add or rename an `application_url` column on `jobs`.

The Application Tool may store `applications.application_url` as a snapshot of the exact URL used for a particular application. This allows the application record to remain stable if job-source behavior changes later.

Later platform-based job scraping must not require a redesign of the Application Tool schema.

## 3. Scope Boundary

Application Tool responsibilities:

- execute an approved application
- interact with the application website through Playwright
- inspect application forms
- fill and upload candidate information
- pause when information/review is required
- submit only through controlled execution
- verify submission where possible
- record execution and audit history
- report submitted, unconfirmed, failed, manual, or input/review-required outcomes

It does not own:

- job discovery/scraping
- job selection/scoring
- global approval decisions
- candidate knowledge management
- Telegram/notification infrastructure
- global scheduling
- shared worker/queue infrastructure
- candidate profile ownership
- resume storage ownership

## 4. Project Structure

Keep the implementation deliberately simple:

```text
job-application/
├── main.py
├── app.py
├── models.py
├── schemas.py
├── services.py
├── application.py
└── browser.py
```

Guideline: do not create small files/layers merely for architectural appearance. Merge small responsibilities when practical.

`app.py` contains thin FastAPI and MCP adapters. It contains no business logic.

`main.py` assembles/starts the application.

`models.py` contains Application Tool-owned SQLAlchemy models.

`schemas.py` contains Pydantic contracts.

`services.py` contains business operations and persistence coordination.

`application.py` contains the application execution workflow.

`browser.py` contains Playwright-specific browser operations.

Do not add tests, `.env`, `requirements.txt`, or `README.md` as part of the initial implementation.

## 5. Application Lifecycle

Application states:

```text
PENDING
READY
IN_PROGRESS
NEEDS_INPUT
NEEDS_REVIEW
MANUAL
SUBMITTED
UNCONFIRMED
FAILED
```

Core transitions:

```text
PENDING → READY
READY → IN_PROGRESS
IN_PROGRESS → NEEDS_INPUT → IN_PROGRESS
IN_PROGRESS → NEEDS_REVIEW → IN_PROGRESS
IN_PROGRESS → MANUAL
IN_PROGRESS → SUBMITTED
IN_PROGRESS → UNCONFIRMED
IN_PROGRESS → FAILED
```

`FAILED` and `UNCONFIRMED` are deliberately different.

`FAILED` means the system knows the external submission did not happen / the run failed before an uncertain outward action.

`UNCONFIRMED` means an outward submission may have happened but cannot be proven.

`UNCONFIRMED` must never be automatically retried.

## 6. Agent Run

`Application` is the business object; `AgentRun` represents one execution attempt.

One application can have multiple runs:

```text
Application #42
├── AgentRun #1
├── AgentRun #2
└── AgentRun #3
```

`AgentRun` has execution status such as:

```text
RUNNING
PAUSED
COMPLETED
FAILED
CANCELLED
```

Run outcome is separate from run status.

Shared `WorkItem` owns the checkpoint when the broader platform provides the shared queue. Do not create a separate application checkpoint table.

## 7. Execution Pipeline

```text
Validate application
        ↓
Create AgentRun
        ↓
Initialize browser
        ↓
Open application URL
        ↓
Inspect page
        ↓
Identify form structure
        ↓
Resolve field values
        ↓
Fill fields
        ↓
Upload resume
        ↓
Handle multi-step navigation
        ↓
Validate completed form
        ↓
Review gate
        ↓
Record SUBMIT_ATTEMPTED
        ↓
Submit
        ↓
Verify submission
        ↓
Finalize application
```

The runner must stop when a safety condition is violated rather than guessing.

## 8. Browser Boundary

`application.py` controls the application workflow.

`browser.py` controls Playwright.

The browser layer does not decide what a form question means.

Conceptual direction:

```text
browser.py → observations
application.py → decisions
browser.py → actions
```

Initial browser capabilities include navigation, inspection, filling, selecting, checking, uploading, clicking, screenshots/evidence, URL/title retrieval, and safe close.

## 9. Form Inspection & Mapping

The system should inspect application pages using, in order:

1. accessibility/semantic information
2. DOM structure
3. labels, names, IDs, placeholders, accessible names, surrounding text, input type
4. screenshots only when needed

A structured field may contain:

- field identifier
- tag/type
- name
- ID
- label
- accessible name
- placeholder
- required state
- current value
- options
- checked/disabled/visibility information

Mapping should use deterministic signals first.

The Application Tool itself does **not** contain an LLM integration.

The MCP client/chatbot (ChatGPT, Grok, Claude, etc.) provides the LLM reasoning. The Application Tool provides controlled execution and validation.

## 10. LLM Boundary

The external MCP client can:

- reason about ambiguous form questions
- use conversation context
- ask the user for missing information
- determine how supplied candidate information corresponds to a form field
- provide a value to the Application Tool

The Application Tool must:

- validate the requested field/action against the current page
- validate state and allowed transitions
- execute the browser action
- record the action
- prevent unsafe/unsupported execution

The Application Tool does not call OpenAI/Gemini/Anthropic/etc. itself.

The fundamental boundary is:

```text
LLM/MCP Client = intelligence and conversation
Application Tool = controlled execution and state
```

## 11. Question/Answer Handling

Do not create a dedicated persistent `ApplicationQuestion` / `QuestionAnswer` table.

Normal flow:

```text
Application page
      ↓
Unknown/missing question
      ↓
Chatbot asks user in conversation
      ↓
User answers
      ↓
Chatbot calls MCP
      ↓
Application Tool fills the field
```

The chatbot can reuse information already available in its context throughout the application.

A simple external candidate-information/application-answers document can be maintained for reusable knowledge across different chats/models.

Example document sections:

- personal information
- education
- experience
- common application answers
- availability/notice period
- work authorization
- relocation
- reusable free-text answers

This document is chatbot knowledge/context, not Application Tool execution state.

## 12. AnswerBank

`AnswerBank` may remain as an optional optimization for frequently repeated answers.

It is not required for the initial application flow.

The primary dynamic-answer source is the chatbot conversation/context and the candidate-information document.

Job-specific answers must not automatically become reusable answers.

## 13. Candidate Fact Rule

Every value typed into an application must have a traceable source.

Possible source types include:

```text
candidate_profile
resume
conversation
answer_document
answer_bank
system
```

The chatbot may reason about a supplied fact, but the Application Tool must not silently invent candidate facts.

For example:

```text
Candidate: 4 years experience
Form options: 0-1, 1-3, 3-5, 5+
        ↓
Deterministic transformation
        ↓
3-5
```

Value transformations are acceptable when they are deterministic and supported by the candidate source.

## 14. Multi-Step Forms

Each meaningful navigation step must be re-inspected.

Do not retain a stale field map across dynamically changing pages.

```text
Page 1 → inspect → map → fill → next
Page 2 → inspect again → map → fill → next
Page 3 → inspect again → ...
```

## 15. Submission Safety Boundary

The final submission sequence is:

```text
Validate form
      ↓
Review gate
      ↓
Record SUBMIT_ATTEMPTED
      ↓
Click submit
      ↓
Verify result
```

`SUBMIT_ATTEMPTED` must be recorded before the external submit action.

This protects against ambiguity if the browser crashes immediately after the click.

Never automatically retry after a submission attempt when the result is uncertain.

## 16. Submission Outcomes

Confirmed submission may be established through:

- success message
- known success URL
- application/reference number
- confirmation page
- confirmation email
- other deterministic confirmation evidence

Confirmed:

```text
IN_PROGRESS → SUBMITTED
```

Potentially submitted but not confirmed:

```text
IN_PROGRESS → UNCONFIRMED
```

Explicitly failed before uncertain outward action:

```text
IN_PROGRESS → FAILED
```

## 17. MCP Interface

The MCP server exposes application-level capabilities, not raw Playwright controls.

Locked MCP tools:

```text
application_get
application_status
application_run
application_inspect
application_fill
application_answer
application_review
application_cancel
```

There is no separate `application_submit` MCP operation.

Submission is an internal consequence of a valid application run after all gates pass.

There are no raw MCP tools such as `click`, `fill`, `upload`, or `select`.

## 18. MCP Tool Responsibilities

### `application_get`
Returns application context and relevant execution information.

### `application_status`
Returns concise current application/run status.

### `application_run`
Starts or continues execution. Handles initial execution and checkpoint/resume behavior.

### `application_inspect`
Returns the current page's structured form representation for the MCP client/LLM.

### `application_fill`
Accepts requested field values from the MCP client, validates them against the current page/application, executes them, and records actions.

### `application_answer`
Supplies an answer required to continue an application. It can be used when the chatbot has asked the user in conversation.

### `application_review`
Handles an explicit review decision before an outward action.

### `application_cancel`
Safely cancels the current execution where cancellation is still meaningful.

## 19. MCP Result Envelope

State-changing operations should use a common result structure:

```json
{
  "ok": true,
  "outcome": "NEEDS_INPUT",
  "work_item_id": 381,
  "data": {},
  "error": null
}
```

Common outcomes:

```text
SUCCESS
RETRY
NEEDS_INPUT
NEEDS_REVIEW
MANUAL
FAILED
UNCONFIRMED
```

## 20. Persistence Models

Application Tool-owned models:

```text
Application
AnswerBank
AgentRun
AgentAction
ApplicationEvent
```

Do not duplicate shared/external models such as:

```text
Job
WorkerRun
ProcessedEmail
WorkItem
CandidateProfile
Company
Resume storage
```

## 21. Application Model

Conceptual fields:

```text
id
job_id
candidate_profile_id
resume_id
application_url
application_method
status
attempt_count
reference_token
last_outward_at
created_at
updated_at
```

`application_url` is a snapshot of the exact URL used by this application.

## 22. AgentAction vs ApplicationEvent

`AgentAction` answers:

> What did the automation technically do?

Examples:

```text
OPEN_URL
INSPECT_PAGE
FILL_FIELD
SELECT_OPTION
CHECKBOX
UPLOAD_RESUME
CLICK_NEXT
SUBMIT_ATTEMPTED
VERIFY_SUBMISSION
```

`ApplicationEvent` answers:

> What happened to the application lifecycle?

Examples:

```text
APPLICATION_STARTED
APPLICATION_NEEDS_INPUT
APPLICATION_NEEDS_REVIEW
APPLICATION_SUBMITTED
APPLICATION_UNCONFIRMED
APPLICATION_FAILED
APPLICATION_MANUAL
```

Both are retained because they serve different audit purposes.

## 23. AgentAction Source Tracking

For field actions, preserve the source of the value where practical.

Example:

```text
field_name: notice_period
field_value: 30 days
source_type: conversation
source_id: <conversation/reference if available>
```

This supports traceability without requiring a question-answer table.

## 24. Idempotency

State-changing operations use idempotency keys.

Repeated calls with the same key should return/reuse the existing operation result rather than starting another execution.

This is especially important around application submission.

## 25. Shared Queue / WorkItem

If the broader recruitment platform provides `work_items`, Application Tool should use it rather than creating an application-specific queue.

`work_items.checkpoint` is also the checkpoint store.

Do not duplicate queue/worker infrastructure inside the Application Tool.

## 26. Broader Safety/Execution Decisions

Carry forward these relevant platform decisions:

- auto-apply is off by default
- daily application cap: 15
- application execution budget: approximately 15 minutes / 60 actions
- transient failures may retry up to 2 times
- submission attempts are never blindly retried
- unknown questions pause execution
- CAPTCHA pauses execution; never bypass it
- unsupported forms go to manual handling
- login requirements pause execution
- upload retry is limited; persistent failure pauses/manuals
- no submission when the system is unsure
- global approval/review gates remain enforced

## 27. Architecture Principle

One implementation, multiple adapters:

```text
                 MCP ─────┐
                           │
                 FastAPI ──┼──→ Application Services
                           │          ↓
                           │    Application Runner
                           │          ↓
                           └──── Browser / Playwright
```

Adapters contain no business logic.

## 28. Current Locked Architecture

```text
Existing Job Scraper
        │
        │ jobs.url
        ▼
Application
        │
        ▼
WorkItem / AgentRun
        │
        ▼
Application Runner
        │
        ▼
Playwright
        │
        ▼
Company Application

ChatGPT / Grok / other MCP client
        │
        │ reasoning + user conversation
        ▼
Application MCP Server
        │
        ▼
Application Runner
```

The external chatbot supplies the intelligence and conversational interaction. The Application Tool provides deterministic execution, validation, persistence, audit, and safety boundaries.
