# Job Scraper API Contract

> **Audience:** frontend developer / agent consuming the Job Scraper backend.
> **Status:** frozen boundary for the current backend (FastAPI + PostgreSQL).
> Last verified against the running backend on 2026-10-27.

---

## 1. Overview

The backend provides two capability areas:

- **Job data** — scraped jobs (JD pages are fetched during scraping), plus
  CRUD, applied/walk-in state, and statistics.
- **Job intelligence** — structured JD analysis produced by an *external LLM*
  (the LLM is not part of this backend). Jobs carry an analysis lifecycle.

Two API surfaces exist:

```text
Frontend  ──HTTP──▶  FastAPI HTTP API          (documented below)

AI agent  ──MCP───▶  MCP tool layer            (§11b — protocol surface)
```

MCP tools are for AI agents/LLMs. The frontend must use only the HTTP API
described here — the one exception is the read-only metadata endpoint
`GET /mcp/servers` (§11b), added so the UI can describe the real MCP
server without hard-coding tool metadata.

---

## 2. Base URL

```text
http://localhost:8000        (default standalone server)
```

The MCP server is mounted into the same backend (`/mcp` path) and therefore
serves on the same port — one process for both REST and MCP (§11b). `mcp.py`
can still be run standalone (`python mcp.py`), in which case it occupies
port 8000 alone and the HTTP API should use a distinct port. All paths below
are relative to the base URL.

---

## 3. API Conventions

- **No authentication is currently enforced.** All endpoints are open.
  Introducing auth is a future concern (see §18); do not build against an
  auth boundary that does not exist yet.
- All request/response bodies are `application/json`.
- Timestamps are ISO-8601 strings (`2026-10-27T15:04:05+05:30`), tz-aware.
- Most string filters (search, source, company, location, category,
  employment_type, work_mode, seniority) are **case-insensitive** whole-value
  matches (SQL `ILIKE` on the exact value).
- `analysis_status` is an **exact, case-sensitive** match against lowercase
  enum values.
- Errors return `{"detail": <string or array>}` (FastAPI default). See §14.
- There is **no custom sorting**; results are ordered newest-first by
  `discovered_at` then `id` (descending).

---

## 4. Job Object

The canonical frontend-visible job object. Used consistently in list and
detail responses.

Every field is **present** in every response; `null` means unknown/not yet
analyzed.

```json
{
  "id": 101,
  "title": "AI Engineer",
  "company": "Example Technologies",
  "location": "Bengaluru, Karnataka, India",
  "experience": "2-5 years",
  "salary": "8-12 LPA",
  "description": "<p>Full raw JD content as stored from the source page...</p>",
  "url": "https://example.com/jobs/123",
  "source": "linkedin",
  "external_job_id": "987654",
  "posted_at": "2026-10-20T00:00:00+05:30",
  "discovered_at": "2026-10-27T09:00:00+05:30",
  "is_applied": false,
  "is_walkin": false,

  "analysis_status": "completed",
  "analysis_version": 1,
  "analysis_error": null,

  "category": "AI/ML",
  "role": "AI Engineer",
  "seniority": "Mid",

  "employment_type": "Full Time",
  "work_mode": "Hybrid",

  "city": "Bengaluru",
  "state": "Karnataka",
  "country": "India",

  "education_level": "Bachelor",
  "degree": "B.Tech",
  "education_field": "Computer Science",
  "education_requirement": "preferred",

  "experience_min_years": 2,
  "experience_max_years": 5,
  "experience_requirement": "required",

  "jd_fetch_status": "fetched",
  "jd_fetch_error": null,

  "skills": ["Python", "FastAPI", "Docker"],
  "tags": ["GenAI", "Microservices"]
}
```

### Field reference

