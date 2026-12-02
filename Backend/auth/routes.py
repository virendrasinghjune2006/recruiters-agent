"""
REST auth surface for JobLens.

Endpoints (contract in ../../Docs/api/api-contract.md §12):
  POST /api/auth/login         password → access JWT + refresh cookie
  POST /api/auth/refresh       rotate refresh → new access + new cookie
  POST /api/auth/logout        revoke refresh + clear cookie
  POST /api/auth/register      invite-token account creation (auto-login)
  GET  /api/auth/me            whoami (claims from the auth middleware)
  --- admin only ------------------------------------------------------
  POST /api/auth/invites       create an invitation (raw token shown once)
  GET  /api/auth/invites       list invitations
  DELETE /api/auth/invites/{id} revoke an invitation
  --- any authenticated user ------------------------------------------
  POST   /api/mcp-tokens       create MCP personal access token (once)
  GET    /api/mcp-tokens       list own tokens (never the hash/raw)
  DELETE /api/mcp-tokens/{id}  revoke

Route-level auth: handled by AuthGateMiddleware — the ONLY public
auth routes are login/refresh/register (plus /health & docs). The
middleware stashes verified claims on request.state.auth; handlers
read them through `claims()`. `request.state.auth` is trusted here
BECAUSE `state` is populated by our own middleware, not the client.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from auth.core import (
    TokenError,
    authenticate_user,
    consume_invite,
    create_access_token,
    issue_invite as _issue_invite_raw,
    issue_mcp_token,
    issue_refresh,
    list_tokens,
    revoke_refresh,
    revoke_token,
    rotate_refresh,
)
from shared.config import Config
from auth.models import AuthToken, User
from auth.preferences import (
    field_descriptions,
    load_effective,
    masked,
    update as update_preferences_on_user,
)
from shared.db import get_db
from fastapi import Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/auth")
mcp_token_router = APIRouter(prefix="/api")


# ======================================================================
# Helpers
# ======================================================================


def _cookie_params(max_age: int) -> dict:
    return dict(
        key=Config.COOKIE_NAME,
        max_age=max_age,
        httponly=True,
        secure=True,
        samesite=Config.COOKIE_SAMESITE,
        **({"domain": Config.COOKIE_DOMAIN} if Config.COOKIE_DOMAIN else {}),
    )


def _set_session_cookies(response, refresh_raw: str) -> None:
    response.set_cookie(
        value=refresh_raw,
        **_cookie_params(Config.REFRESH_TOKEN_DAYS * 86400),
    )


def claims(request: Request) -> dict:
    """Verified auth claims stashed by AuthGateMiddleware."""
    return getattr(request.state, "auth", None) or {}


def _require_admin(request: Request) -> dict:
    c = claims(request)
    if not c.get("is_admin"):
        raise HTTPException(403, "Admin only")
    return c


def _token_dict(row: AuthToken) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "scopes": row.scopes or [],
        "invite_email": row.invite_email,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "revoked": row.revoked_at is not None,
    }


def _user_dict(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "is_admin": user.is_admin,
        "scopes": user.scopes or [],
    }


def _me_dict(c: dict) -> dict:
    return {
        "id": int(c["sub"]),
        "email": c.get("email"),
        "name": c.get("name"),
        "is_admin": c.get("is_admin", False),
        "scopes": c.get("scopes", []),
    }


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RegisterIn(BaseModel):
    invite_token: str
    email: EmailStr
    password: str = Field(min_length=8)
    name: str | None = None


class InviteIn(BaseModel):
    email: EmailStr | None = None
    name: str | None = None
    expires_in_hours: int | None = Field(default=None, ge=1, le=24 * 30)


class McpTokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


# ======================================================================
# Session lifecycle
# ======================================================================


@router.post(
    "/login",
    operation_id="auth_login",
    responses={401: {"description": "Invalid credentials"}},
)
def login(
    body: LoginIn,
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    refresh_raw = issue_refresh(db, user.id)
    response = _json(
        200,
        {
            "access_token": create_access_token(user),
            "token_type": "bearer",
            "expires_in": Config.ACCESS_TOKEN_MINUTES * 60,
            "user": _user_dict(user),
        },
    )
    _set_session_cookies(response, refresh_raw)
    return response


def _json(status: int, content: dict):
    from fastapi.responses import JSONResponse

    return JSONResponse(content=content, status_code=status)


def _clear_cookie(response) -> None:
    response.set_cookie(
        key=Config.COOKIE_NAME,
        value="",
        max_age=0,
        httponly=True,
        secure=True,
        samesite=Config.COOKIE_SAMESITE,
        **({"domain": Config.COOKIE_DOMAIN} if Config.COOKIE_DOMAIN else {}),
    )


@router.post(
    "/refresh",
    operation_id="auth_refresh",
    responses={401: {"description": "No or invalid refresh token"}},
)
def refresh(
    request: Request,
    db: Session = Depends(get_db),
):
    raw = request.cookies.get(Config.COOKIE_NAME)
    if not raw:
        raise HTTPException(401, "No session")
    try:
        raw_new, user = rotate_refresh(db, raw)
    except TokenError as exc:
        # 401 unless the auth state is already cleared with the token.
        response = _json(401, {"detail": str(exc)})
        _clear_cookie(response)
        return response

    response = _json(
        200,
        {
            "access_token": create_access_token(user),
            "token_type": "bearer",
            "expires_in": Config.ACCESS_TOKEN_MINUTES * 60,
            "user": _user_dict(user),
        },
    )
    _set_session_cookies(response, raw_new)
    return response


@router.post("/logout", operation_id="auth_logout")
def logout(request: Request, db: Session = Depends(get_db)):
    raw = request.cookies.get(Config.COOKIE_NAME)
    if raw:
        revoke_refresh(db, raw)
    response = _json(200, {"ok": True})
    _clear_cookie(response)
    return response


@router.post(
    "/register",
    operation_id="auth_register",
    responses={401: {"description": "Invalid or expired invitation"}},
)
def register(
    body: RegisterIn,
    db: Session = Depends(get_db),
):
    try:
        user = consume_invite(
            db, body.invite_token, body.email, body.password, body.name
        )
    except TokenError as exc:
        # 401 (not 500/403) — an exhausted/expired invite is simply an
        # unauthenticated state, and must not distinguish invalid
        # vs already-used invitations.
        raise HTTPException(401, str(exc))
    refresh_raw = issue_refresh(db, user.id)
    response = _json(
        200,
        {
            "access_token": create_access_token(user),
            "token_type": "bearer",
            "expires_in": Config.ACCESS_TOKEN_MINUTES * 60,
            "user": _user_dict(user),
        },
    )
    _set_session_cookies(response, refresh_raw)
    return response


@router.get("/me", operation_id="auth_me")
def me(request: Request):
    c = claims(request)
    if not c:
        raise HTTPException(401, "Not authenticated")
    return _me_dict(c)


# ======================================================================
# Invites (admin only)
# ======================================================================


@router.post("/invites", operation_id="create_invite")
def create_invite(
    body: InviteIn,
    request: Request,
    db: Session = Depends(get_db),
):
    _require_admin(request)
    raw = _issue_invite_raw(
        db,
        email=body.email,
        name=body.name,
        expires_in_hours=body.expires_in_hours,
    )
    return {
        "invite_token": raw,  # shown once
        "expires_in_hours": body.expires_in_hours or Config.INVITE_HOURS,
    }


@router.get("/invites", operation_id="list_invites")
def list_invites(request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    rows = list(
        db.scalars(
            select(AuthToken)
            .where(AuthToken.kind == "invite")
            .order_by(AuthToken.created_at.desc())
        )
    )
    return {"items": [_token_dict(row) for row in rows]}


@router.delete("/invites/{invite_id}", operation_id="delete_invite")
def delete_invite(
    invite_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    _require_admin(request)
    row = db.get(AuthToken, invite_id)
    if not row or row.kind != "invite":
        raise HTTPException(404, "Invitation not found")
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}


# ======================================================================
# MCP personal access tokens
# ======================================================================


@mcp_token_router.post("/mcp-tokens", operation_id="create_mcp_token")
def create_mcp_token(
    body: McpTokenIn,
    request: Request,
    db: Session = Depends(get_db),
):
    c = claims(request)
    user_id = int(c["sub"])
    raw = issue_mcp_token(
        db,
        user_id=user_id,
        name=body.name,
        expires_in_days=body.expires_in_days,
    )
    return {
        "mcp_token": raw,  # shown once, never again
        "name": body.name,
    }


@mcp_token_router.get("/mcp-tokens", operation_id="list_mcp_tokens")
def list_mcp_tokens(request: Request, db: Session = Depends(get_db)):
    c = claims(request)
    rows = list_tokens(db, int(c["sub"]), "mcp")
    return {"items": [_token_dict(row) for row in rows]}


@mcp_token_router.delete("/mcp-tokens/{token_id}", operation_id="revoke_mcp_token")
def revoke_mcp_token(
    token_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    c = claims(request)
    if not revoke_token(db, int(c["sub"]), token_id, "mcp"):
        raise HTTPException(404, "Token not found")
    return {"ok": True}


# ======================================================================
# Runtime preferences (Settings UI)
# ======================================================================


class PreferencesIn(BaseModel):
    """Partial update — only send the fields being changed.

    Secrets round-trip masked: echo the sentinel (or omit) to keep the
    stored value; there is currently no wipe path (rotate instead).
    """

    model_config = {"extra": "forbid"}

    mail_delete_after_extract: bool | None = None
    jd_analysis_retries: int | None = Field(default=None, ge=0, le=10)
    jd_analysis_batch_size: int | None = Field(default=None, ge=1, le=100)
    active_job_days: int | None = Field(default=None, ge=1, le=365)
    jobs_auto_delete_enabled: bool | None = None
    jobs_auto_delete_days: int | None = Field(default=None, ge=1, le=365)
    resumes_sync_mode: str | None = Field(default=None, pattern="^(auto|manual)$")
    resumes_sync_interval_minutes: int | None = Field(default=None, ge=1, le=1440)
    gmail_email: str | None = Field(default=None, max_length=320)
    gmail_password: str | None = Field(default=None, max_length=500)
    drive_client_id: str | None = Field(default=None, max_length=400)
    drive_client_secret: str | None = Field(default=None, max_length=400)
    drive_folder_id: str | None = Field(default=None, max_length=200)
    drive_refresh_token: str | None = Field(default=None, max_length=1000)


@router.get("/preferences", operation_id="get_preferences")
def get_preferences(request: Request, db: Session = Depends(get_db)):
    c = claims(request)
    user = db.get(User, int(c["sub"]))
    if user is None:
        raise HTTPException(401, "User not found")
    return {
        "preferences": masked(load_effective(user)),
        "field_descriptions": field_descriptions(),
    }


@router.put("/preferences", operation_id="update_preferences")
def update_preferences(
    body: PreferencesIn,
    request: Request,
    db: Session = Depends(get_db),
):
    c = claims(request)
    user = db.get(User, int(c["sub"]))
    if user is None:
        raise HTTPException(401, "User not found")

    payload = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    prefs = update_preferences_on_user(user, payload)
    db.commit()
    return {"preferences": prefs}
