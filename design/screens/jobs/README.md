# Screen: Job Explorer (Jobs)

Stitch: **JobLens Job Explorer** (`projects/5444440634220208006/screens/f7915f65b32844589053ca9ca919a887`)
Variants: **Empty** (`eb4615e91b5641d783b6037fee1ad596`), **Loading** (`0e95436bc5a04c5e9abfea82888490e8`)
Mobile: **Mobile Jobs List** (`b148c391bbd949c58cc3ff625987a651`), **Mobile Filters sheet** (`16219282c8724246a9ff78fa339152c5`)

## Purpose
Primary discovery workspace. Desktop: master-detail split. Mobile: list →
full-screen detail.

## Left pane — Job list
- Header: "Jobs" + total count; view toggle (list cards — default) + sort icon,
  Filters funnel button with active-filter dot.
- Filter bar (top): search ("Search title, company, role…" → `search` param)
  + dropdown triggers: Category (`category`), Work Mode (`work_mode`),
  Seniority (`seniority`), Analysis (`analysis_status`), "More filters".
- Active filter chips (removable) + "Clear all".
- Job cards (see JobCard component). Loading → skeletons; hover; selected
  (`brand.primary` border); applied / walk-in badges; processing card with
  amber badge + hairline shimmer; fresh discovery dot in `brand.accent`.
- Pagination footer: "Page X of Y · N jobs" + Prev/Next. Derive
  prev/next from `page`/`pages` (no has_next in API — contract §5/§13).
  List ordering is fixed newest-first (`discovered_at` desc) — no sort control
  claimed beyond that visual hint (discovery order only).

## Right pane — preview
Job header (title, company·location, badge pills, experience, salary) →
actions (Mark as Applied `PATCH /jobs/{id}/applied?value=true|false`; Mark
Walk-in `PATCH /jobs/{id}/walkin`; Open original → `url`; Copy link; ⋯ menu) →
analysis strip (status · version · attempts · age from
`GET /jobs/{id}/analysis`) → intelligence grid cards (Classification:
`category` `role` `seniority` `work_mode` `employment_type`; Requirements:
`skills[]` chips, experience range + requirement, education level/degree/field/
requirement; Tags: `tags[]` + source + timestamps) → raw JD card (collapsed
preview + "View full page").

## Filters — exact `GET /jobs` params (contract §5)
Search bar: `search` (substring across title/company/location/description/
source/role — treat as role-oriented title search; not semantic search).
Top bar dropdowns: `category`, `work_mode`, `seniority`, `analysis_status`
(case-sensitive lowercase), `source`, `company`, `location`,
`employment_type`, `skill`, `tag`, `is_applied`, `is_walkin`,
`posted_after/before`, `discovered_after/before`.
Open questions → `employment_type`/`seniority` enum values rendered from
contract enums (Intern…Lead; Full Time…Temporary). OR-combination is not
supported by the backend — repeated filters are not allowed; two-request
merge strategy reserved for future need, not UI today.

Advanced drawer (right / bottom sheet on mobile) organizes: Employment Type,
Tags, Analysis Status, Source, Applied/Walk-in segmented, Location, Posted
range. Applies via Apply button → re-fetch page 1.

## States
- Loading: card skeletons in list matching card footprint; detail pane
  skeleton scaffold (title/labels/bars). "Loading jobs…" + spinner.
- Empty: "No jobs found." + "Nothing matches the current filters. Distribution
  counts as new jobs arrive via scraper runs." + Clear filters + "Run scrape
  now →". Detail pane shows lighter "Select a job…" state.
- Error: banner + retry (same pattern as Dashboard error).
- No skills/tags shown pre-analysis: cards simply omit chips (`skills[]` empty
  until analyzed).
