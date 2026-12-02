"""
Google Drive sync for the resumes folder — raw REST over httpx.

No google-* SDK dependency: the workspace's Drive creds (OAuth client
id/secret + refresh token) and folder id live in the user preferences
store (auth/preferences.py). Sync reconciles:

  - new Drive files          → inserts (source="drive")
  - removed Drive files      → deletes the matching local rows
  - renamed / re-uploaded    → metadata refreshed (matched by file id)

Auth: the OAuth authorization-code flow. /resumes/drive/connect
returns the Google consent URL; the /api/integrations/google/callback
public callback (or the manual code paste) exchanges the code and
stores the refresh token in preferences.
"""


from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth.preferences import effective_runtime_prefs
from resumes.models import Resume
from resumes.service import ensure_single_default

DRIVE_FILES_SCOPE = "https://www.googleapis.com/auth/drive.file"

_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
_OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"


class DriveSyncError(RuntimeError):
    """Raised when the Drive folder cannot be reached/authorized."""


def is_configured(prefs: dict) -> bool:
    """Client id + secret present."""
    return bool(
        (prefs.get("drive_client_id") or "").strip()
        and (prefs.get("drive_client_secret") or "").strip()
    )


def is_connected(prefs: dict) -> bool:
    """Plus a granted refresh token."""
    return is_configured(prefs) and bool(
        (prefs.get("drive_refresh_token") or "").strip()
    )