| Field | Type | Notes |
|---|---|---|
| `id` | int | Database job id. Stale in every filter context. |
| `title` | string \| null | Title as extracted from the source. |
| `company` | string \| null | |
| `location` | string \| null | Raw location token from the source. |
| `experience` | string \| null | Raw experience requirement text. |
| `salary` | string \| null | |
| `description` | string \| null | **Raw JD** (may contain HTML). Always source data — never replaced by summaries. |
| `url` | string | Normalized job URL (tracking params stripped). |
| `source` | string | e.g. `linkedin`, `naukri`, `indeed`, `internshala`, `manual`. |
| `external_job_id` | string \| null | Platform's own job id, when extractable. |
| `posted_at` | timestamp \| null | From the source (e.g. JSON-LD `datePosted`). |
| `discovered_at` | timestamp | When the scraper found the job. |
| `is_applied` | bool | Application state (frontend-controlled). |
| `is_walkin` | bool | Walk-in flag. |
| `analysis_status` | enum | One of: `pending`, `processing`, `completed`, `failed`. |
| `analysis_version` | int \| null | Analysis schema version (currently `1` when completed). |
| `analysis_error` | string \| null | Last failure reason (validation/persistence). |
| `category` | enum \| null | One of: `AI/ML`, `Backend`, `Frontend`, `Full Stack`, `Data`, `DevOps/Cloud`, `Mobile`, `QA/Testing`, `Cybersecurity`, `Software Development`, `Other`. |
| `role` | string \| null | LLM-derived normalized role title. |
| `seniority` | enum \| null | One of: `Intern`, `Fresher`, `Junior`, `Mid`, `Senior`, `Lead`, `Other`. |
| `employment_type` | enum \| null | One of: `Full Time`, `Part Time`, `Internship`, `Contract`, `Freelance`, `Temporary`, `Other`. |
| `work_mode` | enum \| null | One of: `Remote`, `Hybrid`, `Onsite`, `Other`. |
| `city` / `state` / `country` | string \| null | Structured breakdown of the location, when available. |
| `education_level` | string \| null | Free-form level (e.g. `Bachelor's`). |
| `degree` | string \| null | e.g. `B.Tech`, `M.Tech`, `B.Sc`. |
| `education_field` | string \| null | Discipline (e.g. `Computer Science`). |
| `education_requirement` | enum \| null | One of: `required`, `preferred`, `flexible`. |
| `experience_min_years` | int \| null | Structured lower bound. |
| `experience_max_years` | int \| null | Structured upper bound (null ⇒ "N+" open-ended). |
| `experience_requirement` | enum \| null | One of: `required`, `preferred`, `flexible`. |
| `jd_fetch_status` | enum \| null | `fetched` (raw JD stored), `partial` (only metadata), or null (legacy/unknown). |
| `jd_fetch_error` | string \| null | Why only partial JD content is available. |
| `skills` | string[] | Canonical (normalized) skill names. Empty until analyzed. |
| `tags` | string[] | Controlled/normalized tags. Empty until analyzed. |

> Note: skills/tags are serialized as plain canonical-name string arrays today
> (not nested objects with IDs). Frontend filtering uses skill **names**.

---

## 5. Job List API

```text
GET /jobs
```

Returns a paginated, filterable job list. Supports query combinations freely.

### Query parameters

**Search**

| Param | Default | Description |
|---|---|---|
| `search` | none | Substring search across `title`, `company`, `location`, `description`, `source`, and `role`. Case-insensitive. |

**Filters** (all optional; case-insensitive except `analysis_status`)

| Param | Description |
|---|---|
| `source` | Exact value match (e.g. `linkedin`). |
| `company` | Exact value match. |
| `location` | Exact value match. |
| `skill` | Filter by **skill name** (case-insensitive). Matches a job having that canonical skill (e.g. `FastAPI`, `python`). |
| `tag` | Filter by **tag name** (case-insensitive; normalized lowercase key matching). |
| `category` | Exact value match (e.g. `AI/ML`). |
| `employment_type` | Exact value match (e.g. `Full Time`). |
| `work_mode` | Exact value match (e.g. `Remote`). |
| `seniority` | Exact value match (e.g. `Mid`). |
| `analysis_status` | **Exact, case-sensitive** enum: `pending` \| `processing` \| `completed` \| `failed`. |
| `is_applied` | bool (`true`/`false`). |
| `is_walkin` | bool (`true`/`false`). |
| `posted_after` / `posted_before` | ISO datetime. |
| `discovered_after` / `discovered_before` | ISO datetime. |
| `page` | 1-based page number (default `1`, minimum `1`). |
| `page_size` | default `50`, max `100` (values are clamped). |

Repeated filters are **not supported**; each param used once. All filters
combine with AND.

### Success `200`

```json
{
  "items": [ { ...Job... } ],
  "total": 131,
  "page": 1,
  "page_size": 50,
  "pages": 3
}
```

- `items` — array of Job objects (full raw `description` **is** included in
  list responses; the frontend currently receives it whether or not it renders
  it).
- `pages` — `ceil(total / page_size)` (0 when there are no results).

There is no `has_next` / `has_previous` field. Derive them: `page < pages`,
`page > 1`.

### Example

```text
GET /jobs?search=python&category=AI/ML&analysis_status=pending&page=1&page_size=20
```

Filter typings are not strict — an unknown/invalid filter *value* usually
returns an empty list rather than an error (except non-integer `page`, which
FastAPI rejects with 422, and non-bool `is_applied` / `is_walkin`, 422).

---

## 6. Job Detail API

```text
GET /jobs/{job_id}
```

Returns the complete Job object for one job. Sufficient for a Job Detail
page: basic fields, raw JD, classification (category/role/seniority/tags),
requirements (skills/experience/education/employment type/work mode), and
status (applied/walk-in, JD fetch state, analysis state).

### Success `200`

A single Job object (§4).

### Errors

