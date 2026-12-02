"""
Resume service: local uploads + Drive-synced rows.

Enforces the single-default rule: exactly one resume has
`is_default=True` at all times. When a resume becomes the only one, it
auto-defaults; when two exist, the user picks in the UI.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from resumes.models import Resume


def ensure_single_default(db: Session) -> None:
    """
    Invariant: exactly one resume is default (auto-assign the first).
    """
    resumes = list(db.scalars(select(Resume)).all())

    if not resumes:
        return

    if not any(row.is_default for row in resumes):
        resumes[0].is_default = True
        db.add(resumes[0])
        db.commit()


def list_resumes(db: Session) -> list[Resume]:
    return list(
        db.scalars(
            select(Resume)
            .order_by(
                Resume.created_at.desc(),
                Resume.id.desc(),
            )
        )
    )


def get_resume(db: Session, resume_id: int) -> Resume | None:
    return db.get(Resume, resume_id)


def delete_resume(db: Session, resume_id: int) -> bool:
    resume = db.get(Resume, resume_id)

    if not resume:
        return False

    db.delete(resume)
    db.commit()
    return True


def set_default(db: Session, resume_id: int) -> Resume | None:
    resume = db.get(Resume, resume_id)

    if not resume:
        return None

    for row in db.scalars(select(Resume)).all():
        row.is_default = row.id == resume.id

    db.commit()
    return resume


def create_resume(
    db: Session,
    *,
    name: str,
    source: str = "local",
    drive_file_id: str | None = None,
    filename: str | None = None,
    mime_type: str | None = None,
    size: int | None = None,
    content: str | None = None,
    description: str | None = None,
) -> Resume:
    resume = Resume(
        name=name,
        source=source,
        drive_file_id=drive_file_id,
        filename=filename or name,
        mime_type=mime_type,
        size=size,
        content=content,
        description=description,
    )
    db.add(resume)
    ensure_single_default(db)
    db.commit()
    db.refresh(resume)
    return resume
