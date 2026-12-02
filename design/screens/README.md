# Stitch Screen Index — JobLens

Project: **JobLens** — `projects/5444440634220208006`
Design system: **JobLens Design System** — `assets/12869556261311032957`
(Inter, light-first, ROUND_EIGHT; full spec in `../design-system/`)

## Desktop (1440/1280)

| Screen | Stitch ID | Notes |
|---|---|---|
| Overview Dashboard | `4ff9207adee44be29809de8f5e9387fa` | shell + KPIs + 2 charts + skills + recent |
| Overview — Loading | `2240f08d3ec24b2b81e23cec9cb7dea1` | skeleton variant |
| Overview — Error | `9595e24326c848f7bb7c1bcf04a44591` | banner + retry variant |
| **Job Explorer (current)** | `c38a02cbfffe410ba2ce93df9b3e1e9b` | master-detail + filter drawer; totals harmonized to 131 |
| Job Explorer — superseded draft | `f7915f65b32844589053ca9ca919a887` | keep as composition reference only (mock total 1,550) |
| Job Explorer — Loading | `0e95436bc5a04c5e9abfea82888490e8` | skeleton variant (based on superseded draft; pattern identical) |
| Job Explorer — Empty | `eb4615e91b5641d783b6037fee1ad596` | no jobs found |
| Job Detail (full page) | `ad04236b8c3145808a35da55d025d700` | raw JD + intelligence split |
| Analysis Operations Center | `ff4d72dacd7f400e9e5535fe1153ebdc` | ops band + queue + right panel |
| Analysis — Empty | `bdbdbd87382e4c5ba7a2c28973a3a06b` | all-zero band |
| Skills & Tags (Skills view) | `8f21fe24faa849528a20ebcdc488dedf` | skill cards grid |
| Skills & Tags (Tags view) | `28e6e063b5da439d83f45175e4fc2fda` | tag cards |
| Scraper Runs | `427c35deb7fe437085efba699a36c3ef` | runs table + expansions |
| Scraper Runs — Empty | `c403134249d446dfa845f84ecd28529b` | no runs yet |
| Settings | `c4669fe85a86427596fbb9cd57699024` | minimal |
| MCP Servers | `96220db3355d440da9e3e5002dd5dcd0` | server card + endpoint well + copy + grouped tools; spec in `mcp/README.md` |
| Command Palette (⌘K overlay) | `d182fb5b1cc1458e935929765d2e9f75` | navigation + actions groups |
| Notification Center (popover) | `4accaa00ed0b494ba79c181ac7bf7a14` | 4 supported event types |
| Tablet Job Explorer | `1bb0d867247049009edbfe2e195f3887` | icon rail + compact split |

## Mobile (390×844)

| Screen | Stitch ID | Notes |
|---|---|---|
| Mobile Overview | `6a5c477e8760441ea430f3c8c3ecfc61` | 2×2 KPIs, top nav |
| **Mobile Jobs List (current)** | `cab95ae72532455989e71824fd4c44d7` | list→detail entry; totals 131 |
| Mobile Jobs List — superseded draft | `b148c391bbd949c58cc3ff625987a651` | mock total 1,550 |
| Mobile Job Detail | `4f2995d5908d4d2096173a530ed355f8` | full-screen detail |
| **Mobile Advanced Filters (current)** | `7fa95ef7019b416f809ba5acf3f72fe0` | bottom sheet; totals 131 |
| Mobile Advanced Filters — superseded draft | `16219282c8724246a9ff78fa339152c5` | mock total 1,550 |
| **Mobile Navigation Drawer (current)** | `7ad138bdccef4666b5fea92af955f3db` | hamburger drawer; 131 + FastAPI footer |
| Mobile Navigation Drawer — superseded draft | `2390bb7d6ada450f8e99a9d8ebe9200e` | SQLite footer artifact |
| Mobile Analysis Center | `62e85f5be08c491e9ccedde4ac80d90e` | 2×2 ops band + queue cards |
| Mobile Scraper Runs | `cba8a50b5cce4e4d89c78d7aecfe646f` | run cards, no data tables |
| Mobile MCP Servers | `721683fc2c85483a9e6f23f377ad1684` | full-width copy button; URL wraps, no overflow |

## Tablet (1024×768)

| Screen | Stitch ID | Notes |
|---|---|---|
| **Tablet Job Explorer (current)** | `6732282df2b84d6faa853058e9706b64` | icon rail + compact split; totals 131 |
| Tablet Job Explorer — superseded draft | `1bb0d867247049009edbfe2e195f3887` | mock total 1,550 |

## Generation notes for the import phase
- Mock data labels follow API field names (e.g. `analysis_status` values are
  lowercase; totals harmonized to the contract sample `131`).
- **Known Stitch artifact:** `edit_screens` claimed success but never persisted
  changes in this session, so screens needing data fixes were regenerated as
  "(current)" replacements; superseded drafts remain on the canvas as
  composition references and must NOT be imported.
- Dashboard chart hover tooltip, toast, filter drawer, command palette, and
  notification popover are composed as overlays in their screens — split them
  into components during import.
- Height > viewport (e.g. 2048–3586px screens) means scrollable page content:
  implement sticky headers fixed.
- All desktop screens share one sidebar/topbar; build `AppShell` once.
- Processing pulse/progress and shimmer behaviors are annotated in prompts;
  encode as motion tokens (see `../design-system/tokens.md`).
