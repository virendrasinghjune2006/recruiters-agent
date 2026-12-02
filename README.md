# Recruiter Agent

Recruiter Agent is a full-stack job discovery, job intelligence, and application automation system.

## Repository layout

- `Backend/` — FastAPI backend, persistence, authentication, scraper, and agents.
- `Backend/core/` — shared job-catalog models and services used by the backend modules.
- `Backend/agent_models.py` — job-intelligence run persistence model.
- `Backend/job_intelligence/` — fetch, parse, structure, and persist job intelligence.
- `Backend/apply_agent/` — browser-based application automation and site adapters.
- `Backend/Scraper/` — job discovery and source-specific scraping.
- `Backend/resumes/` — resume domain code and private resume assets.
- `Backend/operations/` — backend operational runners such as the watchdog.
- `Backend/migrations/` — database migration scripts.
- `Frontend/` — React and TypeScript web application.
- `Docs/api/` — API contract and endpoint documentation.
- `Docs/architecture/` — system and integration decisions.
- `Docs/operations/` — deployment and operating procedures.
- `Docs/operations/apply-agent/` — application-agent operating notes.
- `Docs/reports/` — completed implementation reports.
- `Docs/architecture/platform/` — platform and tool specifications.
- `Docs/evidence/` — screenshots and verification material.
- `design/` — frontend design system, screens, and implementation manifest.

## Backend commands

Run backend commands from `Backend/` so the existing import layout remains valid:

```powershell
python -m uvicorn app:app --host 127.0.0.1 --port 8000
python -m operations.run_backend_watchdog
```

## Docker Compose

The repository includes a local production-shaped stack with PostgreSQL,
FastAPI, and an Nginx-served React frontend:

```powershell
docker compose up --build
```

Open `http://localhost:8080`. The frontend and API share one origin through
Nginx, so the refresh cookie works without cross-origin browser configuration.
Set `JWT_SECRET`, `POSTGRES_PASSWORD`, and the provider credentials through a
root `.env` file before using the stack beyond local development. The backend
runs Alembic migrations before Gunicorn starts.

The apply agent keeps its executable scripts at the package root for compatibility with its current standalone CLI commands. Its browser profiles, credentials, logs, and generated state are local runtime data and must not be committed.

The API source of truth is [`Docs/api/api-contract.md`](Docs/api/api-contract.md).

## MCP servers

The backend exposes one shared MCP server through the same uvicorn process that serves the REST API. All MCP tools are registered at import time and introspectable at `GET /mcp/servers`.

### Using the MCP server

1. **Start the backend** (from `Backend/`):
   ```powershell
   python -m uvicorn app:app --host 127.0.0.1 --port 8000
   ```

2. **List available tools** (public endpoint, no auth required for the discovery):
   ```powershell
   curl http://127.0.0.1:8000/mcp/servers
   ```
   This returns the live tool registry — names, descriptions, parameter counts, and required parameters for every core + scraper + job-intelligence tool.

3. **Create an MCP personal access token** (admin-only, via the auth API):
   ```powershell
   # First obtain a JWT access token (or use the dev flow):
   curl -X POST http://127.0.0.1:8000/api/auth/login \
     -H "Content-Type: application/json" \
     -d '{"email":"admin@example.com","password":"s3cr3t"}'
   
   # Then create an MCP token:
   curl -X POST http://127.0.0.1:8000/api/auth/create-mcp-token \
     -H "Authorization: Bearer <jwt-token>" \
     -H "Content-Type: application/json" \
     -d '{"name":"my-mcp-client"}'
   ```
   The response returns an `mcp_` personal access token string.

4. **Call a tool** using the `Streamable HTTP` transport:
   ```powershell
   # Example: list all jobs via the MCP tool
   curl -X POST http://127.0.0.1:8000/mcp \
     -H "Authorization: Bearer mcp_pat_xyz123" \
     -H "Content-Type: application/json" \
     -d '{"name":"list_jobs","arguments":{}}'
   ```
   The `mcp_` personal token is accepted alongside JWT access tokens at the `/mcp` endpoint.

5. **Discover tools dynamically** via `GET /mcp/servers` and build your client:
   - The `initialize` handshake is handled automatically by the `mcp` SDK 2.x client.
   - `tools/list` is available from the `/mcp/servers` response.
   - Protected tools enforce the authenticated principal — the request must carry a valid `mcp_` or JWT token.

### Production deployment notes

- **Host allowlist**: In production, set `MCP_ALLOWED_HOSTS` in the environment to the deployed domain (e.g. `api.example.com`). Loopback (`localhost`, `127.0.0.1`, `testserver`) are always allowed for local tooling and tests — they are never public traffic.
- **Cookie domain**: Set `AUTH_COOKIE_DOMAIN` to the shared parent domain (eTLD+1, no leading dot, e.g. `example.com`) so the refresh cookie works across `app.example.com` + `api.example.com` subdomains.
- **Transport security**: DNS-rebinding protection is enabled by default. The `allowed_hosts` list from `MCP_ALLOWED_HOSTS` is combined with the always-loopback hosts at startup.

### Development vs production

| Setting | Development | Production |
|---|---|---|
| `MCP_ALLOWED_HOSTS` | Leave empty (loopback always allowed) | Set to your deployed domain, e.g. `api.example.com` |
| `AUTH_COOKIE_DOMAIN` | Empty (host-only cookies for localhost) | Set to the shared parent domain, e.g. `example.com` |
| `APP_ENV` | `development` | `production` |

See [`Docs/operations/deployment-readiness-execution-plan.md`](../docs/operations/deployment-readiness-execution-plan.md) Phase 2 for the full production validation rules, and [`Docs/api/api-contract.md`](../api/api-contract.md) §11b for the formal API contract.
