# MCP Servers Experience — Final Report (§40 A–H)

Date: 2026-10-27 · Scope: add the `/mcp` MCP Servers experience across
backend + frontend without breaking existing pages; integration QA; docs;
evidence-based sign-off.

---

## A. Objective & delivered scope

Add the missing **MCP Servers** page (`/mcp`) to the JobLens frontend, backed
by real backend data, per the locked product shape:

- JobLens **serves** MCP servers and exposes them; it is **not** an MCP
  client. No chatbot, no marketplace, no per-tool chat UX.
- Discovery + **Copy URL** for pasting into any MCP-compatible client.
- **No fabricated metadata**: server name, description, instructions,
  transport, endpoint path, tool names and descriptions come from the live
  implementation, never from design mockups or hard-coded values.
- All 7 existing pages (`/`, `/jobs`, `/jobs/:id`, `/analysis`, `/skills`,
  `/runs`, `/settings`) plus shell (sidebar, topbar, ⌘K palette,
  notifications, global connectivity banner) preserved.

## B. Backend — what changed and why it was required

**Problem found:** the MCP server (`Backend/mcp.py`, MCPServer
"Job Scraper", 12 tools, Streamable HTTP) was unreachable whenever the REST
API ran: it contended for `:8000` as a separate process, while
`test_mcp_client.py` expects `http://127.0.0.1:8000/mcp`. Integrating was
genuinely required, not optional gold-plating.

Changes (all confined to `Backend/app.py`, `Backend/mcp.py`):

1. **MCP mounted into FastAPI** — same uvicorn process serves REST + MCP.
   `streamable_http_app()` + `session_manager.run()` run inside a new
   `_lifespan`. Route objects are attached/detached per lifespan run because
   the session manager cannot be re-entered across ASGI test-client lifespan
   cycles (this was the debugging discovered, not assumed — first attempt
   broke `test_api_contract.py` with "StreamableHTTPSessionManager" reuse
   errors; 2 passed/20 errors → fixed → 36 passed).
2. **`GET /mcp/servers`** (operation_id `get_mcp_servers`) — introspects the
   live MCPServer: name, description, instructions, transport
   ("streamable-http"), `endpoint_path` ("/mcp"), `tools_count`, and per-tool
   name / docstring description / param count / required params. The MCP
   protocol route itself stays out of OpenAPI (it is mounted at the router
   level, procedurally, after REST routes).
3. **`mcp.py` enriched** with real `description` and `instructions`
   (surfaced unchanged by the new endpoint).

Security/exposure: no new surface beyond a read-only metadata getter and the
already-intended `/mcp` protocol binding; protocol route inherits SDK
localhost DNS-rebinding protection; no CORS-relevant changes.

## C. Frontend — what changed

New feature folder `web/src/features/mcp/`:

| File | Role |
|---|---|
| `McpPage.tsx` | page shell; loading (card-shaped skeleton) / error (`ErrorState` + Try again, `ApiError` message) / honest empty (0 servers → points at `mcp.py`) / loaded states |
| `McpServerCard.tsx` | header (icon tile, real name/description, `N tools` pill), fact chips (**Streamable HTTP**, **JSON-RPC 2.0** + "Protocol version is negotiated on connect" caption), endpoint well (`break-all` monospace) + `Copy URL`, optional `<details>` with the real server `instructions`, tools grid grouped presentationally |
| `mcp-groups.ts` | `mcpEndpointUrl()` (config-derived URL), `groupMcpTools()` (mirrors `mcp.py` section comments; unknown tools → "Other tools"), `toolSummary()` (first paragraph of the real docstring) |
| `CopyMcpUrlButton.tsx` | clipboard → `Copied ✓` (2.4 s revert) + toast + `aria-live` polite; failure → in-page manual-copy well (readonly input, select-on-focus, Ctrl/Cmd+C hint) + error toast. No navigation ever. |
| `ConnectGuide.tsx` | 3 numbered steps + **labeled** generic JSON example ("shape varies by client") containing the real config-derived URL; env-provenance footer |

Integration:

- `src/config/api.ts`: `MCP_URL = VITE_MCP_URL ?? ${API_BASE_URL}/mcp`;
  `MCP_URL_IS_OVERRIDE` flag. **No `127.0.0.1:8000` literals in components.**
- `types/mcp.ts` (schema mirror of §11b), `lib/api/mcp.ts`
  (`getMcpServers`), `hooks/queries.ts` (`queryKeys.mcpServers`,
  `useMcpServers` with `staleTime: Infinity`, **no polling** — metadata is
  static for the process lifetime; Try again / palette refresh force refetch).
- Route `{ path: "mcp" }` in `router.tsx`; nav entry **System → MCP Servers**
  (Plug icon, before Settings) in `nav-model.ts` — the ⌘K palette picks it
  up automatically from `NAV_GROUPS`.

## D. Verification evidence (all run live)

Backend:
- `/health` → 200. `GET /mcp/servers` → 200, 1 server, 12 real tools.
- MCP protocol: `test_mcp_client.py` (handshake → `tools/list` →
  `list_jobs` call) against `http://127.0.0.1:8000/mcp` — 12 tools
  discovered, call returned golden data. **Job totals stayed 131** throughout
  (verified again at sign-off via `/jobs/stats`; never polluted).
- `pytest test_api_contract.py test_intelligence.py` → **36 passed**.
- `/openapi.json` → 13 paths incl. `/mcp/servers`; `/mcp` correctly absent.