| Status | When |
|---|---|
| `404` | Job id does not exist. Body: `{"detail": "Job not found."}` |
| `422` | Non-integer `job_id` in the path. |

---

## 7. Job CRUD

### Create

```text
POST /jobs
```

> **⚠ Admin/internal operation.** This exists for testing and manual/admin
> ingestion. A normal frontend is NOT expected to create jobs — scraping is
> the ingestion path. Use it deliberately if building an admin surface.

Request body (raw dict; all keys optional):

| Field | Required | Notes |
|---|---|---|
| `url` | strongly recommended | Stored as-is if missing (empty string) — avoids nearly useless records. |
| `source` | strongly recommended | Defaults to empty string. |
| `title`, `company`, `location`, `experience`, `salary`, `description` | optional | `description` is the raw JD. |
| `external_job_id` | optional | |
| `posted_at` | optional ISO-8601 | Invalid strings ⇒ 422. |
| `is_applied`, `is_walkin` | optional (default `false`) | |

No other validation is enforced (e.g. no enum validation, no URL format check).

**Response `200`** (note: 200, not 201):

```json
{ "created": true, "job": { ...Job... } }
```

**Duplicate behavior:** the service deduplicates by
`source + external_job_id`, then by normalized URL, then by
`source + title + company + location`. A duplicate is **merged** into the
existing row (existing values preserved, empty fields enriched with incoming
non-empty values) and returned with `"created": false`. No duplicate job rows
are ever created.

**Errors:** `422` for invalid `posted_at`; malformed JSON ⇒ 422.

### Update

```text
PATCH /jobs/{job_id}
```

Partial update. Body: raw dict. Supported fields:

```text
title, company, location, experience, salary, description, url, source,
external_job_id, posted_at, is_applied, is_walkin
```

- Unknown fields are **silently ignored** (no error).
- `posted_at` values are parsed; invalid ⇒ 422.
- Setting a supported field to `null` sets it to null except `posted_at`, which
  is first parsed (null passes through as null).

**Response `200`:** updated Job object.
**Errors:** `404` when the job does not exist; `422` invalid `posted_at` or body.

### Delete

```text
DELETE /jobs/{job_id}
```

Hard-deletes the job (related skill/tag links cascade).

**Response `200`:**

```json
{ "deleted": true, "job_id": 123 }
```

**Errors:** `404` when not found (or already deleted).

---

## 8. Job Status APIs

### Applied

```text
PATCH /jobs/{job_id}/applied
```

| Param | Default | Location |
|---|---|---|
| `value` | `true` | **Query parameter**, not a request body field: `?value=false` |

**Response `200`:** updated Job object (`is_applied` reflects the new value).
**Errors:** `404` job not found.

### Walk-in

```text
PATCH /jobs/{job_id}/walkin
```

Same contract as `applied` (query param `value`, default `true`).
**Response `200`:** updated Job object (`is_walkin`).
**Errors:** `404`.

---

## 9. Job Statistics

### Overall

```text
GET /jobs/stats
```

```json
{ "total": 131, "applied": 0, "unapplied": 131, "walkins": 0 }
```

`unapplied = total - applied`.

### Analysis

```text
GET /jobs/analysis/stats
```

```json
{
  "pending": 131,
  "processing": 0,
  "completed": 0,
  "failed": 0,
  "no_jd": 0,
  "analysis_retries_configured": 3,
  "analysis_version": 1
}
```

Caution: calling this endpoint does not change analysis states; use it freely
for dashboard widgets.

---

## 10. Job Intelligence APIs

### Analysis status

```text
GET /jobs/{job_id}/analysis
```

Use it to check whether a job's JD analysis is `pending`, `processing`,
`completed`, `failed`, or `no_jd`, and to surface retry/error info.

`no_jd` means the job was claimed by the JD Analyzer but had no stored JD
(`description` empty/whitespace); these jobs are skipped without ever being
sent to the LLM and consume no retry attempts.

**Response `200`:**

```json
{
  "found": true,
  "job_id": 101,
  "analysis_status": "completed",
  "analysis_version": 1,
  "analysis_attempts": 2,
  "analysis_error": null,
  "analyzed_at": "2026-10-27T15:04:05+05:30",
  "has_description": true,
  "jd_fetch_status": "fetched"
}
```

Notes:

- `has_description` tells the caller whether an LLM analysis is possible; a
  job without any JD text will never complete analysis usefully.
- This endpoint returns *statuses*, not the full intelligence fields. For
  classification/requirements data use `GET /jobs/{job_id}`.
- `found: false` is never returned via HTTP 200 — a missing job is a 404.

### Reset analysis

```text
POST /jobs/{job_id}/analysis/reset
```

Operational endpoint (retry / re-analysis, e.g. after a schema version bump).
No request body.

**Response `200`:**

