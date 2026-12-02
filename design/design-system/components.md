# JobLens Component System

Visual component inventory implemented in the Stitch screens. Build only what
is justified by these specs — no speculative variants. Tailwind +
React+TS implementation maps 1:1.

## Shell & navigation

### AppShell
Composition: `Sidebar | TopBar | <main> content </main>`.
Desktop: sidebar 256px expanded / 64px collapsed (icon+tooltip mode), main
content `gutter 24px`, content max-width per screen (1080–1280px).
Mobile: no sidebar — `MobileTopBar` + slide-in `NavigationDrawer`.

### Sidebar
White surface, 1px right `neutral.border`. Brand slot (Wordmark + collapse
toggle). Groups with `microCaps` labels: WORKSPACE (Overview, Jobs, Analysis,
Skills, Tags), OPERATIONS (Scraper Runs), SYSTEM (Settings). Item: 40px, icon
20px + label 14px/500; active = `neutral.surfaceAlt` pill + `brand.primary`
icon/text + 2px left accent; hover = `neutral.surfaceAlt`. Optional count badge
(e.g. Jobs → total jobs). Footer: avatar + name + "Local workspace".

States: expanded; collapsed (icons + tooltips); active; hover; reduced (product
token drives brand slot).

### TopBar
56px, white, 1px bottom border. Left: breadcrumb "Workspace / <Screen>".
Center-left: global search input (icon + placeholder "Search jobs, skills,
tags…" + `⌘K` keycap). Right: `⌘K` Command button (outline), bell
(`NotificationCenter` with unread dot), avatar menu. Mobile: brand + hamburger
+ bell.

### CommandPalette
Trigger: `⌘K` or top-bar button. Overlay: scrim + 640px panel, `radius.lg`,
`shadow.overlay`. Input + grouped results: NAVIGATE (Go to Overview / Jobs /
Analysis / Skills / Tags / Scraper Runs / Settings…), ACTIONS (Refresh data,
Run scrape now, Open advanced filters), JOBS (live search via `GET /jobs?search=`).
Footer: "↑↓ navigate · ↵ select · esc close". Motion: fade + 8px drop, 200ms.

### NavigationDrawer (mobile/tablet<768)
84% width slide-in from left, scrim. Same nav model as sidebar (with counts).
Focus-trap, Esc/backdrop to close.

## Data display

### PageHeader
`headline-lg` title + `body-sm` subtitle + right-side actions (e.g. Refresh
outline button). Breadcrumb lives in TopBar.

### KpiCard
White, `radius.md`, 1px border, 24px padding. `microCaps` label + `kpi-lg`
number (tabular-nums) + optional semantic dot/delta. Count-up on first load.
Only API-derived stats (`GET /jobs/stats`, `GET /jobs/analysis/stats`, and
client-side derivations from job lists). Null/zero → muted "—" or "0".

### ChartCard
Title + optional segmented control (7D/30D/90D). Line/area series in
`brand.primary` on `#EEF1EC` gridlines, minimal axes. Hover → small tooltip
card ("Oct 24 · 12 new jobs"). Subtle draw-in animation. Empty → "No data for
this range yet"; loading → skeleton; error → muted "Unable to load".

### JobCard
White card, 16px padding. Title `headline-sm`, company `body-sm` muted, meta
`micro` (location · work_mode · employment_type), bottom row: 2–3 SkillChips +
AnalysisStatus badge + source label + relative time. States: default, hover
(border `neutral.borderHover` + `shadow.card`), selected (`brand.primary`
border + tint), applied (badge), walk-in (badge), fresh (small `brand.accent`
dot for newly discovered), processing (badge + hairline progress), keyboard
focus ring. Data: card fields come straight from `GET /jobs` items — no
separate detail fetch required.

### JobDetail blocks
- JobHeader: title, company line, badge pills (work_mode/employment_type/
  seniority/category), meta grid (experience, salary, posted/discovered,
  education summary, source, url), action row.
- AnalysisStepper: Pending → Processing → Completed → Failed reached-step
  visual (semantic dots + connector).
- IntelligenceCard: strictly structured label/value grid + SkillChips +
  TagChips from analysis fields. Caption "Derived from LLM analysis". No prose.
- RawDescriptionCard: "SOURCE ORIGINAL" label + sanitize-safe JD text with
  fade-out edge + "View full page" affordance. The JD is authoritative; never
  replaced by generated prose.
- AppliedActions: Mark as Applied / Mark Walk-in / Open original / Copy link;
  loading spinners during PATCH; optimistic toggle with toggle-off affordance.

### StatusBadge / SemanticBadge
Pill: tint bg + base text + optional dot. Values map 1:1 to API enums
(`analysis_status`, applied/walk-in, run status).

### SkillChip / TagChip
- SkillChip: `neutral.surfaceAlt` bg, hairline border, 13px ink text; hover →
  `brand.primary` border/text (navigates to Jobs `?skill=<name>`).
- TagChip: outline style with warm neutral text to distinguish from skills;
  hover → link affordance (Jobs `?tag=<name>`).

### FilterChip
Selected filter display in bars: `brand.accentSoft` bg + `brand.primaryHover`
text + ✕ clear affordance; "Clear all" text link.

### MetadataRow
`micro` muted label over `body-md` ink value; used in intelligence/detail
grids. Unknown values render "—".

## Input & selection

### Input / Select / MultiSelect
36px height desktop (44px touch), white fill, 1px `neutral.border`,
`radius.md`, focus = `brand.primary` border + soft ring. Labels above
(`label-md`), error text 12px red below.

### Checkbox / Radio / SegmentedControl
18px controls, `brand.primary` selected state; segmented for
Any/Applied/Not-applied style choices and tab switches.

### Switch (Settings only)
40px track style, restrained; used for notification toggles (prepare-only) and
motion preference.

## Overlays & feedback

### Drawer (right, filters)
360px desktop overlay, `radius.lg`, scrim. Sections per supported filters
(ememployment_type, tags, analysis_status, source, applied/walkin match, location,
posted date range). Footer: "Clear all" + primary "Apply filters". Mobile:
full-height bottom sheet with grab handle.

### Modal
Rare; same surface/radius/shadow as command palette.

### Toast
Bottom-right (desktop) / above safe-area (mobile): white, border, shadow, icon
tile, `body-sm` text, auto-dismiss progress underline. Enter/exit = fade + 8px.

### EmptyState
Icon in `neutral.surfaceAlt` circle (Lucide), `headline-sm` title, `body-sm`
explanation of *why* it's empty, secondary/primary action when one exists.
Voice per screen (see screens docs) — never generic.

### Skeleton
Flat `neutral.surfaceAlt` blocks (6–8px radius) matching the real component's
layout, shimmer sweep. Used on every screen's loading state.

### ErrorState / ErrorBanner
Semantic red block: alert icon tile + "Can't reach the backend" + detail line
(`{"detail": …}` from the backend error contract) + "Retry now" button +
"Last checked 12s ago · polling continues every 30s" micro. Calm, actionable.

### DataTable (runs/queue)
Min 44/48px rows, thin hairline dividers, no zebra, sticky header
(`microCaps`), expandable rows for error detail. Never overflows horizontally
on mobile — collapses to stacked cards instead.

### Pagination
"Page X of Y · N jobs" + Prev/Next. `has_next = page < pages`,
`has_previous = page > 1` (derived — the API returns only `page/page_size/
pages/total`).

### Tabs
Segmented style unit (Skills | Tags; Analysis queue filters). Active =
underline or `brand.accentSoft` pill; counts in superscript-ish micro.

### RefreshButton + PollingIndicator
Outline button with rotate-cw icon; "Live · updated Xm ago" micro text with a
small green pulsing dot on `neutral.surfaceAlt` chip. Signals the polling model.
