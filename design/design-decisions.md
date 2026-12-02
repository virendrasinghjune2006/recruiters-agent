# JobLens Design Decisions

Locked decisions for the JobLens frontend design phase. This file is the
change-record; any new decision made later gets appended with a date.

## Context
- Backend: FastAPI + PostgreSQL at `http://localhost:8000`, fully documented in
  `../Docs/api/api-contract.md` (frozen 2026-10-27). MCP tool layer exists but is NOT a
  frontend surface.
- Official design pass executed in **Stitch** (project `JobLens`,
  `projects/5444440634220208006`, design system asset `assets/12869556261311032957`).
- This phase produced designs + docs only. **No production frontend code was
  imported or implemented.** Import happens only when the user explicitly
  authorizes it.

## Locked decisions

1. **Product name** — `JobLens`, stored as a brand token (see
   `design-system/brand.md`); rename later = change one token + Wordmark.
2. **Visual direction** — Modern SaaS: clean, minimal, premium, operational,
   medium/high density. Prohibited list: neon, gradients, glassmorphism,
   cyberpunk/AI-cliché decoration, emoji, icon-only important actions.
3. **Theme** — light-first; all visuals flow through semantic tokens
   (`design-system/tokens.md`) so a dark theme is a token re-map, not a redesign.
   Dark mode control is shown disabled/"planned" in Settings.
4. **Colors** — brand palette `#5C7057 / #89A482 / #ACC5A6 / #D1EDD3` is
   identity-only. Status semantics are separate (pending neutral, processing
   amber, completed green, failed red, applied positive, walk-in blue).
5. **Typography** — Inter only, weights 400/500/600, fixed scale
   (`type.*` tokens), tabular-nums for data.
6. **Shell** — collapsible sidebar (256↔64px) + top bar (breadcrumb, search,
   ⌘K, bell, avatar). Nav groups: Workspace (Overview, Jobs, Analysis, Skills,
   Tags), Operations (Scraper Runs), System (Settings). Mobile: top bar +
   slide-in drawer. Tablet: icon rail.
7. **Command palette (⌘K)** — navigation + supported actions only
   (Refresh data, Run scrape now, Open advanced filters, job search results).
   No invented backend actions.
8. **Overview** — 6 KPI cards mapped strictly to `GET /jobs/stats` +
   `GET /jobs/analysis/stats`; derived metrics (jobs-over-time bins, avg/day,
   top skills, companies/tags counts, worker-status label) are computed
   client-side and documented per screen. Only two charts; both purposeful.
9. **Job Explorer** — card-based list (not dense table), master-detail
   desktop split; mobile = list → full-screen detail. Filters live in a top
   bar; advanced filters in a right drawer (desktop/tablet) / bottom sheet
   (mobile), mapped 1:1 to `GET /jobs` params. `analysis_status` values are
   sent lowercase (case-sensitive param).
10. **Job Detail** — one-call `GET /jobs/{id}`; raw JD always authoritative
    and visually separate from structured intelligence; unknown fields render
    "—"; HTML JD rendered sanitized/plain.
11. **Analysis Operations Center** — operational control room: summary band
    from `GET /jobs/analysis/stats`, queue from `GET
    /jobs?analysis_status=…`, retry via `POST /jobs/{id}/analysis/reset`.
    No unsupported operations (no bulk actions, no analysis submission UI —
    that endpoint set is MCP-only).
12. **Skills & Tags** — one page, two views; master data derived client-side
    from job payloads (§18 confirms no master endpoints); chips navigate to
    Jobs pre-filtered via `?skill=` / `?tag=`. No management operations.
13. **Scraper Runs** — visualizes exact run fields from §11; run trigger =
    `POST /worker/scrape` with "can take minutes" messaging; failed runs show
    `error_message` + recovery affordance. Screen stays supervisor-friendly.
14. **Settings** — minimal: general, appearance, prepare-only notification
    toggles. No persistence layer invented.
15. **Responsive** — desktop 1440/1280, tablet 768–1024 (icon rail), mobile
    320–767 (drawer, list→detail, bottom sheets, 44px targets, no horizontal
    table overflow). Mobile/tablet variants generated in Stitch.
16. **Motion** — documented token language: fade+translate pages, 200ms
    sidebar, 240ms drawers, card hover elevation, KPI count-up, chart draw-in,
    processing pulse, restrained failure attention, toasts, palette fade.
    `prefers-reduced-motion` collapses all movement to opacity.
17. **Polling** — UI assumes HTTP polling (~30s), never WebSockets
    (contract §29 of task / polling model); "Live · updated Xm ago" chips and
    Refresh affordances everywhere data matters.
18. **Empty/loading/error states** — every major screen state is specified
    (Stitch variants for Dashboard loading/error, Explorer loading/empty,
    Analysis empty, Scraper Runs empty; other screens reuse the same
    component patterns). Empty copy explains why empty + available action.
19. **Freshness** — relative timestamps ("3h ago"), `brand.accent` "new" dot
    for recently discovered, "recently analyzed" micro captions. Used
    sparingly to avoid timestamp noise.
20. **Accessibility** — keyboard navigation, visible 2px focus rings, semantic
    structure, contrast-checked semantic colors, accessible labels, icons
    always paired with text for important actions.
21. **Design tokens & components** — centralized; shared tokens over
    component-local arbitrary values; component inventory limited to the
    justified list in `design-system/components.md`.

