# JobLens Frontend Structure (for the import phase)

> Prepared during the design phase as a plan only. No production code exists;
> creation of this tree happens only when the user explicitly authorizes the
> import/implementation phase.

## Stack

- **Vite + React + TypeScript + Tailwind CSS**
- **TanStack Query** for data fetching + polling (`refetchInterval: 30_000`) —
  the backend is polling-based HTTP only; **no WebSockets**.
- Tokens as CSS custom properties (see `design-system/tokens.md`) → dark mode
  later = variable re-map, not component changes.
- Dev server port 5173 is already allowed by the backend CORS env
  (`JOB_SCRAPER_CORS_ORIGINS` default includes 5173).

## Repository placement

The repo root is the Recruiter Agent project and contains `Backend/` plus
`Frontend/`. The frontend lives in `Frontend/` and the backend in `Backend/`.

## Tree

```text
web/
├── index.html
├── package.json
├── vite.config.ts
├── tailwind.config.ts               ← theme.extend reads CSS-vars from tokens
└── src/
    ├── main.tsx
    ├── app/
    │   ├── router.tsx               ← route table below
    │   ├── providers.tsx            ← QueryClientProvider + ToastProvider
    │   └── App.tsx                  ← AppShell composition
    ├── config/
    │   ├── brand.ts                 ← product-name token ("JobLens" — rename once)
    │   └── api.ts                   ← base URL (http://localhost:8000)
    ├── styles/
    │   ├── global.css
    │   └── tokens.css               ← brand/neutral/status/motion/z-index vars
    ├── types/                       ← mirrored from ../Docs/api/api-contract.md
    │   ├── job.ts                   ← Job object (§4) — every field nullable
    │   ├── analysis.ts              ← GET /jobs/{id}/analysis + /jobs/analysis/stats
    │   ├── worker.ts                ← worker run objects (§11)
    │   └── pagination.ts            ← { items, total, page, page_size, pages }
    ├── lib/
    │   ├── api/
    │   │   ├── http.ts              ← fetch wrapper; parses {"detail"} errors
    │   │   ├── jobs.ts              ← GET /jobs (all filters), GET/POST/PATCH/DELETE /jobs/{id},
    │   │   │                          PATCH /jobs/{id}/applied|walkin (?value=)
    │   │   ├── stats.ts             ← GET /jobs/stats, GET /jobs/analysis/stats
    │   │   └── worker.ts            ← GET /worker/runs, GET /worker/runs/{id}, POST /worker/scrape
    │   └── format/                  ← relativeTime, tabular numbers, HTML sanitize (raw JD)
    ├── hooks/
    │   ├── use-polling.ts           ← polling wrapper (30s cadence, reduced-motion safe)
    │   ├── use-media-query.ts       ← bp.mobile/tablet/desktop
    │   └── use-cmd-k.ts             ← global ⌘K listener, focus trap, esc
    ├── components/
    │   ├── ui/                      Button, Input, Select, Checkbox, Radio,
    │   │                            SegmentedControl, Switch, Tabs, Tooltip,
    │   │                            Skeleton, Toast, Modal, Drawer, Popover
    │   ├── shell/                   AppShell (sidebar 256↔64 + top bar),
    │   │                            Sidebar, TopBar, NavigationDrawer (mobile),
    │   │                            CommandPalette, NotificationCenter
    │   └── domain/                  JobCard, StatusBadge, SkillChip, TagChip,
    │                                FilterChip, KpiCard, ChartCard, MetadataRow,
    │                                AnalysisStepper, EmptyState, ErrorState,
    │                                Pagination, DataTable, FilterPanel, PageHeader,
    │                                RefreshButton, Wordmark
    └── features/
        ├── dashboard/               DashboardPage: KPI grid (stats endpoints),
        │  components/…                Jobs-over-time + Analysis status charts,
        │                              Top skills + Recent jobs; derived
        │                              aggregations here (bins, counts).live chip
        ├── jobs/                    JobExplorerPage: master-detail; FilterBar +
        │                              right FilterPanel (mobile bottom sheet);
        │                              use-job-list hook (all query params);
        │                              optional table view (ALT, cards are default)
        ├── job-detail/              JobDetailPage: /jobs/:id single fetch;
        │                              IntelligenceCard, RawDescriptionCard
        │                              (sanitized JD), AppliedActions (PATCH
        │                              applied/walkin), AnalysisStepper, retry
        │                              (POST /jobs/{id}/analysis/reset) on failed
        ├── analysis/                AnalysisPage: ops band + queue
        │                              (GET /jobs?analysis_status=pending|processing|
        │                              completed|failed) + retry/reset actions
        ├── skills/                  SkillsPage: Skills | Tags tabs; counts derived
        │                              client-side from job payloads (API has no
        │                              /skills or /tags yet — contract §18); chips
        │                              navigate to /jobs?skill= / ?tag=
        ├── runs/                    RunsPage: GET /worker/runs list + details;
        │                              "Run scrape now" = POST /worker/scrape with
        │                              "can take minutes" messaging + loading state
        ├── mcp/                     McpPage + McpServerCard + CopyMcpUrlButton
        │                              + ConnectGuide + mcp-groups: GET
        │                              /mcp/servers metadata only; real endpoint
        │                              URL derived from config (see ../Docs/architecture/mcp.md);
        │                              copy → Copied ✓ → manual-copy fallback
        └── settings/                SettingsPage: minimal (appearance, motion,
                                       prepare-only notification toggles)
```

## Route table

| Path | Screen | Notes |
|---|---|---|
| `/` | Overview | KPIs, 2 charts, top skills, recent jobs |
| `/jobs` | Job Explorer | master-detail desktop; list mobile |
| `/jobs/:id` | Job Detail | full page; mobile detail target |
| `/analysis` | Analysis ops center | queue + retry/reset |
| `/skills` | Skills & Tags | `?view=tags` renders Tags view |
| `/runs` | Scraper Runs | |
| `/mcp` | MCP Servers | connect-external-clients page; System nav group |
| `/settings` | Settings | minimal |

## Rules for the implementation agent

1. `types/` mirrors `../Docs/api/api-contract.md` exactly — if a field isn't there, it
   doesn't exist in the types; derive client-side where allowed and document.
2. Components never call fetch directly — only `lib/api/*` functions via
   hooks; polling config comes from `use-polling`/Query defaults.
3. Every interactive element implements the token focus ring; icon-only
   controls get `aria-label`s + tooltips.
4. Empty/loading/error states use `EmptyState`/`Skeleton`/`ErrorState` —
   copy lines come from `design/screens/<screen>/README.md`.
5. Raw JD rendering is always sanitized (contract §16 warns HTML content).
6. `analysis_status` values sent lowercase (`pending`, `processing`,
   `completed`, `failed`) — the one case-sensitive filter (contract §5).
7. No auth layer exists in the backend — do not build one; the profile menu is
   a local-workspace menu.
8. Respect the import boundary: build from the Hook screen set in
   `design/screens/README.md`, ignore "superseded draft" screens.

## What to build first (suggested order)

1. Scaffolding: tokens.css + tailwind config + app shell + router + http layer
2. Jobs slice (Explorer + JobCard + filters) — highest value screens
3. Job detail
4. Dashboard
5. Analysis, Skills/Tags, Runs
6. Command palette, notifications, settings
7. States pass: skeletons, empty, error, mobile/tablet breakpoints
