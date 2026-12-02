# Auth & Deployment Notes (added 2026-10-29)

This summarizes the auth enforcement that now ships in `Backend/`
and the ops steps needed to run/deploy it. The authoritative API
surface is `Docs/api/api-contract.md` §19; the original plan was
the "Auth and MCP Hosting: Implementation Guide" discussion.

## What changed in the backend

- `models.py` — new `users` and `auth_tokens` tables (created by
  `create_tables()` on boot; no manual migration needed on Postgres).
- `auth.py` — argon2 passwords, `rt_/mcp_/inv_` token generation +
  SHA-256 storage, HS256 access JWTs, refresh rotation with family
  reuse-detection, invites, MCP token lifecycle.
- `auth_routes.py` — `/api/auth/*` + `/api/mcp-tokens` endpoints.
- `auth_middleware.py` — ONE asgi gate (`AuthGateMiddleware`)
  enforcing protected-by-default for every path (REST + `/mcp`) with
  an explicit public allowlist and in-memory sliding-window rate
  limits.
- `app.py` — middleware wiring (CORS stays OUTSIDE the auth gate so
  browser preflight works), MCP Host allowlist config.
- `mcp_auth.py` — MCP principal ContextVar; `mcp._get_db()` now
  refuses to run any tool without an authenticated principal
  (defense-in-depth beyond the middleware).
- `create_admin.py` — bootstrap the first admin (invites need a
  sender).

## What changed in the frontend

- `src/lib/auth/authClient.ts` — raw-fetch session bootstrap (access
  JWT in memory ONLY; refresh cookie does the persistence).
- `src/lib/api/http.ts` — Bearer injection + one silent 401→refresh→
  retry for every API call.
- `src/app/AuthContext.tsx` / `router.tsx` — refresh-on-load, route
  guard (UX only; the backend is the enforcement point), `/login`,
  `/register` (?token=inv_… invite links).
- Settings page — Account (who am I, sign out) + Invitations (admin).
- MCP page — personal access token manager (create → shown once →
  revoke; list shows last_used/expiry).

## Local run

1. `pip install` unchanged — no new packages beyond stdlib site ones
   already present (argon2, PyJWT, email-validator were installed).
2. Copy `.env.example` → `.env`, set at minimum:
   - `JWT_SECRET` (generate `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
   - existing DB/Gmail vars as before.
3. `python create_admin.py --email you@example.com --password '…' --yes`
4. `python -m uvicorn app:app --port 8000 --host 127.0.0.1`
5. Frontend `npm run dev` → login page at /login.

## opencode (first MCP client)

1. Sign in to the web UI → /mcp page → create token ("opencode
   laptop") → copy the `mcp_…` value ONCE.
2. Copy `opencode-mcp.example.json` into your opencode config, paste
   the token, point `url` at the backend.

## Production checklist (free-tier, single service)

- [ ] `JWT_SECRET` set (≥32 bytes) — the backend warns loudly otherwise.
- [ ] `AUTH_COOKIE_DOMAIN` = eTLD+1 (e.g. `domain.com`) so app+api subdomains share the session cookie. SameSite=Lax works because both subdomains share the site.
- [ ] Behind HTTPS (Render terminates TLS); cookies are `Secure`.
- [ ] `MCP_ALLOWED_HOSTS=api.domain.com` (Host allowlist; SDK defaults otherwise only allow loopback).
- [ ] `JOB_SCRAPER_CORS_ORIGINS=https://app.domain.com` (never `*` with credentials).
- [ ] UptimeRobot/cron-job.org ping `GET /health` every 10–14 min (no DB call — stays public, cheap).
- [ ] `create_admin.py` once on the deployed DB; further users via UI invites.
- [ ] Re-run the section-9 checklist of the plan doc (rate limits, CORS, no-token-logging — code-covered; verify at the edge).

## Testing

- `python -m pytest tests/` — full suite green (auth tests in
  `tests/test_auth.py`: rotation, reuse detection, invites, MCP
  tokens, endpoint gating, rate limiting, MCP handshake with a
  personal token).
- Contract tests seed an authenticated client inside the test DB —
  see `tests/test_api_contract.py` fixture.
