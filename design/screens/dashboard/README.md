# Screen: Overview (Dashboard)

Stitch: **JobLens Overview Dashboard** (`projects/5444440634220208006/screens/4ff9207adee44be29809de8f5e9387fa`)
Variants: **Loading** (`2240f08d3ec24b2b81e23cec9cb7dea1`), **Error** (`9595e24326c848f7bb7c1bcf04a44591`)

## Purpose
Operational landing view. KPI-driven, "visually analytical, minimally
decorated." Refresh cadence is polling every 30s (Live chip shows "updated Xm ago").

## Layout
Sidebar + top bar (shell) → PageHeader ("Overview", subtitle, Refresh) →
6 KPI cards → analytics row (Jobs over time 60% | Analysis status 40%) →
bottom row (Top skills | Recent jobs).

## KPIs — data sources (API contract §9)
| KPI | Source | Field |
|---|---|---|
| Total Jobs | `GET /jobs/stats` | `total` |
| Applied | `GET /jobs/stats` | `applied` |
| Unapplied | `GET /jobs/stats` | `unapplied` (= total − applied) |
| Walk-ins | `GET /jobs/stats` | `walkins` |
| Pending Analysis | `GET /jobs/analysis/stats` | `pending` |
| Analyzed (completed) | `GET /jobs/analysis/stats` | `completed` |

Processing/failed analysis counts may be shown as a status strip (same
endpoint: `processing`, `failed`), not as added KPI cards. Footer facts:
`analysis_version`, `analysis_retries_configured`.

### Derived (allowed, computed client-side; document growth)
- "Jobs over time" — binned client-side from `discovered_at` of `GET /jobs`
  items in range (7D/30D/90D; note: requires a large page_size or successive
  pages for full history).
- "Avg jobs/day" — derived from the chart bins.
- "Top skills" — frequency count of `skills[]` across analyzed jobs.
- "Companies tracked", "unique tags" — distinct count from list payloads.
- "Worker status" — derived: last `GET /worker/runs` item status →
  idle (completed) / running / failed-at (<i>idle is a UI label, not an API value</i>).

## Charts
- Single series `brand.primary`, area fill → transparent, `#EEF1EC` gridlines,
  minimal axes; hover tooltip ("Oct 24 · 12 new jobs"); subtle draw-in.
- Loading: skeleton chart panel. Empty: "No data for this range yet." Error:
  muted "Unable to load."

## Recent jobs
5 compact rows: title/company/location micro, source label, AnalysisStatus,
relative time. Card → "View all jobs →".

## States
- Loading — every KPI number and chart is skeleton; subtitle "Loading live
  data…", refresh spinner (Stitch variant).
- Error — banner under header: "Can't reach the backend" + backend `detail`
  text + Retry + "polling continues every 30s"; KPIs show "—", charts show
  "Unable to load" (Stitch variant).
- No dedicated empty variant needed on first-run (same as error layout except
  empty-state copy); the Jobs screen owns the canonical empty example.