```json
{ "reset": true, "job_id": 101, "analysis_status": "pending" }
```

Status effect: job moves to `pending` (from any state). From `pending` it will
be picked up again by `get_pending_job_analysis` (MCP) when analysis capacity
exists. No side effects on the raw JD.

**Errors:** `404` job not found.

---

## 10b. JD Analyzer Agent APIs

> **Agent operations surface** — triggers the internal JD Analyzer agent
> (`job_intelligence`), which runs Groq-backed analysis in the background and
> persists validated results. The API only *triggers and observes* the agent;
> Groq calls and orchestration are internal and never exposed.

```text
POST /analysis/run
```

Starts one JD Analyzer run as a **background task** and returns immediately —
the response does not block until the analysis finishes. The run claims the
analysis backlog (jobs that are `pending`, `processing`, or `failed` with
remaining retry attempts), newest `discovered_at` first (`discovered_at DESC,
id DESC`), in batches of `JOB_SCRAPER_JD_ANALYSIS_BATCH_SIZE`.

Optional request body — the **date filter** (§ date semantics): the backend
resolves the selected scope into timezone-aware `discovered_at` boundaries
(half-open `[from, to)`) and applies them when claiming jobs. Omitting the
body preserves the default behavior (the whole pending backlog):

```json
{ "date_filter": { "type": "today" } }
```

```json
{ "date_filter": { "type": "custom", "start_date": "2026-10-20", "end_date": "2026-10-28" } }
```

Supported `date_filter.type` values:

| type           | semantics (on `discovered_at`)                                   |
|----------------|------------------------------------------------------------------|
| `today`        | current local calendar day                                       |
| `tomorrow`     | next local calendar day                                          |
| `last_7_days`  | today + previous six calendar days                               |
| `custom`       | inclusive `[start_date, end_date]` (ISO `YYYY-MM-DD` dates)       |
| `all_pending`  | no date bound (same as omitting the body)                        |

**Errors:** `422` for an unsupported type, a `custom` filter with missing/
malformed dates, or `end_date < start_date`.

**Response `200`:**

```json
{ "run_id": 42, "status": "started" }
```

Notes:

- The run executes independently of the request; use
  `GET /analysis/runs/{run_id}` for progress.
- Jobs without a stored JD are marked `no_jd` by the run and skipped
  (never sent to the LLM).
- Failures honor `JOB_SCRAPER_JD_ANALYSIS_RETRIES`: a failed job stays
  retryable across runs until its attempt limit, then is marked `failed`.
- Analyzer run history is tracked in a dedicated `analyzer_runs` table —
  separate from scraper `worker_runs` (§11).
- The run row also records the resolved `date_filter` label
  (e.g. `"today"`, `"custom 2026-10-20..2026-10-28"`).

```text
GET /analysis/runs?limit=20
```

Recent analyzer run history (limit clamped 1–100), newest first:

```json
{
  "items": [
    {
      "run_id": 42,
      "status": "completed",
      "started_at": "2026-10-28T10:00:00+05:30",
      "finished_at": "2026-10-28T10:02:00+05:30",
      "jobs_selected": 20,
      "jobs_no_jd": 0,
      "jobs_analyzed": 19,
      "jobs_failed": 1,
      "batch_size": 20,
      "batches_processed": 1,
      "date_filter": "today",
      "error_message": null
    }
  ]
}
```

`status`: `running` | `completed` | `failed`. Counters update live
(`batches_processed`/`jobs_analyzed`) while the run executes.

```text
GET /analysis/runs/{run_id}
```

Status/progress view of one analyzer run — same shape as the items above.

**Errors:** `404` `{"detail": "Analyzer run not found."}` for an unknown id.

### Analyzer dashboard

```text
GET /analysis/dashboard
```

One aggregate payload for the JD Analyzer dashboard — all numbers are
computed as PostgreSQL aggregates (no client-side counting):

```json
{
  "generated_at": "2026-10-28T10:05:00+05:30",
  "jobs": {
    "total": 324, "pending": 319, "processing": 0, "completed": 3,
    "failed": 1, "no_jd": 1, "analyzed_today": 4, "analyzed_last_7_days": 4
  },
  "jd_availability": {
    "with_jd": 300, "partial_jd": 10, "without_jd": 14,
    "full_min_chars": 200,
    "by_platform": [
      { "source": "LinkedIn", "total": 100, "with_jd": 92, "partial_jd": 2, "without_jd": 6 }
    ]
  },
  "categories": [ { "category": "AI/ML", "count": 2 } ],
  "platforms":  [ { "source": "LinkedIn", "count": 100 } ],
  "timeline": [
    { "date": "2026-10-28", "discovered": 12, "analyzed": 4, "errors": 1 }
  ],
  "runs": {
    "latest": { "run_id": 42, "status": "completed", "date_filter": "today" },
    "total_runs": 5, "jobs_selected_total": 40, "jobs_analyzed_total": 36,
    "jobs_failed_total": 2, "jobs_no_jd_total": 2, "batches_processed_total": 4,
    "avg_jobs_per_run": 8.0, "avg_batch_size": 10.0,
    "avg_duration_seconds": 42.5, "success_rate": 0.9474, "failure_rate": 0.0526
  }
}
```

