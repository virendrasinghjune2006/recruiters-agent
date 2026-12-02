# Deployment Readiness Execution Plan

Date: 2026-11-05  
Purpose: make the Recruiter Agent reproducible, testable, secure, and ready for staging deployment before production hosting.

Related report: [Deployment Readiness Report](../reports/deployment-readiness-report.md)

## Latest verification status

This plan was re-verified after the initial execution pass. The following items are now present in the repository:

- `Backend/pyproject.toml` with runtime, development, and apply-agent dependency groups;
- `Backend/alembic.ini` and a baseline migration under `Backend/migrations/`;
- production configuration validation in `Backend/shared/config.py`;
- a dotenv-formatted `.env.example`;
- `Backend/mcp_tools.py` to avoid the SDK/name collision in the backend import path;
- `Backend/tests/test_config_validation.py`.
- root-level Render deployment definition with backend, database, and frontend services;
- current-layout CI workflow;
- pinned runtime and development dependency manifests.

The following verification failures remain and are explicit release blockers:

- Render configuration must be validated by a real Render Blueprint deployment;
- migration execution against a reachable PostgreSQL environment remains unverified;
- a clean isolated package build and wheel install must be run;
- staging smoke-test evidence does not yet exist;
- production secrets, CORS origins, MCP hosts, and cookie domain must be supplied through the hosting platform;
- stale historical documentation references must be corrected or explicitly marked historical.

The application remains **no-go for deployment** until these blockers are closed and re-verified.

## Target outcome

The repository is deployment-ready when all of the following are true:

- a clean machine can install the backend and frontend from checked-in manifests;
- CI validates the current repository layout;
- backend tests and MCP protocol tests pass;
- the frontend builds and lint is clean or has explicitly accepted exceptions;
- production configuration is documented and validated without hardcoded credentials;
- database schema changes are reproducible;
- the API, MCP server, scraper, job-intelligence workflow, resumes, and frontend pass staging smoke tests;
- the apply agent is isolated as an operator/worker workflow rather than silently bundled into the web service;
- deployment and rollback procedures are documented.

## Execution rules for OpenCode

1. Work in small phases and run the phase gate before starting the next phase.
2. Do not delete runtime data, browser profiles, credentials, resume assets, or database data.
3. Do not commit `.env`, tokens, passwords, browser profiles, logs, screenshots, or generated build output.
4. Preserve the current public API unless a contract change is explicitly documented and tested.
5. Prefer additive migrations and reversible deployment changes.
6. Do not claim a workflow is ready until its test or staging check has actually run.
7. If a dependency or deployment-platform choice is ambiguous, stop at the phase gate and record the decision instead of guessing.

## Phase 0 — Establish a clean baseline

### Tasks

- Record the current branch, commit, working-tree state, and Python/Node versions.
- Preserve unrelated user changes.
- Read [deployment-readiness-report.md](../reports/deployment-readiness-report.md) and this plan before modifying code.
- Confirm the current backend import root is `Backend/` and the current frontend root is `Frontend/`.
- Identify runtime-only directories and verify they are ignored by Git.

### Acceptance gate

- Baseline is recorded in the execution notes.
- No existing user changes are overwritten.
- Runtime data is classified as preserve/ignore, not delete.

## Phase 1 — Make backend dependencies reproducible

### Tasks

- Add one authoritative backend dependency manifest under `Backend/` (prefer `pyproject.toml` with runtime and development extras, or use a pinned `requirements.txt` plus a separate development file).
- Include the packages imported by the current code: FastAPI, Uvicorn, SQLAlchemy, PostgreSQL driver, MCP SDK, PyJWT, Argon2, python-dotenv, Pydantic-related packages, HTTP clients, Gmail/Google dependencies, and test tooling.
- Pin or constrain versions compatible with Python 3.12 and the current MCP API.
- Add an explicit supported Python version.
- Add a documented clean-install command.
- Create or refresh a lock file if the selected package manager supports it.
- Ensure all `pyproject.toml` metadata files stay inside the backend project root; do not reference `../README.md` or another path rejected by isolated build environments.
- Test both a normal wheel build and an editable install, not only direct imports from the source checkout.

### Verification

From a clean environment:

```powershell
cd Backend
python -m pip install -e ".[dev]"
python -c "import fastapi, sqlalchemy, psycopg, mcp, jwt, argon2, dotenv; print('backend imports ok')"
python -m build --wheel
```

### Acceptance gate

- A fresh environment imports the backend dependencies successfully.
- `pip install -e ".[dev]"` completes without accessing files outside the project root.
- A wheel can be built from a clean checkout.
- The install command is represented in CI and documentation.
- No dependency is installed only because it happens to exist in a developer machine.

### Current verification gate

Run the clean package build with the development requirements installed, then install the generated wheel into a fresh environment and repeat the import checks. A successful local test run alone does not prove a clean deployment install.

## Phase 2 — Correct environment configuration and secret handling

### Tasks

- Replace the JSON-shaped root `.env.example` with valid dotenv `KEY=VALUE` syntax matching `Backend/shared/config.py`.
- Document required, optional, development-only, worker-only, and production-only variables.
- Remove or disable unsafe production fallbacks, especially the localhost database URL containing a development credential.
- Add startup validation for production-critical values:
  - database URL;
  - JWT secret of sufficient length;
  - production CORS origins;
  - MCP allowed hosts;
  - cookie domain when frontend/backend are on separate subdomains.
- Keep local development defaults usable without weakening production validation.
- Verify secrets never appear in logs, API responses, MCP tool descriptions, or frontend bundles.

### Acceptance gate

- A documented local `.env` starts development.
- A production-like configuration with missing required secrets fails clearly before serving traffic.
- A production-like configuration with valid values passes configuration validation.
- `.env`, tokens, logs, browser profiles, and generated state remain ignored.

## Phase 3 — Establish database migration discipline

### Tasks

- Inventory every table and column currently created by `create_tables()` and `ensure_intelligence_schema()`.
- Choose and configure one migration system for the current SQLAlchemy/PostgreSQL application.
- Create an initial baseline migration for the current schema if no deployable migration history exists.
- Convert future schema changes into migrations.
- Keep startup checks idempotent, but do not rely on `create_all()` as the production migration mechanism.
- Document backup, migration, rollback, and destructive-change procedures.
- Treat the existing baseline migration as unaccepted until it has been applied to an empty PostgreSQL database and compared with the application schema.

### Verification

- Start an empty PostgreSQL database.
- Apply migrations from zero.
- Start the backend against it.
- Run the schema upgrade path a second time to prove idempotence.
- Run the backend tests against the test database configuration.

### Acceptance gate

- A fresh database reaches the current schema from checked-in files only.
- Reapplying migrations is safe.
- No production database change requires manual SQL copied from chat or a local machine.
- `python -m alembic upgrade head` succeeds from `Backend/` in the clean environment.

## Phase 4 — Repair CI for this repository

### Tasks

- Replace the existing workflow references to the unrelated `backend/`, `backend/jhp`, `worker`, Alembic, and old package layout.
- Use the actual roots: `Backend/` and `Frontend/`.
- Backend CI should:
  - install the backend development dependencies;
  - start PostgreSQL as a service;
  - apply migrations;
  - run syntax/import checks;
  - run backend, scraper, job-intelligence, and MCP tests;
  - run formatting/lint checks if configured.
- Frontend CI should:
  - run `npm ci`;
  - run `npm run build`;
  - run `npm run lint`;
  - fail on lint errors, while warnings are either reduced or explicitly documented.
- Add dependency caching only after the clean commands work.
- Make CI run from a clean checkout using `Backend/pyproject.toml`, not the developer's pre-existing `.venv`.
- Add an explicit package-build/install step so the package-root metadata failure cannot return later.

### Acceptance gate

- CI runs against the current tree on a clean runner.
- CI does not reference nonexistent folders, packages, or workers.
- CI produces a clear failure for missing configuration rather than silently testing a different app.
- The workflow contains no references to nonexistent `backend/`, `backend/jhp`, `worker`, `asyncpg`, `TICK_SECRET`, or unrelated tool paths.

## Phase 5 — Backend API and authentication verification

### Tasks

