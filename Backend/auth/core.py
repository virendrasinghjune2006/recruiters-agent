"""
Authentication core for JobLens.

Covers everything the auth enforcement needs, pure of FastAPI so the
same functions are used by REST routes, the MCP auth middleware and
the create_admin bootstrap script:

- password hashing (argon2id, never SHA-256)
- raw token generation + SHA-256 hashing (rt_/mcp_/inv_ prefixes so a
  leaked token announces its kind)
- short-lived HS256 access JWTs (stateless; verified on every request)
- refresh token issuance/rotation with reuse detection (revokes the
  whole rotation family)
- MCP personal access token lifecycle
- single-use invite tokens for account creation

Only SHA-256 password grades: raw tokens are long and random, so the
-hash comparison is the only thing that matters; passwords use argon2.
"""

import hashlib
import logging
import secrets
import uuid
import warnings
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from shared.config import Config
from auth.models import AuthToken, User

logger = logging.getLogger("auth")

_password_hasher = PasswordHasher()  # argon2id with library defaults


def _aware(dt: datetime | None) -> datetime | None:
    """
    Normalize a DATETIME READ FROM THE DB to existential-aware UTC.

    Postgres TIMESTAMPTZ reads back aware; SQLite (tests, dev spikes)
    reads back naive. Comparisons must never mix the two → all are
    normalized to timezone-aware UTC via _aware().
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _now() -> datetime:
    return datetime.now(timezone.utc)

# Falls back to a development secret with a loud warning, so tests and
# local development never fail. Deployment must set JWT_SECRET.
_jwt_secret: str | None = Config.JWT_SECRET

if not _jwt_secret:
    warnings.warn(
        "JWT_SECRET is not set — using an insecure development secret. "
        "Set JWT_SECRET before exposing this service.",
        RuntimeWarning,
        stacklevel=2,
    )
    # Fixed dev placeholder; NOT a valid production secret but long
    # enough for HS256 (RFC 7518 §3.2 wants >=32 bytes for SHA-256).
    _jwt_secret = "insecure-dev-secret-joblens-0123456789abcdef"
elif len(_jwt_secret) < 32:
    warnings.warn(
        "JWT_SECRET is shorter than 32 bytes — below the HS256 "
        "minimum recommended by RFC 7518. Generate a longer secret.",
        RuntimeWarning,
        stacklevel=2,
    )


# ======================================================================
# Passwords (argon2)
# ======================================================================


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        _password_hasher.verify(password_hash, password)
        return True
    except VerifyMismatchError:
        return False


# ======================================================================
# Raw token helpers
# ======================================================================


def new_token(prefix: str) -> tuple[str, str]:
    """Return (raw_token, token_hash). The raw token is shown once."""
    raw = f"{prefix}_{secrets.token_urlsafe(32)}"
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ======================================================================
# Access JWT (HS256)
# ======================================================================


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.name,
        "is_admin": bool(user.is_admin),
        "scopes": list(user.scopes or []),
        "iss": Config.JWT_ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=Config.ACCESS_TOKEN_MINUTES),
    }
    return pyjwt.encode(claims, _jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    """
    Raise TokenError on any signature/expiry/issuer failure. Returns
    the verified claims (sub, email, is_admin, scopes, ...).
    """
    try:
        return pyjwt.decode(
            token,
            _jwt_secret,
            algorithms=["HS256"],
            options={
                "require": ["sub", "exp", "iat", "iss"],
            },
            issuer=Config.JWT_ISSUER,
        )
    except pyjwt.PyJWTError as exc:
        raise TokenError(str(exc) or "Invalid token") from exc


class TokenError(Exception):
    pass


# ======================================================================
# User operations
# ======================================================================


def create_user(
    db: Session,
    email: str,
    password: str,
    name: str | None = None,
    is_admin: bool = False,
    scopes: list[str] | None = None,
) -> User:
    user = User(
        email=email.strip().lower(),
        name=name,
        password_hash=hash_password(password),
        is_admin=is_admin,
        scopes=scopes or [],
    )
    db.add(user)
    db.commit()
    return user


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(
        select(User).where(User.email == email.strip().lower())
    )


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not verify_password(user.password_hash, password):
        return None
    return user


# ======================================================================
# Refresh tokens (rotation + reuse detection)
# ======================================================================


def _refresh_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(
        days=Config.REFRESH_TOKEN_DAYS
    )


def issue_refresh(db: Session, user_id: int) -> str:
    """Start a new refresh family for a login; returns the raw token."""
    raw, token_hash = new_token("rt")
    db.add(
        AuthToken(
            user_id=user_id,
            kind="refresh",
            token_hash=token_hash,
            family_id=str(uuid.uuid4()),
            expires_at=_refresh_expiry(),
        )
    )
    db.commit()
    return raw


def rotate_refresh(db: Session, raw: str) -> tuple[str, User]:
    """
    Rotate a valid refresh token.

    Returns (new_raw, user). Reusing a previously rotated/revoked
    refresh token revokes the ENTIRE family (assumption: replayed
    token theft) and raises TokenError.
    """
    row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw),
            AuthToken.kind == "refresh",
        )
    )
    if not row:
        raise TokenError("Unknown refresh token")
    if row.revoked_at is not None:
        # Reuse detection — this instance was already rotated or
        # explicitly revoked. Revoke the whole family.
        db.execute(
            update(AuthToken)
            .where(
                AuthToken.family_id == row.family_id,
                AuthToken.kind == "refresh",
                AuthToken.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(timezone.utc))
        )
        db.commit()
        raise TokenError("Refresh token reuse detected")

    if row.expires_at is not None and _aware(row.expires_at) <= _now():
        raise TokenError("Refresh token expired")

    user = db.get(User, row.user_id)
    if not user:
        raise TokenError("User no longer exists")

    raw_new, token_hash_new = new_token("rt")
    # Same family, old instance marked rotated (revoked)
    row.revoked_at = datetime.now(timezone.utc)
    db.add(
        AuthToken(
            user_id=user.id,
            kind="refresh",
            token_hash=token_hash_new,
            family_id=row.family_id,
            expires_at=_refresh_expiry(),
        )
    )
    db.commit()
    return raw_new, user


def revoke_refresh(db: Session, raw: str) -> None:
    """Best-effort logout revocation (unknown token = fine)."""
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.token_hash == hash_token(raw),
            AuthToken.kind == "refresh",
            AuthToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    db.commit()


# ======================================================================
# MCP personal access tokens
# ======================================================================


def issue_mcp_token(
    db: Session,
    user_id: int,
    name: str,
    expires_in_days: int | None = None,
    scopes: list[str] | None = None,
) -> str:
    raw, token_hash = new_token("mcp")
    expires_at = (
        datetime.now(timezone.utc) + timedelta(days=expires_in_days)
        if expires_in_days
        else None
    )
    db.add(
        AuthToken(
            user_id=user_id,
            kind="mcp",
            name=name,
            token_hash=token_hash,
            scopes=scopes or [],
            expires_at=expires_at,
        )
    )
    db.commit()
    return raw


def validate_mcp_token(db: Session, raw: str) -> AuthToken | None:
    """
    Active token row (not revoked, not expired) for a raw token.

    Expiry is filtered in Python via _aware() so the check behaves
    identically on Postgres (aware readback) and SQLite (naive).
    """
    row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw),
            AuthToken.kind == "mcp",
            AuthToken.revoked_at.is_(None),
        )
    )
    if not row:
        return None
    expires = _aware(row.expires_at)
    if expires is not None and expires <= _now():
        return None
    return row


def touch_token(db: Session, token_id: int) -> None:
    db.execute(
        update(AuthToken)
        .where(AuthToken.id == token_id)
        .values(last_used_at=datetime.now(timezone.utc))
    )
    db.commit()


def list_tokens(db: Session, user_id: int, kind: str) -> list[AuthToken]:
    return list(
        db.scalars(
            select(AuthToken)
            .where(
                AuthToken.user_id == user_id,
                AuthToken.kind == kind,
            )
            .order_by(AuthToken.created_at.desc())
        )
    )


def revoke_token(db: Session, user_id: int, token_id: int, kind: str) -> bool:
    row = db.get(AuthToken, token_id)
    if not row or row.user_id != user_id or row.kind != kind:
        return False
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return True


# ======================================================================
# Invite tokens (single-use account creation)
# ======================================================================


def issue_invite(
    db: Session,
    email: str | None,
    name: str | None = None,
    expires_in_hours: int | None = None,
) -> str:
    raw, token_hash = new_token("inv")
    hours = expires_in_hours or Config.INVITE_HOURS
    db.add(
        AuthToken(
            user_id=None,
            kind="invite",
            name=name,
            invite_email=email.strip().lower() if email else None,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=hours),
        )
    )
    db.commit()
    return raw


def consume_invite(
    db: Session,
    raw: str,
    email: str,
    password: str,
    name: str | None = None,
) -> User:
    """
    Validate the invite and create the account. Raises TokenError on
    invalid/expired invitations (never reveals whether it was used).
    """
    row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw),
            AuthToken.kind == "invite",
            AuthToken.revoked_at.is_(None),
        )
    )
    if not row:
        raise TokenError("Invalid invitation")
    if row.expires_at is not None and _aware(row.expires_at) <= _now():
        raise TokenError("Invitation expired")
    if get_user_by_email(db, email):
        raise TokenError("Account already exists for that email")
    if row.invite_email and row.invite_email != email.strip().lower():
        raise TokenError("Invitation was issued for a different email")

    user = create_user(db, email, password, name=name, scopes=[])
    # Single use: expires NOW (#revoked would confuse "who was revoked")
    row.revoked_at = datetime.now(timezone.utc)
    row.user_id = user.id
    db.commit()
    return user


# ======================================================================
# Admin bootstrap
# ======================================================================


def bootstrap_admin(db: Session, email: str, password: str) -> User:
    """Idempotent admin creation used by create_admin.py."""
    user = get_user_by_email(db, email)
    if user:
        user.is_admin = True
        db.commit()
        return user
    return create_user(db, email, password, is_admin=True)
