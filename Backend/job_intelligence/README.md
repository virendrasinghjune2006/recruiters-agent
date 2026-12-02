# JD Analyzer

The mail scraper discovers jobs and stores each URL in `jobs`. The JD analyzer consumes those records: it fetches the page, stores raw HTML separately, parses JSON-LD / embedded state / configured selectors, validates the title/company/description, structures the result with the configured LLM, and saves the JD and structured fields back to the same job row. Pages that cannot be parsed reliably use cleaned visible text as the LLM input. The existing `analysis_status` lifecycle and `/analysis/run` API run this unified flow.

The persistent browser profile remains owned by `Backend/apply_agent`. Fetching attaches to its Chrome DevTools Protocol endpoint (`CHROME_CDP`, default `http://127.0.0.1:9222`) and never closes the browser.

## Code layout

The root keeps the main integration modules (`routes.py`, `mcp.py`, `pipeline.py`, and the analyzer coordinator). Supporting code is grouped by responsibility: `stages/` contains fetch, parse, structure, and persistence helpers; `providers/`, `contracts/`, `storage/`, `support/`, and `parsing/` contain their related modules. API and CLI workers live together in `workers/`.

## Statuses

`jd_pipeline_status`: `pending` -> `html_fetched` -> `parsed` -> `processing` -> `completed`, or `failed`. Failures record `failed_stage`, `error_message`, `last_error`, and increment `retry_count`. A retry resumes from stored HTML when available. Completed jobs are skipped unless `fetch --force` or a reparse is requested.

## Commands

Run from `Backend/` with the configured database environment:

```powershell
python -m job_intelligence.workers.pipeline_worker fetch --limit 20
python -m job_intelligence.workers.pipeline_worker parse --limit 20
python -m job_intelligence.workers.pipeline_worker reparse --site example.com --parser-version builtin-1
python -m job_intelligence.workers.pipeline_worker run-worker
python -m job_intelligence.workers.pipeline_worker run-worker --watch --interval-seconds 900
python -m job_intelligence.workers.pipeline_worker stats
```

`fetch --force` refetches all jobs. `run-worker` resumes `pending`, `html_fetched`, `parsed`, interrupted `processing`, and retryable `failed` records. `run-worker --watch` polls continuously; the default interval is 900 seconds. `stats` groups outcomes by site, parse method, and pipeline status. The API worker and CLI share this pipeline implementation. The migration is `storage/001_jd_pipeline.sql`; startup also applies its idempotent equivalent.

## Parser configuration

Built-in parsing prioritizes JSON-LD `JobPosting`, then embedded application state, then CSS selectors. It includes selectors for Internshala and Indeed pages. Detected anti-bot verification pages are recorded as fetch failures instead of being treated as job descriptions. Additional site selectors can be versioned as JSON under `parser_configs/<domain>/<version>.json`, for example:

```json
{
  "domain": "jobs.example.com",
  "selectors": {
    "title": "h1.job-title",
    "company": "[data-company]",
    "description": "main.job-description"
  }
}
```

The registry only loads JSON selector configurations; it never imports or evaluates generated Python. LLM-proposed selectors are syntax-filtered and saved as JSON for future parses. Review the saved file before relying on a site-specific configuration.

## Configuration

All settings use environment variables and documented defaults:

| Variable | Default | Purpose |
|---|---:|---|
| `JD_LLM_PROVIDER` | `groq` | Primary LLM provider (`groq` or `gemini`) |
| `JD_LLM_FAILOVER_PROVIDER` | unset | Optional secondary provider when primary quota is exhausted |
| `JD_LLM_EXTRACT_MODEL` | `openai/gpt-oss-20b` | Groq structuring model |
| `JD_LLM_FALLBACK_MODEL` | `openai/gpt-oss-120b` | Groq model for difficult/fallback structuring |
| `JD_GEMINI_MODEL` | `gemini-2.0-flash` | Gemini failover model |
| `JD_MAX_INPUT_TOKENS` | `3000` | Approximate per-JD cleaned-text cap |
| `JD_MAX_BATCH_TOKENS` | `4000` | Approximate input budget per request |
| `JD_MAX_BATCH_JOBS` | `3` | Maximum jobs per request |
| `JD_LLM_RPM` / `JD_LLM_RPD` | `30` / `1000` | Rolling request budgets |
| `JD_LLM_TPM` / `JD_LLM_TPD` | `7000` / `200000` | Rolling token budgets |
| `JD_LLM_MAX_RETRIES` | `5` | 429 retries and failed-job retry ceiling |
| `JD_HTML_DIR` | `job_intelligence/jd_files` | Raw HTML storage directory |
| `JD_PARSER_CONFIG_DIR` | `job_intelligence/parser_configs` | Site selector JSON directory |
| `CHROME_CDP` | `http://127.0.0.1:9222` | Existing persistent Chrome endpoint |

Token counts are conservative character-based estimates to avoid requiring a tokenizer package. Provider-level limits vary by account/model; set these values to the active account's actual limits. Groq requires `GROQ_API_KEY`; optional Gemini failover requires `GEMINI_API_KEY` and `pip install google-genai`.

Run tests from `Backend/` with `python -m pytest job_intelligence/tests -q`.
