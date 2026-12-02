# JobLens Responsive Strategy

Responsive is first-class: breakpoints transform components, they never shrink
desktop layouts. Reference canvases in the Stitch project:

| Device | Canvas | Stitch screens |
|---|---|---|
| Desktop | 1440×900 (screens ~1280w) | All desktop screens |
| Tablet | 1024×768 | "Tablet Job Explorer" |
| Mobile | 390×844 (design 320–767 range) | "Mobile Overview / Jobs List / Job Detail / Drawer / Filters" |

## App shell

| Element | Desktop ≥1024 | Tablet 768–1023 | Mobile <768 |
|---|---|---|---|
| Navigation | Expanded sidebar 256px | Icon rail 64px + tooltips | Top bar + slide-in drawer |
| Top bar | Full (breadcrumb + search + ⌘K + bell + avatar) | Search collapses to icon; ⌘K persists | Brand + hamburger + bell |
| Content | gutter 24px | gutter 24px | gutter 16px |

Sidebar collapse behavior (all devices accepted triggers for desktop): toggle
in sidebar brand slot and keyboard shortcut; width animates 200ms; collapsed
items are icon-only with hover tooltips; active item keeps tinted pill.

## Screen transformations

### Overview (Dashboard)
- Desktop: 6 KPI cards in a row; analytics row 60/40; bottom row 2 columns.
- Tablet: KPI grid 3×2; analytics stack.
- Mobile: top bar; KPI grid 2×2; every chart card full-width with readable
  ticks (thin labels allowed to hide alternates, never distort); "Top skills"
  becomes a horizontally scrollable chip row.

### Job Explorer (jobs)
- Desktop: filter bar + master-detail split (list ~420px | detail preview).
- Tablet: split retained, tightened; list pane ~360px; chips condensed to
  "Python +2"; detail actions compress to one 40px row + overflow ⋯ menu.
- Mobile: **list → full-screen detail → back** (no split). Sticky top app bar
  (back chevron, "Job #<id>", external-link). Filter bar → horizontal
  dropdown pills + funnel with active-count dot. Pagination → in-list "Pull up
  for more" with skeleton hint + "Page X of Y" micro row.

### Advanced filters
- Desktop: right-side drawer 360px overlay.
- Tablet: right drawer 320px.
- Mobile: full-height bottom sheet (~80% height) with grab handle; sticky
  footer ("131 results match" + primary "Apply filters"); all rows ≥44px.

### Job Detail
- Desktop: two-column (70/30) with sticky right rail (apply card, analysis
  health, related skills).
- Mobile: single column stack; header card → actions row (horizontal scroll,
  44px targets) → intelligence card (stacked rows) → raw JD card (collapsed
  with "Read full description" expander).

### Analysis center
- Desktop: summary band + queue table + right activity panel.
- Tablet: activity panel moves below the table.
- Mobile: summary band as 2×2 grid; queue rows become compact cards (title +
  badge + age + inline actions); error detail expands inline. Same
  semantic pulse optics ("Mobile Analysis Center" in Stitch).

### Skills & Tags
- Desktop: 3-column skill card grid; tags 2-column.
- Tablet/mobile: 2-col → 1-col cards, meters full-width; tab control stays.

### Scraper Runs
- Desktop: runs table with emails/jobs compound columns.
- Mobile: table transforms to run cards (run id, status badge, duration, then
  compact "email→job" summary lines); errors expand inline. No horizontal
  scrolling data grids ("Mobile Scraper Runs" in Stitch).

### Settings
- Desktop: left mini-rail + content column (max 840px).
- Mobile: nav rail becomes horizontal segmented tabs above the content.

## Hard rules
- Tables/cards never cause uncontrolled horizontal overflow.
- Charts stay readable (labels may thin out; data may never falsify).
- Touch targets ≥44px on <1024px.
- The Job card on mobile keeps: title, company, meta, status badge, tap → detail.
- Empty/loading/error components adapt layout (centered column on mobile;
  full-width rows on desktop), never disappear.
