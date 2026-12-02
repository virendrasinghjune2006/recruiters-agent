# MCP in JobLens — Endpoint & Experience Guide

Status: verified live (2026-10-27). Wire facts date-stamped; UI never
hard-codes protocol values (see "Never fake" below).

## What MCP is here

JobLens **serves** one MCP server and **does not act as an MCP client**.
There is no chatbot, no tool marketplace — the product surface is:

1. A protocol endpoint that exposes every job-intelligence operation as MCP tools
  (`Backend/mcp.py`, 12 tools).
2. A frontend page `/mcp` that explains and shares that endpoint so a user
  can connect any external MCP-compatible client.

## Serving topology (one process)

MCP is mounted into the FastAPI backend — REST and MCP share `:8000` (§2 of
`../api/api-contract.md`). In `Backend/app.py`:

```python
from mcp import mcp as mcp_server

@asynccontextmanager
async def _lifespan(_: FastAPI):
    mcp_http_app = mcp_server.streamable_http_app(host="127.0.0.1")
    added_routes = list(mcp_http_app.routes)
    app.router.routes.extend(added_routes)
    try:
        async with mcp_server.session_manager.run():
            yield
    finally:
        for route in added_routes:
            if route in app.router.routes:
                app.router.routes.remove(route)
```

Why the attach/detach inside the lifespan: the StreamableHTTP session
manager cannot be re-entered across lifespan cycles, so ASGI test clients
(`fastapi.testclient.TestClient`, one lifespan per test) would otherwise
fail. `python -m uvicorn app:app --port 8000` therefore serves:

| Surface | Route | Nature |
|---|---|---|
| FastAPI REST | `/health`, `/jobs`, `/worker/…`, `/mcp/servers` | documented in `../api/api-contract.md` |
| MCP protocol | `POST/GET/DELETE /mcp` | JSON-RPC 2.0 over Streamable HTTP; **not** REST, absent from OpenAPI |

`python mcp.py` standalone still works (it takes `:8000` exclusively).

## Introspection endpoint (the UI's only MCP data source)

`GET /mcp/servers` (operation_id `get_mcp_servers`) reflects the live
`MCPServer` object — name, description, server instructions, transport,
`endpoint_path`, and the true `tools/list` inventory (name, docstring
description, param count). Verified live: one server ("Job Scraper"),
12 tools: `list_jobs`, `search_jobs`, `get_job`, `mark_job_applied`,
`mark_job_walkin`, `get_job_statistics`, `start_job_scraper`,
`get_worker_summary`, `get_worker_runs`, `get_pending_job_analysis`,
`submit_job_analysis`, `get_job_analysis_status`.

Frontend assets that consume it:

```
web/src/types/mcp.ts                  — schema mirror
web/src/lib/api/mcp.ts                — endpoint function
web/src/hooks/queries.ts              — useMcpServers (staleTime: Infinity, no poll)
web/src/features/mcp/
    McpPage.tsx                         loading/error/empty/loaded states
    McpServerCard.tsx                   facts, endpoint well, tools grid
    mcp-groups.ts                        mcpEndpointUrl() + presentational grouping + toolSummary()
    CopyMcpUrlButton.tsx                 clipboard + fallback chain
    ConnectGuide.tsx                    contextual help + labeled config example
```

## Frontend conventions (do-not-break rules)

- **URL derivation, never hard-coding.** `mcpEndpointUrl()` returns
  `VITE_MCP_URL` when set, else `API_BASE_URL + endpoint_path` from the
  metadata response. No `127.0.0.1:8000` literal anywhere in components.
- **No fabricated metadata.** Tool names/descriptions/counts come from the
  live server. The only UI-authored values: the presentational grouping
  ("Job discovery", "Job status", "Statistics", "Scraper worker", "Job
  intelligence" — mirrors `mcp.py` section comments; unknown future
  tools land in "Other tools") and `toolSummary()` (first paragraph of the
  real docstring, whitespace-collapsed).
- **Never fake.** No live connection-status pill (the `/mcp` surface is MCP
  protocol, not a REST probe) and no fixed protocol-version chip
  (negotiated per session). The card says "Protocol version is negotiated
  on connect." Documented limitation: `design/manifest.yaml` (mcp module).
- Copy flow (§6): `navigator.clipboard.writeText` → hidden-textarea
  `execCommand` fallback → inline manual-copy well + error toast. Success =
  button swaps to "Copied ✓" (2.4s revert) + toast, `aria-live` polite
  announce, no navigation. Existing `ToastProvider` only.
- `staleTime: Infinity` for the metadata query (tool inventory is static
  while the process runs); refetch on demand via Try again / palette refresh.
- Renders even with zero servers: honest "No MCP servers are exposed yet"
  empty state pointing at `mcp.py`. `ConnectGuide` (config-derived) is
  deliberately available even when the backend is down.

## Verification performed (2026-10-27)

Backend:
- `/health` 200; `GET /mcp/servers` 200 with 1 server / 12 real tools.
- MCP handshake + `tools/list` + `list_jobs` call verified via
  `Backend/tests/manual_mcp_client.py` (`POST /mcp` contract test client);
  dataset total 131 — golden data untouched.
- `pytest tests\test_api_contract.py tests\test_intelligence.py` → 36 passed (lifespan
  attach/detach keeps TestClient cycles green).
- `/openapi.json` → 13 paths incl. `/mcp/servers`; `/mcp` correctly absent.

Frontend (`web/`):
- `npm run build` (tsc -b + vite) and `npm run lint`: clean.
- Playwright E2E: sidebar nav + ⌘K palette → `/mcp`; copy writes exactly
  `http://localhost:8000/mcp`; forced-clipboard-failure shows the manual
  well with select-on-focus; 390px/320px no horizontal overflow; backend
  down → `ErrorState` + global banner, Try again recovers after restart;
  all pre-existing pages re-swept with no regressions (also fixed a
  pre-existing `<div>`-in-`<p>` HTML nesting warning on `/runs`).

## Reference client test

```bash
cd Backend
python tests/manual_mcp_client.py    # handshake → 12 tools → list_jobs call
```
