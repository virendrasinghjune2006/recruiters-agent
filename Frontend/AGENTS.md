# JobLens Web — Agent Handbook

Frontend for JobLens (`/` dashboard, `/jobs`, `/jobs/:id`, `/analysis`,
`/logs`, `/skills`, `/runs`, `/settings`, `/mcp`, `/__design` design-system gate).
Vite + React 19 + TypeScript (strict) + Tailwind v4 + TanStack Query v5 +
react-router v7.

## Run

```bash
npm run dev      # http://localhost:5173
npx tsc --noEmit # must pass clean before any hand-off
npm run build    # production gate
```

Backend expected at `http://localhost:8000` (override with
`VITE_API_BASE_URL` in `src/config/api.ts`). Run it from the sibling
`Backend/` folder: `python -m uvicorn app:app --port 8000 --host 127.0.0.1`.

## Hard rules (do not violate)

1. **No invented backend fields or actions.** Source of truth is the backend
   → `../Docs/api/api-contract.md` → OpenAPI. If the backend doesn't return it, the UI
   shows `—` (the `display()` helper) or declares a documented derivation.
2. **No fake/mock data anywhere.** Empty states must be honest.
3. Statuses are lowercase enums (case-sensitive): `analysis_status` ∈
   pending/processing/completed/failed; run status ∈ running/completed/failed.
4. `POST /worker/scrape` is synchronous and can take minutes — always warn.
5. Never mutate the golden dataset (131 jobs) with test records; use
   disposable `POST /jobs` records and delete them after.
6. Tokens only — components must not use raw hex/rgba colors (the only
   legitimate exception: the white checkbox glyph on brand fill and
   data-driven inline styles like chart geometry / token `var()` reads).

## Architecture

```
src/
  app/            providers (QueryClient + connectivity watch), router
  components/
    ui/           primitives: Button, Input, Chips, StatusBadge, Drawer,
                  Modal, Toast, SegmentedControl, Controls (Switch/Checkbox/
                  Radio/InfoStrip), Tooltip, Skeleton/Spinner
    domain/       composed: KpiCard, ChartCard, JobCard, MetadataRow/Grid,
                  AnalysisStepper, Pagination, States (Empty/Error),
                  DataTable, FilterPanel, PageHeader, Wordmark, RefreshButton
    shell/        AppShell, Sidebar/NavigationDrawer, TopBar,
                  CommandPalette, NotificationCenter, nav-model
  features/       feature pages: dashboard, jobs, analysis, logs, skills,
                  runs, settings — colocate feature-specific code here
  hooks/queries.ts  single source of query keys + all query/mutation hooks
  lib/api/        hand-typed fetch layer (Orval skipped: OpenAPI lacks
                  response schemas); http.ts wraps errors as ApiError{status}
  lib/connection.ts  global backend-connectivity store (banner in AppShell)
  types/          mirrors of backend schemas (types.ts from app.py)
  styles/         tokens.css (@theme tokens) + global.css
```

Data fetching rules:
- All server access goes through `hooks/queries.ts` hooks. Don't call
  `lib/api` directly from components.
- Operational screens poll ~30s; `staleTime: 10s`; no retry for 4xx.
- Client-side derivations (allowed, documented): dashboard aggregates and
  Skills/Tags taxonomy — from real `GET /jobs` payloads only.

## Known quirks

- **Tailwind v4 width conflict**: conflicting width utilities on one element
  resolve unpredictably — set widths via a wrapper `<div className="w-…">`
  around `Input`/`Select`, not via their own className.
- `analysis_status` strings are lowercase; UI capitalizes for display only.
- The notification center is derived from live query transitions and is
  local-only (backend has no notifications API) — resets on reload.
- Filter drawer applies changes instantly (deviation from Stitch's
  "Apply" flow — documented in design-decisions.md).
- Tablet ≥1024 shows the full sidebar (no icon rail) — documented deviation.
- **MCP page (`/mcp`)**: metadata via `GET /mcp/servers` (Docs/api/api-contract §11b;
  backend introspects the live server — no hardcoded tools). Endpoint URL
  derives from `VITE_MCP_URL` / `API_BASE_URL` in `src/config/api.ts`. The
  page shows NO live connection status and NO fixed protocol version (the
  `/mcp` surface is MCP protocol, not REST; version is session-negotiated).
  Copy-URL falls back to an in-page manual-copy well — no fake success.

## Verification habits

- Screenshots land in repo root via Playwright MCP (`*.png`).
- Every page must handle: loading (skeletons), empty (honest copy),
  error (ErrorState + Try again), and backend-down (global banner +
  last-known data). No fake data anywhere, including the error path.
