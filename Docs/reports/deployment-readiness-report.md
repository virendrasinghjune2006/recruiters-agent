# Deployment Readiness Report

Date: 2026-11-05  
Scope: backend API, MCP transport and tools, frontend, scraper, job intelligence, resume workflows, apply agent, CI, and production operations.

## Executive verdict

The application is **not ready for deployment yet**.

The backend and frontend now pass their local functional checks, and a Render deployment blueprint is present. Deployment is still blocked by Render/staging validation, reachable PostgreSQL migration verification, clean package-build evidence, production secret configuration, and the absence of staging smoke-test evidence.

Readiness status:

| Area | Status | Evidence |
|---|---|---|
| Frontend production build | Pass | `npm run build` completed successfully; Vite emitted the production bundle. |
| Frontend lint | Conditional pass | `npm run lint` completed with warnings, including React effect, Fast Refresh, hook dependency, and render-purity warnings. |
| Backend syntax | Pass | Python AST parsing completed for the reorganized backend/apply-agent files previously checked. |
| Backend runtime | Pass locally | Runtime imports pass; the active global interpreter still reports unrelated package conflicts, so isolated-environment evidence is required. |
| Backend tests | Pass locally | `111 passed, 58 warnings` across `tests`, `job_intelligence/tests`, and `Scraper/tests`. |
| MCP runtime | Partial | API health and protected MCP discovery respond locally; live staging handshake and database-backed MCP calls remain unverified. |
| Production deployment | Blocked | `render.yaml` is now present, but it requires real Render preview/staging validation and production environment values. |
| CI | Current layout | The workflow now targets `Backend/`, `Frontend/`, current migrations, and current test paths; remote GitHub execution has not been observed. |
| Apply agent hosting | Not a normal server deploy | It depends on local Chrome/CDP, browser profiles, and human-in-the-loop behavior; it should be treated as a separate worker/desktop runtime. |

## Workflow assessment

### 1. Web application startup

The backend assembly is in `Backend/app.py`. It mounts REST routers, the MCP Streamable HTTP application, CORS, auth middleware, health, and background tasks.

The startup lifecycle performs database table creation and an idempotent intelligence-schema upgrade. That may be suitable for a controlled single-service deployment, but it is not a replacement for a versioned migration process. There is no checked-in backend dependency manifest or deployment command that can recreate the environment.

**Assessment: locally healthy; production migration and staging verification pending.**

### 2. Authentication and authorization

The auth gate is protected-by-default. Health, documentation, and selected auth routes are public; REST routes require access JWTs; `/mcp` accepts either an access JWT or an `mcp_` personal token. MCP tools also call the authenticated-principal guard in `Backend/mcp.py`.

The design is promising and has dedicated auth tests, but it has not been executed in this environment. Production still requires a strong `JWT_SECRET`, HTTPS, cookie-domain configuration, CORS configuration, and an admin bootstrap procedure.

**Assessment: local auth/MCP checks pass; production verification pending.**

### 3. MCP hosting

The repository exposes one shared MCP server through the backend process at `/mcp`; core tools are defined in `Backend/mcp.py`, while scraper and job-intelligence modules register additional tools. `GET /mcp/servers` introspects the live tool list for the frontend.

The transport includes DNS-rebinding protection and a configurable host allowlist. Local imports, API health, and protected MCP discovery execute successfully; the following remain unverified:

- server import and lifespan startup;
- Streamable HTTP handshake;
- bearer-token authentication;
- `tools/list` discovery;
- database-backed tool calls;
- host allowlist behavior behind a reverse proxy.

**Assessment: code path is executable locally; staging handshake and tool-call verification remain required.**

### 4. Scraper workflow

The scraper has REST routes, MCP tools, worker-run tracking, Gmail/IMAP configuration, and source parsers. The worker validates Gmail and database configuration before scraping.

The workflow depends on external Gmail credentials and a reachable PostgreSQL database. No deployment worker process, scheduler, queue, or platform service definition is included. A single synchronous scrape request can take minutes, which is operationally fragile behind request timeouts.

**Assessment: functional design exists; production worker scheduling and timeout strategy are missing.**

### 5. Job intelligence workflow

The reorganized `Backend/job_intelligence/` package includes fetch, parsing, structure, persistence, provider, worker, routes, and MCP integration. The frontend has analysis queue, run history, dashboard, and logs surfaces.

The workflow depends on Groq configuration and database schema state. The existing tests cover useful pipeline behavior and pass locally; controlled staging execution remains unverified.

