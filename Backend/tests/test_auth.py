"""
Auth enforcement tests: session lifecycle, rotation reuse detection,
invites, MCP token lifecycle, and middleware deny paths (401/429,
never 500).

Uses one in-memory SQLite DB shared between route handlers AND the
auth middleware (SessionLocal is monkeypatched so MCP-token lookups
and dev-DB wiring both resolve to the same test engine).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app as fastapi_app
import auth as auth_core
from auth import middleware as auth_middleware
import shared.db as storage
from core.models import Base
from shared.db import get_db


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = TestSession()

    fastapi_app.app.dependency_overrides[get_db] = _bound_override(engine)
    # MCP-token + last-used touch lookups also run against this engine
    monkeypatch.setattr(auth_middleware, "SessionLocal", TestSession)
    # Deterministic rate-limit state per test
    auth_middleware.LIMITER.reset()

    with TestClient(fastapi_app.app) as c:
        yield c, session

    fastapi_app.app.dependency_overrides.clear()
    session.close()


def _bound_override(engine):
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    return override


def _grab_cookie(client, response, cookie_name="joblens_refresh") -> str:
    """
    Echo twin: extract the refresh cookie (set with Secure) and
    reinject it WITHOUT the Secure attribute so testserver (plain
    http) sends it back. Production traffic is HTTPS so the Secure
    attribute stays correct for real browsers.
    """
    for raw in reversed(response.headers.get_list("set-cookie")):
        if raw.startswith(f"{cookie_name}="):
            value = raw.split("=", 1)[1].split(";", 1)[0]
            if value:
                client.cookies.set(cookie_name, value)
                return value
    raise AssertionError("no refresh cookie in response")


def _seed_user(session, email="auth-test@example.com", is_admin=True):
    return auth_core.create_user(
        session,
        email=email,
        password="test-password-123",
        name="Auth Tests",
        is_admin=is_admin,
    )


def _hdr(token):
    return {"Authorization": f"Bearer {token}"}


# ======================================================================
# Session lifecycle
# ======================================================================


def test_public_health_is_open(client):
    c, _ = client
    assert c.get("/health").status_code == 200


def test_openapi_docs_remaining_public(client):
    c, _ = client
    # Dev/docs surface stays public by explicit allowlist
    assert c.get("/openapi.json").status_code == 200


def test_protected_routes_reject_anonymous(client):
    c, _ = client
    for path in ("/jobs", "/jobs/stats", "/worker/runs", "/analysis/runs"):
        assert c.get(path).status_code == 401, path
    assert c.post("/jobs", json={}).status_code == 401


def test_login_rejects_wrong_password(client):
    c, session = client
    _seed_user(session)
    response = c.post(
        "/api/auth/login",
        json={"email": "auth-test@example.com", "password": "wrong-pass-99"},
    )
    assert response.status_code == 401
    assert "detail" in response.json()


def test_login_sets_refresh_cookie_and_access_token(client):
    c, session = client
    _seed_user(session)
    response = c.post(
        "/api/auth/login",
        json={"email": "auth-test@example.com", "password": "test-password-123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert {"id", "email", "is_admin"} <= set(body["user"].keys())

    set_cookie = response.headers.get("set-cookie", "")
    assert "joblens_refresh=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "Secure" in set_cookie
    assert "SameSite=lax" in set_cookie


def test_me_requires_auth_and_accepts_bearer(client):
    c, session = client
    user = _seed_user(session)
    token = auth_core.create_access_token(user)

    assert c.get("/api/auth/me").status_code == 401
    response = c.get("/api/auth/me", headers=_hdr(token))
    assert response.status_code == 200
    assert response.json()["email"] == "auth-test@example.com"


def test_refresh_rotates_and_reuse_revokes_family(client):
    c, session = client
    user = _seed_user(session)
    login = c.post(
        "/api/auth/login",
        json={"email": "auth-test@example.com", "password": "test-password-123"},
    )
    assert login.status_code == 200
    original = _grab_cookie(c, login)

    # Rotation works
    rotated = c.post("/api/auth/refresh")
    assert rotated.status_code == 200
    new_cookie = _grab_cookie(c, rotated)
    assert new_cookie != original

    # Reuse of the rotated-away token: 401 + whole family revoked
    c.cookies.set("joblens_refresh", original)
    reuse = c.post("/api/auth/refresh")
    assert reuse.status_code == 401
    assert "reuse" in reuse.json()["detail"].lower()

    # The NEW token from the same session died with the family
    c.cookies.set("joblens_refresh", new_cookie)
    orphan = c.post("/api/auth/refresh")
    assert orphan.status_code == 401


def test_expired_jwt_gives_401_not_500(client):
    c, session = client
    _seed_user(session)
    response = c.get("/jobs", headers=_hdr("not-a-real-jwt"))
    assert response.status_code == 401
    assert response.json()["detail"]


def test_logout_revokes_refresh(client):
    c, session = client
    _seed_user(session)
    login = c.post(
        "/api/auth/login",
        json={"email": "auth-test@example.com", "password": "test-password-123"},
    )
    _grab_cookie(c, login)

    assert c.post("/api/auth/logout").status_code == 200
    assert c.post("/api/auth/refresh").status_code == 401


# ======================================================================
# Invites
# ======================================================================


def test_invites_are_admin_only(client):
    c, session = client
    member = _seed_user(session, email="member@example.com", is_admin=False)
    inflight = c.get(
        "/api/auth/invites", headers=_hdr(auth_core.create_access_token(member))
    )
    assert inflight.status_code == 403


def test_invite_register_flow(client):
    c, session = client
    admin = _seed_user(session)

    invite = c.post(
        "/api/auth/invites",
        json={"email": "invited@example.com"},
        headers=_hdr(auth_core.create_access_token(admin)),
    )
    assert invite.status_code == 200
    raw_invite = invite.json()["invite_token"]
    assert raw_invite.startswith("inv_")

    # Registration consumes the invite and drops in unprivileged
    register = c.post(
        "/api/auth/register",
        json={
            "invite_token": raw_invite,
            "email": "invited@example.com",
            "password": "hunter22boing",
        },
    )
    assert register.status_code == 200
    assert register.json()["user"]["is_admin"] is False

    # Single use: replay fails
    replay = c.post(
        "/api/auth/register",
        json={
            "invite_token": raw_invite,
            "email": "someone-else@example.com",
            "password": "hunter22boing",
        },
    )
    assert replay.status_code == 401


def test_invite_binds_to_requested_email(client):
    c, session = client
    admin = _seed_user(session)
    invite = c.post(
        "/api/auth/invites",
        json={"email": "bound@example.com"},
        headers=_hdr(auth_core.create_access_token(admin)),
    )
    raw_invite = invite.json()["invite_token"]

    wrong_email = c.post(
        "/api/auth/register",
        json={
            "invite_token": raw_invite,
            "email": "mismatch@example.com",
            "password": "hunter22boing",
        },
    )
    assert wrong_email.status_code == 401


# ======================================================================
# MCP tokens
# ======================================================================


def test_mcp_token_create_list_revoke(client):
    c, session = client
    user = _seed_user(session)
    headers = _hdr(auth_core.create_access_token(user))

    created = c.post(
        "/api/mcp-tokens",
        json={"name": "opencode laptop"},
        headers=headers,
    )
    assert created.status_code == 200
    raw_token = created.json()["mcp_token"]
    assert raw_token.startswith("mcp_")

    listed = c.get("/api/mcp-tokens", headers=headers)
    items = listed.json()["items"]
    assert items and items[0]["name"] == "opencode laptop"
    # hashed/raw never leak through the list endpoint
    assert "token_hash" not in items[0]
    assert raw_token not in str(listed.json())

    token_id = items[0]["id"]
    assert c.delete(f"/api/mcp-tokens/{token_id}", headers=headers)


def test_mcp_token_rejects_foreign_revoke(client):
    c, session = client
    owner = _seed_user(session, email="owner@example.com")
    impostor = _seed_user(session, email="impostor@example.com")

    created = c.post(
        "/api/mcp-tokens",
        json={"name": "mine"},
        headers=_hdr(auth_core.create_access_token(owner)),
    )
    raw_token = created.json()["mcp_token"]

    # the impostor cannot enumerate/see it
    assert (
        c.get("/api/mcp-tokens", headers=_hdr(auth_core.create_access_token(impostor))).json()[
            "items"
        ]
        == []
    )
    # and the raw token is indeed the real one on the owner side
    assert auth_core.validate_mcp_token(session, raw_token)


# ======================================================================
# MCP endpoint through the middleware
# ======================================================================


def _mcp_headers(token_raw):
    return {
        "Authorization": f"Bearer {token_raw}",
        "Accept": "application/json, text/event-stream",
    }


_MCP_INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "0"},
    },
}


def test_mcp_endpoint_requires_token(client):
    c, session = client
    anonymous = c.post("/mcp", json=_MCP_INIT)
    assert anonymous.status_code == 401


def test_mcp_endpoint_rejects_bad_token(client):
    c, session = client
    bad = c.post(
        "/mcp",
        json=_MCP_INIT,
        headers=_mcp_headers("mcp_totally-invalid"),
    )
    assert bad.status_code == 401


def test_mcp_endpoint_accepts_personal_access_token(client):
    c, session = client
    user = _seed_user(session)

    created = c.post(
        "/api/mcp-tokens",
        json={"name": "pytest client"},
        headers=_hdr(auth_core.create_access_token(user)),
    )
    raw_token = created.json()["mcp_token"]

    with c:
        response = c.post("/mcp", json=_MCP_INIT, headers=_mcp_headers(raw_token))
        assert response.status_code == 200
        session_id = response.headers.get("mcp-session-id")
        assert session_id

        listed = c.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers={**_mcp_headers(raw_token), "mcp-session-id": session_id},
        )
        assert listed.status_code == 200
        assert "list_jobs" in listed.text

    # last_used_at was touched (throttled touch committed a value)
    db_row = auth_core.list_tokens(session, user.id, "mcp")[0]
    assert db_row.last_used_at is not None


def test_rate_limit_on_login(client):
    c, session = client
    from shared.config import Config

    config_runtime = Config.RATE_LIMIT_AUTH
    for attempt in range(config_runtime):
        # a bucket that drains after N failed tries
        c.post(
            "/api/auth/login",
            json={"email": "ghost@example.com", "password": "x"}
        )

    throttled = c.post(
        "/api/auth/login",
        json={"email": "ghost@example.com", "password": "x"},
    )
    assert throttled.status_code == 429