def authorization_url(
    prefs: dict,
    redirect_uri: str,
) -> str:
    """
    Google consent-screen URL for the offline (refresh token) flow.
    """
    if not is_configured(prefs):
        raise DriveSyncError(
            "Drive client id/secret missing — save them in Settings first."
        )

    params = {
        "client_id": prefs["drive_client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": DRIVE_FILES_SCOPE,
        "access_type": "offline",
        "prompt": "consent",
    }

    return _OAUTH_AUTH_URL + "?" + str(
        httpx.QueryParams(
            params,
            encoding="utf-8",
        )
    )


def exchange_code(
    prefs: dict,
    code: str,
    redirect_uri: str,
) -> str:
    """
    Exchange an authorization code for a refresh token (returned).
    Raises DriveSyncError on any Google-side rejection.
    """
    data = {
        "client_id": prefs.get("drive_client_id") or "",
        "client_secret": prefs.get("drive_client_secret") or "",
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(_OAUTH_TOKEN_URL, data=data)

    if response.status_code != 200:
        detail = response.json().get(
            "error", response.text[:200]
        )
        raise DriveSyncError(f"Token exchange failed: {detail}")

    refresh_token = response.json().get("refresh_token")

    if not refresh_token:
        raise DriveSyncError("Google did not return a refresh token.")

    return refresh_token


def _access_token(prefs: dict) -> str:
    if not is_connected(prefs):
        raise DriveSyncError(
            "Drive is not connected — run the connect flow in Settings."
        )

    data = {
        "client_id": prefs["drive_client_id"],
        "client_secret": prefs["drive_client_secret"],
        "refresh_token": prefs["drive_refresh_token"],
        "grant_type": "refresh_token",
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(_OAUTH_TOKEN_URL, data=data)

    if response.status_code != 200:
        raise DriveSyncError("Drive session expired — reconnect Drive.")

    return response.json()["access_token"]


def list_folder_files(prefs: dict) -> list[dict[str, Any]]:
    """
    Non-trashed files in the configured resumes folder:

        [{"id", "name", "mimeType", "size"}...]
    """
    folder_id = (prefs.get("drive_folder_id") or "").strip()

    if not folder_id:
        raise DriveSyncError(
            "Drive folder id missing — set it in Settings."
        )

    token = _access_token(prefs)
    params = {
        "q": f"'{folder_id}' in parents and trashed = false",
        "fields": "files(id,name,mimeType,size)",
        "pageSize": 200,
        "orderBy": "name_natural",
    }

    with httpx.Client(timeout=30) as client:
        response = client.get(
            _DRIVE_FILES_URL,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )

    if response.status_code == 401:
        raise DriveSyncError(
            "Drive session expired — reconnect Drive in Settings."
        )
    if response.status_code == 404 or response.status_code == 403:
        raise DriveSyncError(
            "Cannot access the resumes folder — check the folder id."
        )
    if response.status_code != 200:
        raise DriveSyncError(
            f"Drive listing failed ({response.status_code})."
        )

    return response.json().get("files", [])


def download_file(prefs: dict, file_id: str) -> bytes:
    """Download one Drive file's bytes."""
    token = _access_token(prefs)

    with httpx.Client(timeout=120) as client:
        response = client.get(
            f"{_DRIVE_FILES_URL}/{file_id}",
            headers={"Authorization": f"Bearer {token}"},
            params={"alt": "media"},
        )

    if response.status_code != 200:
        raise DriveSyncError(
            f"Drive download failed ({response.status_code})."
        )

    return response.content


def reconcile(db: Session) -> dict:
    """
    One full folder pass. Returns a report the routes/scheduler can
    surface: {added, updated, removed, contents_changed, total}.

    Network I/O (listing/download) happens BEFORE any write, so no DB
    transaction is held while talking to Google — a slow API call must
    never hold row/table locks.
    """
    prefs = effective_runtime_prefs(db)

    # ---- network phase (no open transaction) ----
    files = list_folder_files(prefs)

    payloads: list[dict[str, Any]] = []
    for file_ in files:
        file_id = file_.get("id")
        if not file_id:
            continue
        name = (file_.get("name") or "Untitled").strip()
        mime = file_.get("mimeType")
        try:
            size = int(file_.get("size") or 0)
        except (TypeError, ValueError):
            size = None

        existing_row = db.scalar(
            select(Resume).where(
                Resume.source == "drive",
                Resume.drive_file_id == file_id,
            )
        )
        needs_download = (
            existing_row is None
            or not existing_row.content
            or existing_row.filename != name
            or (existing_row.size or 0) != (size or 0)
        )
        if not needs_download:
            continue

        try:
            data = download_file(prefs, file_id)
        except DriveSyncError:
            raise
        payloads.append(
            {
                "file_id": file_id,
                "name": name,
                "mime": mime,
                "size": size,
                "data": data,
            }
        )

    # ---- write phase (short transaction) ----
    report = {
        "added": 0,
        "updated": 0,
        "removed": 0,
        "text_extraction_failed": 0,
        "total": len(files),
    }

    from resumes.extraction import extract_text

    drive_ids = {f["id"] for f in files if f.get("id")}

    for payload in payloads:
        text = extract_text(payload["name"], payload["mime"], payload["data"])
        if text is None:
            report["text_extraction_failed"] += 1

        resume = db.scalar(
            select(Resume).where(
                Resume.source == "drive",
                Resume.drive_file_id == payload["file_id"],
            )
        )

        if resume is None:
            resume = Resume(
                name=payload["name"],
                source="drive",
                drive_file_id=payload["file_id"],
                filename=payload["name"],
                mime_type=payload["mime"],
                size=payload["size"] or len(payload["data"]),
                content=text,
            )
            db.add(resume)
            report["added"] += 1
        else:
            if text:
                resume.content = text
            resume.filename = payload["name"]
            resume.name = payload["name"]
            resume.mime_type = payload["mime"]
            resume.size = payload["size"] or resume.size
            report["updated"] += 1

    # Removed in Drive → remove locally.
    for stale in db.scalars(
        select(Resume).where(
            Resume.source == "drive",
            Resume.drive_file_id.notin_(drive_ids or {""}),
        )
    ):
        db.delete(stale)
        report["removed"] += 1

    db.commit()
    ensure_single_default(db)
    return report
