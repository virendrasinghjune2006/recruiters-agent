"""
Runtime user preferences — the settings UI's single source of truth.

Per-user values live in the JSON `preferences` column on `users`
(auth/models.py). Every field has a validated, bounded contract here;
unknown keys are dropped, out-of-range values are clamped.

Consumers (scraper worker, JD analyzer, jobs list) read *effective*
values: the user's stored value when set, otherwise the env var the
service used to rely on (shared.config.Config). That keeps existing
deployments working while the Settings UI takes over the knobs.

Sensitive values (gmail_password, drive_client_secret, drive tokens)
are masked in API responses and never round-trip through the UI; a
masked sentinel in a PUT payload is treated as "unchanged".

REST: GET/PUT /api/auth/preferences (auth/routes.py).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from auth.models import User
from shared.config import Config

# Sentinel a masked API response uses in place of a real secret.
MASKED = "••••••"

SECRET_FIELDS = frozenset(
    {
        "gmail_password",
        "drive_client_secret",
        "drive_refresh_token",
    }
)

# ----------------------------------------------------------------------
# Field contract
# ----------------------------------------------------------------------
# type: "bool" | "int" | "str" | enum(values)
# default comes from Config so the env file stays the fallback.

_FIELDS: dict[str, dict[str, Any]] = {
    # --- Scraper (Gmail extraction) ---
    "mail_delete_after_extract": {
        "type": "bool",
        "default": False,
        "description": "Delete extracted job mails from Gmail after parsing",
    },
    "gmail_email": {
        "type": "str",
        "default": None,
        "max_length": 320,
        "description": "Gmail account address for IMAP extraction",
    },
    "gmail_password": {
        "type": "str",
        "default": None,
        "max_length": 500,
        "secret": True,
        "description": "Gmail app password (kept to IMAP access)",
    },
    # --- JD Analyzer ---
    "jd_analysis_retries": {
        "type": "int",
        # Default resolves from Config at call time so the .env (or a
        # patched Config in tests) stays the live fallback value.
        "config_fallback": "JD_ANALYSIS_RETRIES",
        "min": 0,
        "max": 10,
        "description": "Attempts per job when the LLM analysis fails",
    },
    "jd_analysis_batch_size": {
        "type": "int",
        "config_fallback": "JD_ANALYSIS_BATCH_SIZE",
        "min": 1,
        "max": 100,
        "description": "Jobs analyzed per analyzer run",
    },
    # --- Workspace rules ---
    "active_job_days": {
        "type": "int",
        "default": 7,
        "min": 1,
        "max": 365,
        "description": "Jobs older than this many days are non-active "
        "(hidden from the default list)",
    },
    # --- Job cleanup (delete stale jobs) ---
    "jobs_auto_delete_enabled": {
        "type": "bool",
        "default": False,
        "description": "Automatically delete non-applied jobs older than "
        "jobs_auto_delete_days",
    },
    "jobs_auto_delete_days": {
        "type": "int",
        "default": 30,
        "min": 1,
        "max": 365,
        "description": "Delete non-applied jobs discovered more than this "
        "many days ago (auto mode or the manual 'Delete now' run)",
    },
    # --- Google Drive / Resumes ---
    "resumes_sync_mode": {
        "type": "enum",
        "values": ("auto", "manual"),
        "default": "manual",
        "description": "Drive-folder resume sync: automatic background or on-demand",
    },
    "resumes_sync_interval_minutes": {
        "type": "int",
        "default": 5,
        "min": 1,
        "max": 1440,
        "description": "Auto-sync cadence for the Drive resumes folder",
    },
    "drive_client_id": {
        "type": "str",
        "default": None,
        "max_length": 400,
        "description": "Google OAuth client id for Drive access",
    },
    "drive_client_secret": {
        "type": "str",
        "default": None,
        "max_length": 400,
        "secret": True,
        "description": "Google OAuth client secret for Drive access",
    },
    "drive_folder_id": {
        "type": "str",
        "default": None,
        "max_length": 200,
        "description": "Drive folder id reserved for resumes",
    },
    "drive_refresh_token": {
        "type": "str",
        "default": None,
        "max_length": 1000,
        "secret": True,
        "description": "OAuth refresh token granted by the Drive connect flow",
    },
}


# ----------------------------------------------------------------------
# Normalization / loading
# ----------------------------------------------------------------------


def _clamp(field: str, value: Any) -> Any:
    """Validate one value against its contract; None → default."""
    spec = _FIELDS[field]
    kind = spec["type"]

    if kind == "bool":
        return bool(value) if isinstance(value, bool) else bool(spec["default"])

    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            value = spec.get("default")
            if value is None:
                fallback = spec.get("config_fallback")
                value = getattr(Config, fallback) if fallback else spec.get("min", 0)
        return max(spec["min"], min(spec["max"], value))

    if kind == "enum":
        if isinstance(value, str) and value in spec["values"]:
            return value
        return spec["default"]

    # str
    if not isinstance(value, str):
        return spec["default"]
    value = value.strip()
    if not value:
        return None
    return value[: spec["max_length"]]


def normalize(raw: dict | None) -> dict:
    """Full preference dict with defaults filled in and values clamped."""
    raw = raw or {}
    return {field: _clamp(field, raw.get(field)) for field in _FIELDS}


def load_effective(user: User | None) -> dict:
    """User's stored preferences normalized; defaults when unset."""
    stored = (user.preferences or {}) if user is not None else {}
    return normalize(stored)


