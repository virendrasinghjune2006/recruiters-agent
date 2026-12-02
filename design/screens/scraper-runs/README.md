# Screen: Scraper Runs

Stitch: **JobLens Scraper Runs** (`projects/5444440634220208006/screens/427c35deb7fe437085efba699a36c3ef`)
Variant: **Empty** (`projects/5444440634220208006/screens/c403134249d446dfa845f84ecd28529b`)

## Purpose
Operational monitoring of job ingestion (IMAP → email processing → job
creation). Useful to a supervisor, not over-technical — no log-wall aesthetics.

## Data — exact run object from `GET /worker/runs?limit=20` (§11)
| Display | Field |
|---|---|
| Run id | `id` (badge "#6") |
| Status | `status`: running / completed / failed (semantic: amber pulse / green / red) |
| Started | `started_at` |
| Finished | `finished_at` (— when running) |
| Duration | derived: finished − started; live shimmer while running |
| Emails | `emails_found`, `emails_processed`, `emails_skipped`, `emails_failed` |
| Jobs | `jobs_found`, `jobs_created`, `jobs_existing` |
| Errors | `error_message` (expanded row only) |

Run detail = `GET /worker/runs/{run_id}` (same shape). Started run (trigger)
= `POST /worker/scrape` (synchronous, can take minutes; failure surfaces HTTP
500 → error banner per §14; the UI must communicate "may take minutes" on the
button).

## Layout
- Header: "Scraper Runs" + running indicator (pulsing amber dot + "Run #N
  running…") + primary "Run scrape now" with micro caption "Synchronous — may
  take minutes".
- Health band: Runs total (items length is recent-history length — label as
  "recent runs"), Last run, Jobs created (last), Errors (last).
- Runs table: columns as in data table above; rows min 48px; expandable rows.
  Running row: amber pill + subtle progress bar. Failed row expanded: soft
  red inset panel with `error_message` + recovery note + "View details ↗".
  Completed expanded: inline email→job funnel ("5 emails → 3 processed → 2
  created") with tiny connector diagram.

## States
- Loading: health band + table skeletons.
- Empty: "No scraper runs yet" + explanation (first run happens after POST
  /worker/scrape; the worker ingests postings received over email) + primary
  "Run scrape now" + "First run can take several minutes" note.
- Error: run-level inside expanded row; screen-level = standard error banner
  pattern.
- Running run row must remain responsive; polling continues (no WebSockets).