- Run the complete backend test suite in the clean environment.
- Add or repair tests for:
  - health endpoint;
  - anonymous rejection of protected routes;
  - login, refresh rotation, logout, and token reuse detection;
  - invite registration and admin-only actions;
  - CORS preflight and credential behavior;
  - rate limits;
  - error responses and malformed input;
  - database failure behavior.
- Run a local API smoke test against PostgreSQL, not only SQLite.
- Verify startup and shutdown cleanly cancel background tasks.
- Run the tests once before and once after installing the project as an editable package to catch cwd/import-path differences.

### Acceptance gate

- All backend tests pass.
- Protected routes cannot be accessed anonymously.
- Public routes are limited to the documented allowlist.
- Secrets and token hashes are never returned.
- PostgreSQL behavior matches the tested contract.

## Phase 6 — MCP server verification

### Tasks

- Add focused MCP integration tests using the actual Streamable HTTP transport.
- Verify:
  - unauthenticated `/mcp` requests fail;
  - invalid and revoked MCP tokens fail;
  - valid personal MCP tokens authenticate;
  - JWT access works where intentionally supported;
  - `initialize` succeeds;
  - `tools/list` exposes the expected core, scraper, and job-intelligence tools;
  - protected tools enforce the authenticated principal;
  - tool errors return safe structured errors;
  - `/mcp/servers` matches the live tool registry;
  - production host allowlisting works behind the intended proxy/domain.
- Decide whether one shared MCP server is the final topology or whether separate hosted MCP services are required. Document the decision.

### Acceptance gate

- A real MCP client can connect to staging with a personal token.
- At least one read-only tool and one controlled write tool execute successfully.
- Authentication, host validation, rate limiting, and tool discovery are covered by automated tests.

### Required runtime checks

The MCP SDK import must be tested from the documented `Backend/` working directory and from the installed package environment. Confirm that `Backend/mcp_tools.py` is imported as the application-owned module while `mcp.server` resolves to the external SDK package. A successful source parse is not sufficient evidence for this phase.

## Phase 7 — Scraper and job-intelligence workflow verification

### Tasks

- Test Gmail/IMAP configuration failure and success paths without exposing credentials.
- Test parser discovery, anti-bot/access-block handling, duplicate merging, and job status transitions.
- Test job-intelligence fetch, parse, structured output validation, retries, batching, rate limiting, failover, persistence, and resume-after-failure behavior.
- Decide whether scraper and analysis jobs run synchronously, as an in-process scheduler, or as separate workers in production.
- Add worker health/status visibility and a safe retry policy.
- Ensure long-running work is not exposed as an unbounded HTTP request.

### Acceptance gate

- Scraper and analysis test suites pass.
- A staging run can ingest a safe fixture or test mailbox, process analysis, persist results, and expose run status.
- Retry and failure states are observable and do not duplicate jobs.

## Phase 8 — Resume and Drive workflow verification

### Tasks

- Test local resume upload, listing, selection, deletion, and default-resume behavior.
- Test Drive OAuth callback with the real staging hostname and HTTPS.
- Test token persistence, reconnect, disconnect, expired token, and provider failure paths.
- Decide whether Drive reconciliation remains in the web process or moves to a worker.
- Verify private resume assets are never served publicly or included in frontend bundles.

### Acceptance gate

- Local resume workflow passes.
- Drive connect/sync/disconnect passes in staging.
- OAuth callback and cookie/domain behavior work on the deployed domains.

## Phase 9 — Frontend release hardening

### Tasks

- Replace generic frontend template README content with project-specific run/build/deployment instructions.
- Define production `VITE_API_BASE_URL` and optional `VITE_MCP_URL` behavior.
- Resolve or explicitly baseline the current lint warnings.
- Fix the large bundle warning where practical through route/component code splitting.
- Run frontend against staging backend and verify:
  - login and refresh;
  - protected-route redirect;
  - jobs and filters;
  - analysis queue and run history;
  - scraper runs;
  - resume upload/Drive controls;
  - MCP server discovery and token management;
  - error, loading, and expired-session states.

### Acceptance gate

- Production build succeeds using staging/production environment values.
- Lint has no unexplained errors or warnings accepted without an issue.
- All primary screens complete their API workflows against staging.

## Phase 10 — Apply-agent isolation and operational readiness

### Tasks