Field notes:

- `jobs.*` mirrors `GET /jobs/analysis/stats` (§9) plus `total`,
  `analyzed_today` and `analyzed_last_7_days` (local calendar windows).
- `jd_availability` buckets every job by the length of its stored
  description: `with_jd ≥ full_min_chars` (200), below that `partial_jd`,
  zero-length/NULL `without_jd`; `by_platform` breaks this down per actual
  `source` value (never a hardcoded platform list).
- `categories` is the distribution of `Job.category` over analyzed jobs;
  `platforms` the distribution of `Job.source` over all jobs.
- `timeline` covers the last 14 local days, one point per day with
  `discovered`, `analyzed` and backend error-event counts.
- `runs.latest` reuses the `GET /analysis/runs/{run_id}` shape (plus
  `date_filter`); rate fields are `null` when no attempts exist yet.

### Operational logs

```text
GET /analysis/logs?kind=app&level=INFO&component=job_intelligence&run_id=42&q=batch&since=2026-10-27&limit=100&offset=0
```

Operational log rows persisted in the `log_entries` PostgreSQL table,
newest first. Two clearly separated categories:

| kind    | meaning                                              | typical levels     |
|---------|------------------------------------------------------|--------------------|
| `app`   | normal application activity (analyzer run lifecycle, batches, scraper runs, API triggers) | `INFO`, `WARNING` |
| `error` | backend/terminal failures (Groq API errors, DB exceptions, worker crashes) with technical detail in `detail` | `ERROR`, `CRITICAL` |

Filters (all optional): `kind` (`app`|`error`), `level` (exact), `component`
(exact), `run_id`, `q` (case-insensitive substring over message + detail +
run id), `since` (ISO local date — the whole day from 00:00 local, inclusive).
`limit` clamped 1–500 (default 100).

**Response `200`:**

```json
{
  "items": [
    {
      "id": 18,
      "created_at": "2026-10-28T10:02:00+05:30",
      "level": "ERROR",
      "kind": "error",
      "component": "groq",
      "run_id": 42,
      "message": "Batch analysis failed: GroqProviderError: ...",
      "detail": "GroqProviderError: ...\nTraceback (most recent call last): ..."
    }
  ],
  "total": 1
}
```

**Errors:** `422` if `since` is not an ISO date.

---

## 11. Worker / Operations APIs

> **Admin/Operations surface** — heavy external calls (IMAP + JD fetching).
> Not intended for regular frontend browsing UIs; wire with care if used in
> any ops dashboard.

```text
POST /worker/scrape
```

Starts one full scraping run (synchronous; can take minutes). Returns the
execution summary:

```json
{
  "worker_run_id": 1,
  "emails_found": 5,
  "emails_processed": 3,
  "emails_skipped": 2,
  "emails_failed": 0,
  "jobs_found": 4,
  "jobs_created": 2,
  "jobs_existing": 2,
  "status": "completed"
}
```

`status`: `running` | `completed` | `failed`. Currently runs synchronously in
the request. On failure, the error propagates as HTTP 500 (see §14).

```text
GET /worker/runs?limit=20
```

Recent run history (limit clamped 1–100):

```json
{
  "items": [
    {
      "id": 1,
      "started_at": "2026-10-27T10:00:00+05:30",
      "finished_at": "2026-10-27T10:05:00+05:30",
      "status": "completed",
      "emails_found": 5,
      "emails_processed": 3,
      "emails_skipped": 2,
      "emails_failed": 0,
      "jobs_found": 4,
      "jobs_created": 2,
      "jobs_existing": 2,
      "error_message": null
    }
  ]
}
```

```text
GET /worker/runs/{run_id}
```

Details of one run (same shape as one item above).

**Errors:** `404` `{"detail": "Worker run not found."}` for an unknown id.

---

## 11b. MCP Server APIs

JobLens also exposes its data over the **Model Context Protocol (MCP)**,
served from the same backend process as the REST API.

> **Do not confuse the two surfaces:** `POST /mcp` speaks the MCP protocol
> (JSON-RPC 2.0 over Streamable HTTP, stateful sessions) and is NOT a REST
> endpoint — it does not appear in OpenAPI. Use a real MCP client, or the
> reference test in `Backend/tests/manual_mcp_client.py`.

```text
MCP protocol   POST /mcp        (Streamable HTTP; handled by the mounted MCP app)
Metadata (REST) GET /mcp/servers (operation_id: get_mcp_servers)
```

