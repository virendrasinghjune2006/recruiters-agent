# Screen: Job Detail (full page + mobile)

Stitch: **JobLens Job Detail** (`projects/5444440634220208006/screens/ad04236b8c3145808a35da55d025d700`)
Mobile: **Mobile Job Detail** (`projects/5444440634220208006/screens/4f2995d5908d4d2096173a530ed355f8`)

## Purpose
Complete job intelligence. `GET /jobs/{id}` is the single data call (§6).

## Structure (desktop)
1. Breadcrumb "Jobs / <id> · <title>".
2. **Job header card** — title (`headline-lg`), company·location line, badge
   pills (`work_mode` `employment_type` `seniority` `category`), semantic
   AnalysisStatus + micro "analysis vN · attempts N" (`analysis_version`,
   `analysis_attempts`), meta grid: Experience (`experience` raw +
   `experience_min/max_years`, `experience_requirement`), Salary (`salary`),
   Posted (`posted_at`) · Discovered (`discovered_at`), Education summary
   (`education_level/degree/education_field/education_requirement`), Source
   chip (`source`), Job URL (`url`, truncated, external link).
   Applied state: primary button toggles to "Applied ✓" with toggle-off
   affordance (`PATCH /jobs/{id}/applied?value=false`). Walk-in likewise.
3. **Analysis lifecycle stepper** — Pending → Processing → Completed → Failed,
   reached step highlighted (semantic colors); caption "Status updates via
   polling every 30s". Failed state: red expansion with `analysis_error` +
   "Retry analysis" (`POST /jobs/{id}/analysis/reset`).
4. **Two-column**: 
   - left: *Job intelligence* strictly structured (category, role, seniority,
     employment, work mode, city/state/country, experience bounds, education
     fields, skill chips, tag chips) with caption "Derived from LLM analysis —
     not source content"; then *Original job description*: "SOURCE ORIGINAL"
     label + `jd_fetch_status` mini badge ("fetched"/"partial") + sanitized
     JD text (may contain HTML — render plain or sanitized HTML, never
     AI-rewritten) + fade edge + "View full page ↗".
   - right rail (sticky): Apply card, Analysis health card (status/attempts/
     version/analyzed_at/jd_fetch status), Skills-in-this-job card
     ("See all jobs with Python →" = Jobs filtered `?skill=`).
5. **Toast** sample: "Job marked as applied" (green check) — the designed
   toast style for status-act feedback.

## Raw vs intelligence — hard rule
The original description is authoritative and always visually separate from
the structured analysis. No generated prose, no summary fields invented.

## Null handling
Every field can be `null` — unknown values render "—" (muted) and the intelligence
card shows a subtle "pending analysis" placeholder block when
`analysis_status != completed`.

## Mobile
Single-column: back-bar → header card → sticky-ish actions row → intelligence
stacked rows → raw JD (collapsed + expander). Applied state toggles the
primary button chevron style; toast appears above safe-area.

## States
- Loading: header + grid skeletons.
- 404: EmptyState "Job not found" per error contract `{"detail": "Job not found."}`
  with "Back to Jobs".
- Processing: intelligence section shows shimmer + amber status badge.
- Failed: intelligence section replaced by failure panel + Retry.