- Keep the apply agent outside the web-service deployment artifact.
- Define its supported execution environment: operator workstation or dedicated worker host with Chrome/CDP.
- Document persistent runtime directories, browser profile backup, credentials, human approval, CAPTCHA/OTP handling, dry-run default, and emergency stop procedure.
- Ensure its MCP source points to the hosted backend and uses a scoped personal token.
- Add a safe dry-run staging workflow that never submits a real application.
- Confirm browser profiles and runtime ledgers are excluded from deployments and source control.

### Acceptance gate

- A dry-run can fetch a staging/test job and stop before submission.
- The operator can pause/stop the agent.
- No production application can be submitted accidentally by a default command.
- The apply agent has a separate deployment and rollback procedure.

## Phase 11 — Create the deployment artifact and staging topology

### Tasks

- Select the hosting platform and record the decision.
- Do not mark this phase complete while the repository has no platform-specific service definition or equivalent reproducible deployment command.
- Create the backend service definition with:
  - Python runtime and dependency installation;
  - bind address `0.0.0.0` and platform-provided port;
  - health check `/health`;
  - HTTPS/reverse proxy assumptions;
  - environment secret injection;
  - database connection;
  - startup command;
  - restart policy;
  - log retention and redaction.
- Create the frontend static deployment definition with the correct API/MCP environment values.
- Configure PostgreSQL and backups.
- Configure CORS origins, MCP allowed hosts, cookie domain, trusted proxy behavior, and OAuth callbacks.
- Keep scraper/analysis workers separate if the platform cannot safely run them inside the web process.

### Acceptance gate

- Staging deploy completes from a clean checkout.
- `/health` is reachable publicly without authentication.
- Frontend reaches the staging API over HTTPS.
- MCP client reaches staging with a valid token.
- Database migrations and rollback instructions are tested.

### Current verification gate

The selected deployment artifact is `render.yaml`. Validate it through a Render preview/staging deployment before approving production. The Render file must remain aligned with the platform Blueprint schema and the service roots in this repository.

## Phase 12 — Staging smoke test and go/no-go review

Run this sequence against staging:

1. Open the frontend and confirm HTTPS and the expected API origin.
2. Create the first admin using the documented bootstrap procedure.
3. Log in, refresh the page, and confirm the session survives.
4. Create an invite and register a non-admin user.
5. Create and revoke an MCP token.
6. Connect an MCP client and call a read-only job tool.
7. Create/update/list a test job and confirm status transitions.
8. Run a safe scraper fixture or controlled mailbox ingestion.
9. Run job intelligence on a controlled fixture and inspect the result/logs.
10. Upload/select a test resume and verify private access.
11. Exercise the MCP page and frontend error states.
12. Run the apply agent in dry-run mode only.
13. Review logs for secrets, stack traces, repeated retries, and unexpected 5xx responses.
14. Verify restart recovery and database persistence.

### Final go/no-go gate

Deployment may proceed only when:

- all blocking findings in the readiness report are closed;
- backend tests, MCP tests, and frontend build pass in CI;
- staging smoke tests pass with evidence;
- secrets/configuration are injected by the platform;
- rollback and database recovery procedures are written and rehearsed;
- the apply agent has a separate approved operating procedure.

## Current re-verification command set

OpenCode must run and record the result of each command below after fixing the current blockers:

```powershell
# From repository root
git diff --check

# Backend package and tests
cd Backend
python -m pip install -e ".[dev]"
python -m build --wheel
python -m alembic upgrade head
python -m pytest tests job_intelligence/tests Scraper/tests -q

# Return to repository root, then frontend
cd ..
cd Frontend
npm ci
npm run build
npm run lint
```

Record the exact command output, exit code, database target, and environment class (local, CI, or staging). A command skipped because a dependency, database, or service was unavailable is **not** a pass.

## Required final deliverables

- current backend dependency manifest and lock file;
- valid `.env.example` and production configuration guide;
- working CI workflow;
- database migration baseline and migration guide;
- backend/MCP integration tests;
- deployment artifact for the chosen platform;
- staging smoke-test checklist with results;
- rollback and recovery runbook;
- updated repository README and architecture/deployment documentation;
- separate apply-agent operations guide.
