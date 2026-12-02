"""
Unified auth gate for the whole FastAPI app (ASGI middleware).

Enforcement model, per the agreed plan:
  - `protected by default; public routes are the explicit exception`
  - Everything requires a valid principal EXCEPT an explicitly listed
    public allowlist (health, OpenAPI docs, /api/auth/login|refresh|
    register).
  - /mcp* accepts either an MCP personal access token (Bearer mcp_...)
    or a normal access JWT, so one middleware covers REST and MCP with
    the same rules.
  - Negative time-to-live states are honest: revoked/expired tokens
    answer 401 (never a 500 crash path), rate limits answer 429.
  - Principal details are stashed in scope["state"]["auth"] for
    handlers that need them (FastAPI DI keeps working normally).

Rate limiting is in-memory (sliding window). Free-tier hosting runs a
single process, so no shared store is needed; a restart simply resets
buckets.
"""

import time
from collections import deque

from starlette.responses import JSONResponse

from auth.core import (
    TokenError,
    decode_access_token,
    hash_token,
    validate_mcp_token,
)
from shared.config import Config
from auth.mcp_context import optional_mcp_principal  # noqa: F401  (public surface)
from shared.db import SessionLocal

# ----------------------------------------------------------------------
# Public surface: explicit, exact-match or prefix
# ----------------------------------------------------------------------
_PUBLIC_EXACT = {
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/api/auth/login",
    "/api/auth/refresh",
    "/api/auth/register",
    "/api/auth/logout",  # idempotent + needs no auth to clear a cookie
    # Google OAuth redirect landing after the user approves the drive scope
    "/api/integrations/google/callback",
}
_PUBLIC_PREFIXES = (
    "/assets/",
    "/favicon",
)


def _is_public(path: str) -> bool:
    return path in _PUBLIC_EXACT or path.startswith(_PUBLIC_PREFIXES)


# MCP endpoints (streamable HTTP mounted route) — token OR JWT
def _is_mcp(path: str) -> bool:
    return path == "/mcp" or path.startswith("/mcp/")


# Auth endpoints subject to rate limiting (brute-force / token-drip)
_RATE_LIMITED = {
    "/api/auth/login",
    "/api/auth/refresh",
    "/api/auth/register",
}


class SlidingWindowLimiter:
    """In-memory sliding window; cheap and single-instance safe."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = {}
        self._last_sweep = 0.0

    def reset(self) -> None:
        """Drop all buckets (tests + admin override)."""
        self._buckets.clear()
        self._last_sweep = 0.0

    def allow(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        hits = self._buckets.setdefault(key, deque())

        while hits and hits[0] <= now - window:
            hits.popleft()

        allowed = len(hits) < limit
        hits.append(now)  # rejected hits count too (slows brute force)

        # Opportunistic sweep of FULLY stale buckets. The current key
        # is always skipped, and s naïve defaultdict-with-prune is NOT
        # used: pruning inside getitem resurrects fresh buckets after
        # create-on-read (the previous design bug).
        if now - self._last_sweep > window:
            for stale_key, stale_hits in list(self._buckets.items()):
                if stale_key != key and (
                    not stale_hits or stale_hits[-1] <= now - window
                ):
                    self._buckets.pop(stale_key, None)
            self._last_sweep = now

        return allowed


# Module-level singleton so every AuthGateMiddleware instance shares
# one window per process, and tests can reset deterministically.
LIMITER = SlidingWindowLimiter()


_unauthed = JSONResponse(
    {"detail": "Not authenticated"},
    status_code=401,
    headers={"WWW-Authenticate": "Bearer"},
)


def _deny(message: str, status: int = 401):
    return JSONResponse(
        {"detail": message},
        status_code=status,
        headers={
            **({"WWW-Authenticate": "Bearer"} if status == 401 else {}),
        },
    )


class AuthGateMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path: str = scope.get("path", "")
        headers = {
            k: v for k, v in scope.get("headers", [])
        }
        auth_header = (headers.get(b"authorization") or b"").decode(
            "latin-1"
        )

        client_key = _client_key(scope)

        if _is_public(path):
            if path in _RATE_LIMITED:
                if not LIMITER.allow(
                    f"auth:{client_key}", Config.RATE_LIMIT_AUTH
                ):
                    return await _deny(
                        "Too many attempts, wait a minute",
                        status=429,
                    )(scope, receive, send)
            return await self.app(scope, receive, send)

        bearer = None
        if auth_header.startswith("Bearer "):
            bearer = auth_header[7:].strip()

        if not bearer:
            return await _unauthed(scope, receive, send)

        principal = None

        # MCP endpoint: mcp_ personal token OR access JWT
        if _is_mcp(path) and bearer.startswith("mcp_"):
            if not LIMITER.allow(
                f"mcp:{hash_token(bearer)[:16]}", Config.RATE_LIMIT_MCP
            ):
                return await _deny("Rate limit exceeded", status=429)(
                    scope, receive, send
                )
            principal = _lookup_mcp_token(bearer)
            if not principal:
                return await _unauthed(scope, receive, send)

        else:
            try:
                principal = decode_access_token(bearer)
            except TokenError:
                # Invalid credentials ON the MCP path — no different
                # from anywhere else: 401. The rate limit applies to
                # repeated attempts on /mcp (token-drip).
                if _is_mcp(path):
                    if not LIMITER.allow(
                        f"mcp:{client_key}", Config.RATE_LIMIT_MCP
                    ):
                        return await _deny(
                            "Rate limit exceeded", status=429
                        )(scope, receive, send)
                return await _unauthed(scope, receive, send)

        # Stash claims for handlers (request.state.auth)
        state = scope.setdefault("state", {})
        state["auth"] = principal

        return await self.app(scope, receive, send)


def _client_key(scope) -> str:
    # Host only — the ephemeral source port churns per connection and
    # would make every request look like a new client.
    client = scope.get("client")
    return client[0] if client else "unknown"


def _lookup_mcp_token(bearer: str) -> dict | None:
    """
    Validate a mcp_ personal access token against the DB. Sync on
    purpose — the whole backend is sync SQLAlchemy.
    """
    from auth.models import User  # deferred: avoid import cycles at startup

    db = SessionLocal()
    try:
        row = validate_mcp_token(db, bearer)
        if not row:
            return None
        user = db.get(User, row.user_id)
        if not user:
            return None
        _touch_mcp_token(row)
        return {
            "token_id": row.id,
            "user_id": user.id,
            "email": user.email,
            "is_admin": user.is_admin,
            "scopes": list(row.scopes or []),
            "via": "mcp",
        }
    finally:
        db.close()


# last_used_at touch throttle (at most once per minute, per plan)
_last_touch: dict[int, float] = {}


def _touch_mcp_token(row) -> None:
    import time as _time
    from auth import touch_token

    now = _time.monotonic()
    if now - _last_touch.get(row.id, 0.0) < 60.0:
        return
    db = SessionLocal()
    try:
        touch_token(db, row.id)
        _last_touch[row.id] = now
    finally:
        db.close()
