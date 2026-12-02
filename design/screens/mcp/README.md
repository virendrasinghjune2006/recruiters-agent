# MCP Servers — Screen Spec

Stitch: desktop `96220db3355d440da9e3e5002dd5dcd0` · mobile `721683fc2c85483a9e6f23f377ad1684`
Route: `/mcp` (System nav group, `Plug` icon; also in ⌘K palette via NAV_GROUPS)

## Purpose

Answer one question: **"Which MCP servers does JobLens expose, what does each
do, and what URL do I paste into my AI client?"**

JobLens is NOT an MCP client here — the page *describes the servers it serves*
so a user can connect an external MCP-compatible client. No marketplace, no
no chatbot features, no client-by-name support claims.

## Data source (no fabrication)

- `GET /mcp/servers` (Docs/api/api-contract.md §11b) introspects the live
  `MCPServer` in `Backend/mcp.py`: name, description, instructions,
  transport, endpoint_path, and the real 12-tool inventory with
  docstring-based descriptions. **Nothing on the page is hard-coded from
  design mockups** — tool names/descriptions/counts all come from the query.
- The endpoint URL is derived in `src/features/mcp/mcp-groups.ts`
  (`mcpEndpointUrl`): `VITE_MCP_URL` if set, else `API_BASE_URL + endpoint_path`
  — never a hard-coded `http://127.0.0.1:8000/mcp`.
- Tool grouping ("Job discovery", "Job status", …) is presentational and
  mirrors the section comments in `mcp.py`; unknown future tools fall
  back to an "Other tools" group.

## Layout (desktop)

1. `PageHeader` — "MCP Servers" + one-line subtitle.
2. `InfoStrip` (green Activity icon) — what MCP servers do for this workspace.
3. One server card per backend-reported server (list shape is multi-server
   ready):
   - header: icon tile, name, description, pill `N tools` (white inner count
     on brand-green text)
   - fact chips: transport (`Streamable HTTP`), `JSON-RPC 2.0`; caption notes
     the protocol version is negotiated on connect (never hard-coded)
   - endpoint well: microcaps label, monospace URL (`break-all`), **primary
     `Copy URL` button** right
   - optional `<details>` with the real server `instructions`
   - tools: microcaps `Tools · N available`, grouped grids (2/3 cols) of
     bordered tiles — mono tool name + param count + first paragraph of the
     real description (`toolSummary`)
4. `ConnectGuide` — 3 numbered steps + a CLEARLY-LABELED generic config
   example (`shape varies by client`) with the real URL substituted;
   footer notes the env-var provenance. Rendered even while the backend is
   down (config-derived, not query-derived).

## Copy URL behavior (§6)

1. `navigator.clipboard.writeText` (async API).
2. Fallback: hidden textarea + `document.execCommand("copy")`.
3. Success: button switches to `Copied ✓` (2.4s, reverts), success toast,
   no navigation; `aria-live` polite announcement.
4. Failure of *both*: inline manual-copy well (readonly input, select-on-
   focus, Ctrl/Cmd+C hint) + error toast. Existing `ToastProvider` only —
   no second notification system.

## States

- loading: card-shaped skeleton block
- error: `ErrorState` "Can't reach the MCP metadata" + Try again (`ApiError`
  message surfaced)
- empty (servers == 0, honest): "No MCP servers are exposed yet" + pointer
  to `mcp.py`
- backend-down: global banner + stale/none; guidance card still renders
- **no live connection-status pill** — `/mcp` is MCP protocol, not REST;
  faking a health probe would violate the no-fabrication rule. Documented
  as a limitation in `design/manifest.yaml`.

## Responsive

- Mobile 320–390: single column stack; URL wraps via `break-all` inside its
  well; Copy URL becomes full-width (40px touch height); tool tiles 1-col;
  ConnectGuide steps stack; example JSON scrolls horizontally inside a
  rounded well (`overflow-x-auto`), never overflowing the page.
- Tablet ≥1024: shell inherits the established full-sidebar deviation.

## A11y

- Copy button: real `<button>`, aria-label includes the URL; copied state
  announced via visually-hidden `aria-live="polite"` span.
- Endpoint `<code>` labelled by its microcaps heading (`aria-labelledby`).
- Manual-copy input has label, hint id, select-on-focus.
- Facts conveyed with text + icon, never color alone.