**Assessment: substantial implementation; controlled staging integration remains unverified.**

### 6. Resume and Drive workflow

Resume routes, local assets, extraction, and Drive synchronization are present. Backend startup can launch an automatic Drive reconciliation loop based on user preferences.

This needs production OAuth callback testing, persistent token storage validation, correct public callback URLs, and a decision about whether background reconciliation belongs in the web process or a worker process.

**Assessment: implementation present; external OAuth and long-running behavior unverified.**

### 7. Frontend workflow

The frontend production build passed:

```text
tsc -b && vite build
2067 modules transformed
production bundle generated successfully
```

Lint completed but reported warnings in auth context, shell effects, settings effects, command palette dependencies, Fast Refresh boundaries, and an impure `Date.now()` render usage. These are not build failures, but they should be cleaned before a production quality gate.

The production API base and MCP URL are environment-driven, which is appropriate. Deployment still needs an actual frontend hosting configuration and a documented `VITE_API_BASE_URL`/`VITE_MCP_URL` release procedure.

**Assessment: buildable; deployment wiring and lint cleanup remain.**

### 8. Apply-agent workflow

The apply agent is now grouped into root entrypoints, adapters, integrations, tools, docs, and runtime state. It uses real Chrome/CDP, local browser profiles, screenshots, ledgers, and human intervention for CAPTCHA/login/OTP cases.

It should not be bundled into the backend web deployment. It needs a separately managed worker or operator machine with persistent browser state, secure local secrets, and an explicit submission policy. Its runtime directory must remain outside source deployment artifacts.

**Assessment: usable as a separate local/operator workflow; not cloud-server deployment ready.**

## Blocking findings

1. **Clean environment verification remains incomplete.** Runtime and development manifests exist, but the current interpreter reports unrelated global-package conflicts and the wheel build requires the added build toolchain to be installed.
2. **Database migrations are not verified against reachable PostgreSQL.** The local migration command is blocked by access to the configured Neon host.
3. **Render deployment has not been executed.** The Blueprint is present, but service creation, build, pre-deploy migration, health check, and rollback remain untested.
4. **Production values remain operator-supplied.** JWT secret, CORS origins, MCP hosts, cookie domain, frontend API URL, and optional provider credentials must be configured in Render.
5. **Environment example is not dotenv syntax.** `.env.example` is JSON-shaped, while `Backend/shared/config.py` calls `load_dotenv()` and reads standard `KEY=VALUE` environment variables. A deployment copying that file as `.env` will not reliably populate configuration.
6. **Staging smoke tests are missing.** No authenticated end-to-end evidence exists for frontend, REST, MCP, scraper, job intelligence, resumes, or restart recovery.

## Non-blocking but important findings

- Frontend lint warnings should be resolved or explicitly accepted in the release gate.
- The frontend bundle is over the 500 kB minified chunk warning threshold and should be code-split when convenient.
- Historical reports and architecture notes retain old paths where they document prior repository states; current operational references now use `Backend/job_intelligence/` and `Backend/apply_agent/runtime/`.
- The root `.gitignore` has been consolidated to current apply-agent runtime paths.
- The watchdog is Windows/local-process oriented and is not a substitute for a hosted process manager or platform health/restart policy.

## Recommended release sequence

1. Add a current backend dependency manifest and lock strategy.
2. Replace `.env.example` with valid dotenv syntax and document every required production variable.
3. Rewrite `.github/workflows/ci.yml` for `Backend/`, `Frontend/`, the current test paths, and the actual dependency install commands.
4. Decide the hosting topology: web API + MCP in one service, scraper/analysis workers separately, and apply agent separately from both.
5. Add a deployment artifact for the chosen platform, including HTTPS, health checks, secrets, port binding, and persistent storage requirements.
6. Add versioned database migrations and a clean production bootstrap procedure.
7. Install dependencies in a clean environment and run backend tests, MCP handshake tests, and frontend build/lint.
8. Run an authenticated staging smoke test covering login, refresh rotation, job listing, analysis run, MCP token creation, MCP handshake, one MCP tool call, resume upload/sync, and scraper run initiation.
9. Correct stale documentation and ignore rules after the deployment topology is finalized.

## Final decision

Do not deploy the current repository to production yet. The frontend is close to deployable as a static artifact, but the backend/MCP service needs reproducible dependencies, corrected CI, valid production configuration, a deployment definition, database migration discipline, and executable staging verification first.
