"""
Resumes schema: the resumes table.

Separate module model file, sharing the single declarative Base
(create_all brings the table up non-destructively).
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from shared.base import Base


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    # NULL for locally-uploaded resumes; set once the Drive connect
    # flow grants the workspace (single-operator model).
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # user-displayed name (the file name minus extension for uploads,
    # the Drive file name for synced resumes).
    name: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
    )

    # local | drive
    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="local",
    )

    # Drive identity; the sync matches resumes to Drive files by it.
    drive_file_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )

    filename: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    mime_type: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    size: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Extracted plain text — ready for the future resume-matching agent.
    content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Agent-selection hint: the user writes which profile this resume
    # targets so a future agent can pick the right one per job.
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Exactly one default resume at a time (enforced in the service).
    is_default: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.now,
    )