### GET /mcp/servers

Introspects the live MCP server (`Backend/mcp.py`) — every tool name,
description and parameter count is exactly what an MCP client would discover
via `initialize` / `tools/list`. Response (verified live):

```json
{
  "servers": [
    {
      "name": "Job Scraper",
      "description": "Exposes the JobLens job-intelligence database over the Model Context Protocol: ...",
      "instructions": "Use list_jobs or search_jobs to explore stored jobs, ...",
      "transport": "streamable-http",
      "endpoint_path": "/mcp",
      "tools_count": 12,
      "tools": [
        {
          "name": "list_jobs",
          "description": "List jobs currently stored in the database. ...",
          "param_count": 15,
          "required_params": []
        }
      ]
    }
  ]
}
```

Tool inventory (12, real): `list_jobs`, `search_jobs`, `get_job`,
`mark_job_applied`, `mark_job_walkin`, `get_job_statistics`,
`start_job_scraper`, `get_worker_summary`, `get_worker_runs`,
`get_pending_job_analysis`, `submit_job_analysis`, `get_job_analysis_status`.

Notes:
- There is exactly one MCP server today. The response is a list so more
  servers can be added later without a schema change.
- `start_job_scraper` runs a synchronous Gmail scrape (minutes); treat it
  like `POST /worker/scrape` (§11) if invoked via MCP.
- The MCP protocol version is negotiated per-session (not a fixed value) —
  UI should not display a hard-coded protocol version.

## 12. Filtering and Search

### Building job queries

The frontend should combine:

```text
GET /jobs?
  search=python&
  category=AI/ML&
  analysis_status=completed&
  work_mode=Remote&
  employment_type=Internship&
  is_applied=false&
  page=1&
  page_size=20
```

Rules:

1. **Search vs filters are separate mechanisms.**
   - `search` — loose substring match across the main text fields, meant for
     "Python Backend Developer"-style free-text input.
   - Structural filters (`category`, `employment_type`, `work_mode`,
     `analysis_status`, `skill`, `tag`, …) — exact semantics; intended for
     filter controls.
2. **All filters AND-combine.** Any combination is allowed.
3. Filters match **whole values**, case-insensitively (exact-ish, not fuzzy).
   `category=AI/ML` matches only `AI/ML`.
4. `analysis_status` is case-**sensitive** (lowercase values only, as in the
   Job object). Others are case-insensitive.
5. Repeated params (e.g. `skill=A&skill=B`) are **not** supported. To express
   "X or Y", issue two requests or filter client-side.
6. Date filters support full ISO-8601 datetimes (`2026-10-01T00:00:00Z`).

---

## 13. Pagination

- `page` — 1-based; values `<= 0` are clamped to 1 (API-level) / rejected with
  422 (FastAPI-level, for `page` when `ge=1` applies).
- `page_size` — default **50** on `GET /jobs`, clamped to 1–100. The MCP tool
  `list_jobs` defaults to **20**.
- The response always includes exact `total`, `page`, `page_size`, `pages`.
- No cursor/has_next fields — derive `has_next = page < pages`.

---

## 14. Error Contract

Common JSON error shape (FastAPI default): `{"detail": <string>}`; validation
errors return an array inside `detail`.

| Status | Reason guaranteed by the implementation |
|---|---|
| `400` | Not produced by any current endpoint. Do not rely on it. |
| `404` | Unknown `job_id` (`{"detail": "Job not found."}`) / unknown worker run (`{"detail": "Worker run not found."}`) |
| `422` | Path/query/body validation failure (non-int id, invalid bool, invalid/invalid-format `posted_at`, malformed JSON body) |
| `500` | Unhandled failures (e.g. scraping run cannot connect, DB failure, JD-fetch errors that escape parsing). No custom body; native FastAPI `{"detail": ...}` shape (an `Internal Server Error` string).

Notes / inconsistencies observed (documented deliberately):

- Per-result validation of submitted analysis results is MCP-only; no HTTP
  endpoint exposes analysis submission today.
- `POST /jobs` returns **200** (not `201 Created`).
- No global exception handler exists yet — the `500` case above is the native
  FastAPI behavior, not a customized contract.

---

## 15. CORS

Configured minimally via environment:

```text
JOB_SCRAPER_CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

- Comma-separated list of exact origins.
- Default (if env unset): `http://localhost:3000,http://localhost:5173`
  (local development only, never a production origin).
- The middleware is enabled only if at least one origin is present, and allows
  all methods/headers with credentials.
- Verified live: preflight from `http://localhost:5173` against `/jobs` returns
  `allow-origin: http://localhost:5173`.

---

## 16. Frontend Integration Notes

### Job card / list rendering