Frontend (Playwright MCP session + gates):
- **Nav:** sidebar link `/jobs` → `/mcp` works; ⌘K → "Go to MCP Servers"
  (role=option) navigates; `aria-current="page"` set on the sidebar link.
- **Copy:** click writes **exactly `http://localhost:8000/mcp`** (captured
  via clipboard stub — real browser clipboard read is permission-denied by
  design); button → "Copied ✓" → toast → reverts after 2.4 s.
- **Clipboard-failure path (forced):** stub `writeText` to throw + neutered
  `execCommand` → manual-copy well appears with the real URL, ~text hint,
  select-on-focus selects all 25 chars. Evidence: `mcp-clipboard-fallback.png`.
- **Keyboard:** Tab/focus + Enter on `Copy URL` triggers the same flow;
  `aria-live=polite` region announces "MCP URL copied".
- **Responsive:** 390 px and 320 px — `scrollWidth == clientWidth`
  (no horizontal overflow); full-page screenshots `mcp-page-mobile.png`,
  `mcp-page-320.png`; desktop `mcp-page-desktop.png` (also caught + fixed a
  flex `w-full` squeeze that collapsed the URL well — that inspection method
  measured the live DOM, not guesswork).
- **Backend-down:** killed `:8000` → `/mcp` shows `ErrorState` "Can't reach
  the MCP metadata" + Try again + global `[role=alert]` banner; **no stale
  tool rows**; ConnectGuide still rendered (config-derived). Restarted
  backend → clicking **Try again** restored data and cleared the banner.
  Evidence: `mcp-backend-down.png`.
- **Console:** the only errors across the whole session are
  `ERR_CONNECTION_REFUSED` bursts during the *intentional* backend-down
  window — zero app errors before/after.
- **Regression sweep:** `/`, `/jobs`, `/jobs/132`, `/analysis`, `/skills`,
  `/runs`, `/settings`, `/mcp` all render with correct `h1`s and no banners.
- **Gates:** `npm run build` (`tsc -b && vite build`) ✓ · `npm run lint`
  **0 errors** · no `any` / `@ts-ignore` introduced; tokens-only colors.
- **Pre-existing bug fixed (found by the sweep):** `/runs` emitted a React
  "div cannot be a descendant of p" warning (Skeleton inside a `<p>`);
  wrapper changed to a `<div>`; verified warning-free; run table intact.

## E. Documentation

- `Docs/api/api-contract.md`: §1 (surface note + `GET /mcp/servers` exception),
  §2 rewritten (same-process topology replaces "MCP on 8000/API on 8001"),
  new **§11b** (full response shape, 12-tool inventory, protocol-not-REST
  warning, negotiated-version note), §17 snapshot now 13 paths.
- `Docs/architecture/mcp.md`: serving topology + why the lifespan attach/detach,
  introspection endpoint contract, frontend file map and do-not-break
  conventions, dated verification log.
- `design/screens/mcp/README.md` (new): screen spec — data sources, layout,
  copy-UX chain, states, responsive, a11y, and the no-fake SOP limitation.
- `design/manifest.yaml`: mcp module entry (routes, endpoints, states,
  documented limitation) + backend-mods entry for the mount/introspection.
- `design/frontend-structure.md`: feature tree + route table updated.
- `design/design-decisions.md`: decisions 9–14 (same-process mount,
  introspected metadata, no live status/fixed version, config-derived URL,
  in-page copy fallback, labeled example).
- `web/AGENTS.md`: handbook updated (page list, quirks → MCP rules).

## F. Design artifacts (Stitch)

Project `projects/5444440634220208006`, JobLens design system
(`assets/12869556261311032957`). Final screens: desktop
`96220db3355d440da9e3e5002dd5dcd0`, mobile
`721683fc2c85483a9e6f23f377ad1684` (logo/wording harmonized to the real
app: real nav labels, no invented breadcrumbs, existing primitives).
Reference render saved at `design/stitch-mcp-desktop.png`.

## G. Limitations & deliberate omissions (all documented in-repo)

1. **No live connection status** on the page — `/mcp` is MCP protocol, not a
   REST probe; faking a health check would violate the no-fabrication rule
   (`design/manifest.yaml` limitation field). The global backend-down banner
   covers process reachability instead.
2. **No protocol-version chip** — the version is negotiated per session;
   the card states this in text.
3. Tool **grouping is presentational** (mirrors `mcp.py` section
   comments) and degrades safely: any newly added tool without a group entry
   renders under "Other tools".
4. `ConnectGuide` example is generic and labeled "shape varies by client" —
   no third-party client is claimed as supported.

## H. Deviations & follow-ups

- **Deviations from Stitch mock:** eyebrow/step numbering kept as tiles,
  mock protocol-chip ("Protocol 2025-03-26") replaced by the negotiated-on-
  connect caption, chips/tiles reuse existing primitives — every deviation
  recorded in `design/screens/mcp/README.md` + `design-decisions.md`.
- **Follow-up candidates (not built now):** a shared `settings`→`mcp`
  cross-link; surfacing `POST /mcp` reachability only if the backend later
  exposes a genuine MCP health field; consider `GET /mcp/servers` returning
  absolute URLs when a second server exists (schema already list-shaped).
- **Backwards compatibility:** standalone `python mcp.py` still works;
  `VITE_MCP_URL` keeps split deployments possible; golden dataset untouched.

**Sign-off:** backend verified twice-after-fix (protocol client + 36 pytest
passes), frontend gates clean, all six Playwright workflows plus failure/
recovery/keyboard/responsive/a11y paths exercised with evidence, docs
reconciled end-to-end.
