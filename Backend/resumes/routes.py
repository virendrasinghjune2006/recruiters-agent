"""
Resumes REST surface.

Endpoints:
  GET    /resumes                     list resumes (masked content flag)
  POST   /resumes                     multipart upload (PDF/DOCX)
  PATCH  /resumes/{resume_id}        rename / description / set default
  DELETE /resumes/{resume_id}        delete
  POST   /resumes/sync                run Drive folder reconcile now
  GET    /resumes/drive/status       Drive connection state
  POST   /resumes/drive/connect      start OAuth (consent URL)
  POST   /resumes/drive/token        manual auth-code paste → refresh token
  POST   /resumes/drive/disconnect   clear Drive creds

Plus the Google OAuth callback that completes the connect flow:
  /api/integrations/google/callback?code=...&state=...
"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from auth.models import User
from auth.preferences import effective_runtime_prefs, update as update_prefs
from resumes import drive_sync, extraction
from resumes.models import Resume
from resumes.service import (
    create_resume,
    delete_resume,
    ensure_single_default,
    get_resume,
    list_resumes,
    set_default,
)
from shared.db import get_db

router = APIRouter(prefix="/resumes")


def _session(request: Request) -> Session:
    return next(get_db())


def _primary_user(db: Session) -> User:
    from sqlalchemy import select

    user = db.scalar(
        select(User)
        .where(User.is_admin.is_(True))
        .order_by(User.id)
        .limit(1)
    )
    if not user:
        raise HTTPException(404, "No user configured")
    return user


def _resume_to_dict(db: Session, resume: Resume) -> dict:
    return {
        "id": resume.id,
        "name": resume.name,
        "source": resume.source,
        "drive_file_id": resume.drive_file_id,
        "filename": resume.filename,
        "mime_type": resume.mime_type,
        "size": resume.size,
        "content": resume.content,
        "description": resume.description,
        "is_default": resume.is_default,
        "created_at": (
            resume.created_at.isoformat() if resume.created_at else None
        ),
    }


def _drive_redirect_uri(request: Request) -> str:
    return str(request.base_url).rstrip("/") + "/api/integrations/google/callback"


# ======================================================================
# Resumes CRUD
# ======================================================================


@router.get("", operation_id="list_resumes")
def list_resumes_route(db: Session = Depends(_session)):
    return {
        "items": [_resume_to_dict(db, r) for r in list_resumes(db)],
    }


@router.post("", operation_id="create_resume")
async def create_resume_route(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    description: str | None = Form(default=None),
    db: Session = Depends(_session),
):
    supported = (
        (file.filename or "").lower().endswith((".pdf", ".docx"))
        or file.content_type
        in (
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.ms-word",
        )
    )

    if not supported:
        raise HTTPException(415, "Only PDF and DOCX resumes are supported")

    data = await file.read()
    text = extraction.extract_text(file.filename, file.content_type, data)

    if not text and len(data) < 32:
        raise HTTPException(422, "Uploaded file looks empty.")

    final_name = name or (file.filename or "resume.pdf").split(".")[0].title()

    resume = create_resume(
        db,
        name=final_name,
        source="local",
        filename=file.filename,
        mime_type=file.content_type,
        size=len(data),
        content=text,
        description=description,
    )

    return _resume_to_dict(db, resume)


@router.patch("/{resume_id}", operation_id="update_resume")
def update_resume_route(
    resume_id: int,
    name: str | None = None,
    description: str | None = None,
    is_default: bool | None = None,
    db: Session = Depends(_session),
):
    resume = get_resume(db, resume_id)

    if not resume:
        raise HTTPException(404, "Resume not found.")

    if name is not None:
        resume.name = name

    if description is not None:
        resume.description = description

    if is_default is not None:
        set_default(db, resume_id)

    ensure_single_default(db)
    db.refresh(resume)

    return _resume_to_dict(db, resume)


@router.delete("/{resume_id}", operation_id="delete_resume")
def delete_resume_route(
    resume_id: int,
    db: Session = Depends(_session),
):
    if not delete_resume(db, resume_id):
        raise HTTPException(404, "Resume not found.")
    return {"ok": True}


# ======================================================================
# Drive sync
# ======================================================================


@router.get("/drive/status", operation_id="get_drive_status")
def drive_status(db: Session = Depends(_session)):
    prefs = effective_runtime_prefs(db)

    return {
        "configured": drive_sync.is_configured(prefs),
        "connected": drive_sync.is_connected(prefs),
        "folder_id": (prefs.get("drive_folder_id") or "") or None,
        "sync_mode": prefs.get("resumes_sync_mode") or "manual",
        "interval_minutes": prefs.get("resumes_sync_interval_minutes") or 5,
    }


@router.post("/drive/connect", operation_id="connect_drive")
def drive_connect(
    request: Request,
    db: Session = Depends(_session),
):
    prefs = effective_runtime_prefs(db)

    try:
        url = drive_sync.authorization_url(prefs, _drive_redirect_uri(request))
        return {"authorization_url": url}
    except drive_sync.DriveSyncError as exc:
        raise HTTPException(400, str(exc))


@router.post("/drive/token", operation_id="exchange_drive_token")
def drive_token(
    payload: dict,
    request: Request,
    db: Session = Depends(_session),
):
    code = (payload.get("code") or "").strip()
    if not code:
        raise HTTPException(400, "Missing authorization code.")

    prefs = effective_runtime_prefs(db)
    refresh_token = drive_sync.exchange_code(
        prefs,
        code,
        _drive_redirect_uri(request),
    )

    user = _primary_user(db)
    stored = dict(user.preferences or {})
    stored["drive_refresh_token"] = refresh_token
    update_prefs(user, stored)
    db.commit()

    return {"ok": True, "connected": True}


@router.post("/drive/disconnect", operation_id="disconnect_drive")
def drive_disconnect(db: Session = Depends(_session)):
    user = _primary_user(db)
    stored = dict(user.preferences or {})
    stored["drive_refresh_token"] = None
    update_prefs(user, stored)
    db.commit()
    return {"ok": True}


@router.post("/sync", operation_id="sync_resumes")
def sync_resumes(db: Session = Depends(_session)):
    prefs = effective_runtime_prefs(db)

    if not drive_sync.is_connected(prefs):
        raise HTTPException(
            503,
            "Drive not connected — connect from Settings first.",
        )

    try:
        report = drive_sync.reconcile(db)
    except drive_sync.DriveSyncError as exc:
        raise HTTPException(502, str(exc))

    return {"ok": True, **report}


# ======================================================================
# Google OAuth callback (public — no JWT yet: token exchange carries it)
# ======================================================================


@router.get("/integrations/google/callback")
@router.post("/integrations/google/callback")
def google_callback(
    code: str,
    request: Request,
    db: Session = Depends(_session),
):
    prefs = effective_runtime_prefs(db)
    refresh_token = drive_sync.exchange_code(
        prefs,
        code,
        _drive_redirect_uri(request),
    )

    user = _primary_user(db)
    stored = dict(user.preferences or {})
    stored["drive_refresh_token"] = refresh_token
    update_prefs(user, stored)
    db.commit()

    return {"ok": True, "connected": True}
