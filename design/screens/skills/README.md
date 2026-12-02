# Screen: Skills & Tags

Stitch: **JobLens Skills & Tags (Skills view)** (`projects/5444440634220208006/screens/8f21fe24faa849528a20ebcdc488dedf`)
Stitch: **Tags view** (`projects/5444440634220208006/screens/28e6e063b5da439d83f45175e4fc2fda`)

## Purpose
One page, two views of the same intelligence system: the skill taxonomy and
the tag taxonomy. Presented as a top segmented control: "Skills (n)" | "Tags (m)".

**Contract alignment (§18):** there are no master list endpoints
(no `GET /skills`, no `GET /tags`). Counts and listings are computed
client-side by aggregating `skills[]` / `tags[]` from job list payloads
(`GET /jobs` with `page_size=100`, then pages as needed). This is a documented
derivation, not API change.

## Skills view
- Toolbar: "Filter skills…" search, sort "Most used ▾", count micro
  ("N skills · across M analyzed jobs").
- Card grid: SkillCard = name (`headline-sm`), context line
  ("Programming · from 1 job" — category where available), usage meter
  (`brand.primary` on `neutral.surfaceAlt`) with count, representative job
  titles, footer link "Explore N jobs →" → Jobs `?skill=<name>`.
- Accessibility: skill cards are buttons (not link-styled only).

## Tags view
- Same model: TagCard grid, tag name, "Theme · appears in N jobs", usage bar,
  related jobs, "Explore N jobs →" → Jobs `?tag=<name>`.
- Info strip: "Tags are a controlled vocabulary — additions come from
  analysis, not user input. Filter jobs using `?tag=<name>`."

## Interactions
- Click a skill/tag chip anywhere in the app (cards, job detail) navigates to
  Jobs with that pre-filter.
- No management operations (create/delete/rename) — none exist in this backend
  phase.

## States
- Loading: meter skeletons.
- Empty ("No skills available"): "Skills appear here after analysis completes.
  The external LLM worker extracts and normalizes them from raw JDs." +
  "Open Analysis →" outline action. (Donut-state design: same pattern for
  Tags.) Not yet a Stitch variant — the Analysis Empty variant carries the
  visual language; generate on demand if needed.
