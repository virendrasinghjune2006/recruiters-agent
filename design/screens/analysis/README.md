# Screen: Analysis Operations Center

Stitch: **JobLens Analysis Operations Center** (`projects/5444440634220208006/screens/ff4d72dacd7f400e9e5535fe1153ebdc`)
Variant: **Empty** (`projects/5444440634220208006/screens/bdbdbd87382e4c5ba7a2c28973a3a06b`)

## Purpose
Operational control room for the job intelligence pipeline — pending /
processing / completed / failed visibility with recovery affordances. Not a
generic analytics page.

## Layout
- Header: "Analysis" + "polled every 30s" + Refresh.
- **Ops summary band**: one segmented band, 4 counters with semantic dots —
  Pending / Processing (pulsing) / Completed / Failed from
  `GET /jobs/analysis/stats`. Footer facts: `analysis_version`,
  `analysis_retries_configured` (read-only — retry config is backend-env).
- **Queue view**: segmented filters All·Pending·Processing·Completed·Failed →
  `GET /jobs?analysis_status=<lowercase enum>` + `page/page_size`. Table rows:
  title, company, StatusBadge, attempts chip (from `analysis_attempts`),
  age (client-side relative time), row action: processing → spinner; failed →
  Retry + expand; completed → Inspect →. Failed expansion: soft red inset
  panel with `analysis_error` + "Retry analysis" +
  "View job ↗".
- Right panel: Live activity (from `GET /worker/runs` + queue polling; derived
  event lines), "Known behaviors" info card (has_description gate, discovered
  jobs start pending, reset → pending re-pickup), "Operations" card (Clear
  filters; note that analysis submission itself is MCP-only).

## Actions allowed by the contract
- `POST /jobs/{id}/analysis/reset` (Retry / re-analysis; moves to `pending`).
- Inspect (`GET /jobs/{id}`).
No bulk-cancel, no manual re-run, no priority field (sever — pending rows show
a seat-stateless affordance only if implemented as client-side ordering —
deferred: removed for now to avoid inventing unsupported ops).

## States
- Loading: summary band skeletons, queue table skeleton rows.
- Empty: all-zero band + "No pending analysis" + explanation + "Open Jobs"
  (Stitch variant).
- Processing rows: amber pulse; Completed: green; Failed: red + recovery.
- Failure toast/command: retry feedback = button spinner →
  updated badge; never a blocking modal.