- `GET /jobs` returns Jobs with the **full raw description**; cards should use
  `title`, `company`, `location`, `category`, `employment_type`, `work_mode`,
  and `posted_at`. No separate detail fetch is needed to render the card, but
  the frontend may prefer a detail fetch for large texts.
- Dedup/identity fields (`source` + `external_job_id`) should not be shown to
  users except debug contexts; `id` is the routing key.

### Job detail page

- One call: `GET /jobs/{id}`.
- `description` is the **raw source JD** and may contain HTML. If rendering as
  HTML, sanitize it; if rendering as text, strip HTML client-side.
- Distinguish ingest-time (`posted_at`/`discovered_at`) from analysis-time
  (`analyzed_at`).

### Analysis UX

- Primary signal: `analysis_status` (`pending`/`processing`/`completed`/
  `failed`/`no_jd` — lowercase).
- `no_jd` means the analyzer claimed the job but no JD text was stored —
  it is skipped without an LLM call and consumes no retry attempt;
  the UI renders a muted "No JD" badge.
- Do **not** derive analysis state from `category == null`.
- For failure reports (`analysis_error`), surface them per job with a
  "Retry analysis" action calling `POST /jobs/{id}/analysis/reset` when
  appropriate.
- On `GET /jobs` and `GET /jobs/{id}`, `analysis_attempts` reflects attempts so
  far; `analysis_version` says which analysis schema version was used
  (`1` today; `null` before first completion).

### Query composition tips

- Combine `search` (free text) with structural filters only when needed —
  loose `search` matches substrings in less relevant fields too.
- Since `analysis_status` filters are exact enum matches, query strings must be
  lowercase for this param.
- "has_next" is computed, not returned.
- Skill/tag filtering over HTTP already works (`?skill=FastAPI`, `?tag=GenAI`).
  For repeated-filter OR-combination (e.g., skills A OR B), issue separate
  requests and merge — no server-side OR support yet (see §18).

---

## 17. OpenAPI Reference

FastAPI auto-generates:

```text
/openapi.json       — verified live: 200; 16 paths
/docs               — interactive Swagger UI
/redoc              — ReDoc UI
```

Schema snapshot (verified):

```text
GET    /health
GET    /jobs/stats
GET    /jobs/analysis/stats
GET    /jobs                                     (list + pagination + filters)
GET    /jobs/{job_id}                            (detail)
POST   /jobs                                     (create)
PATCH  /jobs/{job_id}                            (partial update)
DELETE /jobs/{job_id}
PATCH  /jobs/{job_id}/applied
PATCH  /jobs/{job_id}/walkin
GET    /jobs/{job_id}/analysis
POST   /jobs/{job_id}/analysis/reset
POST   /analysis/run                             (JD Analyzer trigger + date filter — §10b)
GET    /analysis/runs?                           (analyzer run history — §10b)
GET    /analysis/runs/{run_id}                   (analyzer run status — §10b)
GET    /analysis/dashboard                       (analyzer dashboard aggregate — §10b)
GET    /analysis/logs?                           (operational logs, app vs error — §10b)
GET    /worker/runs?
GET    /worker/runs/{run_id}
POST   /worker/scrape
GET    /mcp/servers                              (MCP metadata — §11b)
```

(`POST /mcp` — the MCP protocol endpoint — is served by the mounted MCP
sub-app and intentionally does not appear in OpenAPI; see §11b.)

The routes currently accept/return **raw dicts** (no Pydantic request/response
models). The generated OpenAPI schema therefore does not describe request/response
schemas. This contract document is the authoritative schema for the frontend;
introducing lightweight Pydantic schemas is a planned follow-up if/when schema
royalties/API versioning are truly needed (see §18).

---

## 18. Known Limitations / Future Extensions

1. **Skill/tag data sources only via jobs** — master skill/tag list endpoints
   (`GET /skills`, `GET /tags`) are a planned next-phase addition if the
   frontend needs to render filter dropdowns from real data; job-level
   `skill`/`tag` query filters already work.
2. **Authentication enforced (§19).** Previously "no authentication" — superseded on 2026-10-29: every route except the §19.3 public allowlist requires `Authorization: Bearer`. Scopes exist in the schema but are unenforced (no scopes yet). — documented future concern; the API is
   currently fully open (suitable for local/trusted environments only).
3. **No custom error shape** — errors use native FastAPI shapes. A minimal
   unified `{detail}` JSON error handler could be added later without breaking
   this contract.
4. **Description includes HTML** in list and detail responses; consider adding
   a query flag (e.g. `?plain=true`) server-side if it materially impacts
   list payloads. Not redesigned now.
5. **Bulk analysis submission is MCP-only.** Individual LLM-side submission
   still happens via `submit_job_analysis` (MCP); the HTTP surface triggers the
   internal JD Analyzer agent instead (`POST /analysis/run`, §10b) and offers
   `analysis/reset` for per-job retries.