def effective_runtime_prefs(db: Session) -> dict:
    """
    Preferences of the workspace's primary (admin) user.

    Runtime workers (scraper, analyzer, drive sync) run outside a
    request, so they use the first admin's settings; a per-user split
    is not meaningful for a single-operator deployment yet.
    """
    user = db.scalar(
        select(User).where(User.is_admin.is_(True)).order_by(User.id).limit(1)
    )
    return load_effective(user)


def gmail_credentials(prefs: dict) -> tuple[str | None, str | None]:
    """
    Effective (email, app_password) for IMAP extraction.

    DB-stored values win; the .env-derived Config values remain the
    fallback so nothing breaks before the user saves settings once.
    """
    email = prefs.get("gmail_email") or Config.GMAIL_EMAIL
    password = prefs.get("gmail_password") or Config.GMAIL_APP_PASSWORD
    return email, password


# ----------------------------------------------------------------------
# Serialization for the API
# ----------------------------------------------------------------------


def masked(prefs: dict) -> dict:
    """
    API-safe view: secrets replaced by the MASKED sentinel and a
    `*_set` flag so the UI can show "configured" without values.
    """
    out: dict[str, Any] = {}
    for field, spec in _FIELDS.items():
        value = prefs.get(field)
        if spec.get("secret"):
            out[field] = MASKED if value else None
            out[f"{field}_set"] = bool(value)
        else:
            out[field] = value
    return out


def unmask_unchanged(current: dict, payload: dict) -> dict:
    """
    Secrets sent back as MASKED (or None/"") mean 'leave unchanged'.

    Applies to a normalized payload before writing; also returns the
    payload with secrets that meant "clear" as None.
    """
    merged = dict(current)
    for field in SECRET_FIELDS:
        if field in payload:
            incoming = payload[field]
            if incoming in (None, MASKED, ""):
                payload[field] = merged[field]
    return payload


def update(user: User, payload: dict) -> dict:
    """
    Validate a partial payload and persist it onto the user row.

    Returns the fresh masked view. Unknown keys are ignored; empty
    secret entries never wipe a configured secret (use MASKED echo).
    """
    stored = dict(user.preferences or {})
    payload = unmask_unchanged(load_effective(user) if not stored else stored, payload)

    for field, value in payload.items():
        if field not in _FIELDS:
            continue
        if value is None or value == "":
            if _FIELDS[field].get("secret"):
                # Explicit clearing is via None only when the client
                # also sends the field with an empty string — but the
                # masked echo prevents accidental wipes, so honoring
                # an explicit clear here is safe.
                stored[field] = None
            else:
                stored[field] = None
        else:
            stored[field] = _clamp(field, value)

    user.preferences = stored
    return masked(load_effective(user))


def field_descriptions() -> dict:
    """Contract metadata for the settings UI (OpenAPI-friendly)."""
    return {
        field: {
            "type": spec["type"]
            if spec["type"] != "enum"
            else "string",
            "choices": spec.get("values"),
            "min": spec.get("min"),
            "max": spec.get("max"),
            "max_length": spec.get("max_length"),
            "secret": bool(spec.get("secret")),
            "description": spec["description"],
        }
        for field, spec in _FIELDS.items()
    }
