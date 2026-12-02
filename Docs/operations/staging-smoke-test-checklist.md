# Staging Smoke Test & Go/No-Go Review

**Purpose**: Validate that a fresh deployment to staging is fully functional
before promoting to production. Run this sequence against the staging
URL (replace `STAGING_URL` with the actual deployed hostname).

Deployment may proceed only when every item below has a "PASS" result and
all blocking findings in the Deployment Readiness Report are closed.

---

## 1. Open the frontend and confirm HTTPS and the expected API origin

- [ ] Frontend loads over HTTPS at `STAGING_URL`
- [ ] API banner (if present) shows the correct origin
- [ ] Console has no mixed-content warnings

---

## 2. Create the first admin using the documented bootstrap procedure

- [ ] `POST /api/auth/register` with admin email/password succeeds
- [ ] Admin user appears in the UI / DB
- [ ] `POST /api/auth/bootstrap` (or equivalent) creates the admin row

---

## 3. Log in, refresh the page, and confirm the session survives

- [ ] Login via `POST /api/auth/login` returns `200` and sets a refresh cookie
- [ ] Page reload retains the session (no 401 re-prompt)
- [ ] Refresh cookie is present and has the correct name (`joblens_refresh`)

---

## 4. Create an invite and register a non-admin user

- [ ] `POST /api/auth/invite` (admin-only) creates an invite
- [ ] New user registers via the invite flow
- [ ] Registered user can login and access protected routes

---

## 5. Create and revoke an MCP token

- [ ] `POST /api/auth/create-mcp-token` (with admin JWT) returns an `mcp_` token
- [ ] Token works at `POST /mcp` (e.g., `list_jobs`)
- [ ] Token revocation: subsequent calls with the revoked token return `401`

---

## 6. Connect an MCP client and call a read-only job tool

- [ ] `POST /mcp` with `mcp_` token → `list_jobs` returns job data
- [ ] `GET /mcp/servers` returns the live tool registry (count ≥ 1)
- [ ] Tool `description` and `instructions` are non-empty

---

## 7. Create/update/list a test job and confirm status transitions

- [ ] `POST /jobs` (authenticated) creates a job
- [ ] `GET /jobs` lists the newly created job
- [ ] `PATCH /jobs/{id}/applied` marks the job as applied
- [ ] `PATCH /jobs/{id}/not-interested` marks the job as not interested
- [ ] Status transitions are persisted and visible via `GET /jobs/{id}`

---

## 8. Run a safe scraper fixture or controlled mailbox ingestion

- [ ] If using a test fixture: `POST /worker/scrape` with test mailbox config succeeds
- [ ] Scraper run appears in `GET /analysis/logs`
- [ ] Run status is observable (progress / completion)
- [ ] No unbounded HTTP request (scraper may take minutes; verify the request returns or enqueues)

---

## 9. Run job intelligence on a controlled fixture and inspect the result/logs

- [ ] Trigger an analysis run (via UI or `POST /analysis/run`)
- [ ] Run appears in the runs listing
- [ ] Job status transitions from `pending` → `processing` → `completed`/`failed`
- [ ] Analysis results (skills, tags, category) are persisted and display correctly
- [ ] Logs contain expected structured data (no raw stack traces returned to UI)

---

## 10. Upload/select a test resume and verify private access

- [ ] Resume upload endpoint accepts a file
- [ ] Uploaded resume is not publicly accessible (direct URL → 403/404)
- [ ] Resume can be selected/set as default
- [ ] Private assets remain excluded from frontend bundles

---

## 11. Exercise the MCP page and frontend error states

- [ ] `/mcp` page loads without JavaScript errors
- [ ] Empty server list state shows honest "no servers" message
- [ ] Loading state shows skeletons/spinners
- [ ] Error state shows `ErrorState` + "Try again" if the backend is down
- [ ] No fake/mock data anywhere in the error path

---

## 12. Run the apply agent in dry-run mode only

- [ ] If the apply agent is deployed alongside: dry-run command flags are accepted
- [ ] No real application is submitted
- [ ] Operator can pause/stop the agent
- [ ] Default command does not submit a real application

---

## 13. Review logs for secrets, stack traces, repeated retries, and unexpected 5xx responses

- [ ] Log scanning (via UI or `GET /analysis/logs`) shows no passwords/tokens
- [ ] No 5xx responses in the last 24h (or the session under test)
- [ ] Retry patterns are bounded and not looping indefinitely

---

## 14. Verify restart recovery and database persistence

- [ ] Restart the backend service (simulate crash)
- [ ] Ongoing jobs/runs resume or safely stop (no data corruption)
- [ ] DB-backed state (jobs, analysis runs, MCP tokens) is intact after restart
- [ ] `/health` returns `200` immediately after restart

---

## Final go/no-go gate

Deployment may proceed only when **all** of the following are true:

- [ ] All blocking findings in the Deployment Readiness Report are closed
- [ ] Backend tests, MCP tests, and frontend build pass in CI
- [ ] Staging smoke tests pass with evidence (items 1–12 above)
- [ ] Secrets/configuration are injected by the platform (Render env vars / Docker secrets)
- [ ] Rollback and database recovery procedures are written and rehearsed (see below)
- [ ] The apply agent has a separate approved operating procedure (Phase 10)

---

## Rollback & recovery runbook (rehearsal checklist)

- [ ] **Backup**: Daily PostgreSQL snapshot is taken (Render automated)
- [ ] **Rollback command**: `render rollback --service joblens-backend --version <prev>` (or equivalent)
- [ ] **Smoke test after rollback**: Re-run items 1–3 from the smoke test
- [ ] **Data safety**: No committed user data is lost in the rollback
- [ ] **Runbook signed off**: Team lead confirms the rollback procedure is valid