6. **No profile matching / resume integration** — explicitly future phases.
7. **Analysis retry configuration** is backend-env-driven; the frontend only
   reads the resulting statuses.
8. **No pagination sorting control** — fixed newest-first order only.


---

## 19. Authentication, Invitations & Tokens (added 2026-10-29)

Auth is built in the backend (no external identity provider). One
`auth_tokens` table serves refresh tokens, invite tokens and MCP
personal access tokens. Every REST route is **protected by default**:
requests need `Authorization: Bearer <access JWT>`; the public
exceptions are listed in §19.3. The MCP endpoint (`/mcp`) accepts
either an access JWT or a `mcp_` personal access token.

### 19.1 Endpoints

| Method | Path | Auth | Response 200 |
|---|---|---|---|
| POST | /api/auth/login | public | {access_token, token_type, expires_in, user} |
| POST | /api/auth/refresh | public (cookie) | same as login |
| POST | /api/auth/logout | public | {ok: true} |
| POST | /api/auth/register | public (invite) | same as login |
| GET | /api/auth/me | Bearer | {id, email, name, is_admin, scopes} |
| POST | /api/auth/invites | Bearer admin | {invite_token, expires_in_hours} |
| GET | /api/auth/invites | Bearer admin | {items: [{id, name, scopes, invite_email, created_at, last_used_at, expires_at, revoked}]} |
| DELETE | /api/auth/invites/{id} | Bearer admin | {ok: true} |
| POST | /api/mcp-tokens | Bearer | {mcp_token, name} |
| GET | /api/mcp-tokens | Bearer | {items: same shape as invites} |
| DELETE | /api/mcp-tokens/{id} | Bearer | {ok: true} |

`user` object shape: {id, email, name, is_admin, scopes} (scopes is []
until scope enforcement is enabled; a foreign-principal request is
always 401).

### 19.2 Session semantics

- **Access JWT**: HS256, exp = 15 min (JWT_ACCESS_TOKEN_MINUTES),
  claims include sub (user id), email, name, is_admin, scopes, iss.
  Stateless — verified on every request.
- **Refresh token**: random rt_… token; returned ONLY as an HttpOnly;
  Secure; SameSite=Lax cookie (AUTH_COOKIE_NAME, default
  joblens_refresh). The response body never contains it. **Rotation**:
  every /api/auth/refresh call revokes the presented token and issues
  a new one in the same family. **Reuse detection**: replaying an
  already-rotated/revoked refresh token revokes the WHOLE family and
  returns 401 {"detail": "Refresh token reuse detected"}.
- **Errors**: 401 {"detail": …} for bad credentials / no session /
  expired refresh; 403 {"detail": "Admin only"} for invites when the
  principal is not an admin.
- **Rate limit**: auth endpoints answer 429 after RATE_LIMIT_AUTH
  (default 10/min per client IP); /mcp after RATE_LIMIT_MCP (default
  120/min).

### 19.3 Public allowlist (explicit)

/health, /docs, /redoc, /openapi.json, /api/auth/login,
/api/auth/refresh, /api/auth/register, /api/auth/logout. Everything
else requires the Bearer header (including GET /mcp/servers, §11b).

### 19.4 MCP personal access tokens

- POST /api/mcp-tokens {name, expires_in_days?} → {mcp_token:
  "mcp_…"} — the raw token appears EXACTLY once; the backend stores
  only its SHA-256 hash.
- Validate by sending `Authorization: Bearer mcp_…` to POST /mcp
  (Streamable HTTP, §11b). Revoked/expired tokens → 401.
- The frontend MCP page manages creation/list/revocation; the
  ConnectGuide example config shows the expected header.

### 19.5 Invitations

- Invitations are the only way to create accounts. The very first
  admin is bootstrapped via create_admin.py (env/CLI, not HTTP).
- POST /api/auth/invites {email?, expires_in_hours?} — when email is
  set, /api/auth/register only accepts that exact email.
- POST /api/auth/register {invite_token, email, password, name?} —
  single-use; reused/expired/foreign invitations all answer 401
  {"detail": …} (indistinguishable on purpose). Passwords are
  argon2-hashed; minimum length 8.

### 19.6 Environment & secrets

JWT_SECRET (REQUIRED in production, ≥32 bytes for HS256),
JWT_ISSUER (default joblens), JWT_ACCESS_TOKEN_MINUTES (15),
AUTH_REFRESH_TOKEN_DAYS (30), AUTH_COOKIE_NAME (joblens_refresh),
AUTH_COOKIE_DOMAIN (set the eTLD+1, e.g. domain.com, so app./api.
subdomains share the session cookie), ADMIN_EMAILS (comma list for
create_admin.py), MCP_ALLOWED_HOSTS (Host allowlist for DNS-rebinding
protection), RATE_LIMIT_AUTH, RATE_LIMIT_MCP. Never commit values.