## Gaps discovered (API ↔ UI, resolved by derivation or deferral)
- **Stitch edit_screens did not persist** during this session (tool reported
  success but screen HTML was unchanged after repeated checks). Resolution:
  affected screens were regenerated as corrected "(current)" replacements with
  harmonized mock totals (131) and correct backend references; superseded
  drafts are marked in `screens/README.md` and must not be imported. The
  totals themselves are placeholder mock values — the implementation binds
  live API data, illustrative figures are non-binding.
- **No skills/tags master lists** → derived client-side from job payloads
  (documented; §18 already plans `GET /skills` / `GET /tags`).
- **No has_next/pagination cursor** → derived `page < pages`.
- **No sorting param** → fixed newest-first; no sort control promised.
- **No per-filter posting counts** → filter option counts on mobile bottom
  sheet are illustrative; real implementation should compute cheaply or omit.
- **No worker "idle" state value** → derived from last run status; labeled as
  derived on the dashboard.
- **No notification infrastructure** → notification center visual only
  (prepare-only toggles in Settings).
- **No auth** → profile menu is a placeholder (Options with local workspace
  info only).
- **Analysis submission/CORS detail** → surfaces only to docs, not UI.

## Stitch workflow used
- One project per product (`JobLens`), one design system asset applied project-wide.
- Media generation via `generate_screen_from_text` with the design system
  attached; states via `generate_variants` (REFINE) or `edit_screens`
  (data-only fixes: total count harmonization 1,550 → 131; removing
  SQLite/other backend mismatches).
- Generated screens reference the Job object field names so the import agent
  can bind data without redesign.

## Implementation boundary (unchanged)
Design only. The import phase (`Stitch → React + TypeScript + Tailwind →
API contract wiring`) starts **only** on explicit user authorization.

---

## Implementation-phase decisions (2026-10-27, build)

Documented deviations and judgments made while implementing the approved
designs against the real backend. All verified in-browser.

1. **Instant-apply filters** � the "More filters" drawer applies every change
   immediately (URL params sync live); its "Apply" button only closes the
   drawer, and "Clear all" resets. Reason: React Query + URL-state make
   deferred apply friction without benefit. Replaces the Stitch footer flow.
2. **Tablet =1024 uses the full 256px sidebar** (no 64px icon rail). The
   icon-rail collapsed mode exists and is user-toggleable at all desktop
   widths instead of being width-forced.
3. **Notification center is derived + local-only.** Backend has no
   notification API; items are generated from live query transitions (run
   completed/failed, dataset growth) and reset on reload. Footer states
   "backend does not persist notifications". Bell unread dot counts items
   generated this session.
4. **Backend-down UX (graceful degradation, added during failure testing):**
   - Fresh caches ? per-page `ErrorState` ("Can't reach the backend") with
     Try again, matching the approved Error variant.
   - Cached data ? data stays visible; a global banner
     ("Backend unreachable � showing the most recent data this session
     received", `role=alert` + Try again) appears under the top bar via a
     QueryCache connectivity watch (`src/lib/connection.ts`). Any successful
     fetch (manual Try again or auto-refetch) clears it. 4xx never trips it.
5. **Jobs-over-time chart is geometry-only SVG** generated from
   `discovered_at` bins (7/30/90-day segmented range) � no chart library, per
   planar/minimal decoration rules; hover tooltip implemented as subtitle swap.
6. **Skills taxonomy cards** show count meter + up to 2 representative jobs +
   "Explore N jobs" deep link (`?skill=`/`?tag=`); sort is by usage (no
   alternate sort control until data volume justifies it � the Stitch
   "Most used ?" default is the only order).
7. **OPENAPI/typo fixes in backend were limited to operation_ids** (documented
   in manifest.backend_mods). No other backend behavior was changed.
8. **`/v1/models` health check** appears in backend logs (GET by a local
   model-probe process every ~10s); unrelated to JobLens. health endpoint is
   used only implicitly (server up/down).
9. **MCP is served by the same backend process** (mount, not standalone).
   `/mcp` (MCP over Streamable HTTP) is mounted into FastAPI in
   `Backend/app.py` (session-manager-backed lifespan, route attached per
   lifespan run so ASGI test clients that cycle lifespans keep passing).
   The old "run MCP standalone / API on :8001" plan in api-contract §2 is
   superseded; standalone `python mcp.py` still works.
10. **MCP metadata comes from a new introspection endpoint, not frontend
    hard-coding.** `GET /mcp/servers` (operation_id `get_mcp_servers`,
    api-contract §11b) reflects the live `MCPServer` object: name,
    description, instructions, transport, endpoint path, and the real
    tool inventory with docstring descriptions. Nothing fabricated.
11. **MCP page shows no live connection status and no fixed protocol
    version.** `/mcp` is MCP protocol (JSON-RPC over Streamable HTTP with
    session state), not a REST health probe; the protocol version is
    negotiated per session. Shown facts are limited to transport,
    JSON-RPC 2.0 wire format, tool count and the negotiated-on-connect
    caption (documented limitation in manifest).
12. **MCP URL is config-derived:** `VITE_MCP_URL` override, else
    `API_BASE_URL + endpoint_path` from the metadata response
    (`features/mcp/mcp-groups.ts`). No hard-coded localhost in components.
13. **Copy-URL fallback is in-page.** async clipboard → execCommand →
    manual select-and-copy well + error toast; success state button
    ("Copied ✓", 2.4s revert) + existing toast system. No navigation.
14. **Connect-guide example is clearly labeled** ("shape varies by
    client") and contains only the real, config-derived URL — no
    third-party client names are claimed as supported.
