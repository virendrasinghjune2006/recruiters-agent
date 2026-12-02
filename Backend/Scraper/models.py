"""
Scraper persistence: processed-email ledger + scrape run history.

Split from the core catalog schema (Backend/models.py) so the scraper
module owns its own tables. All classes register on the single shared
Base (shared.base).
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from shared.base import Base


# ======================================================================
# Processed Email
# ======================================================================

class ProcessedEmail(Base):
    """
    Stores Gmail messages that were successfully processed.

    The Gmail UID is scoped to the mailbox/account rather than treated
    as a globally unique identifier.
    """

    __tablename__ = "processed_emails"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    email_uid: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    account: Mapped[str | None] = mapped_column(
        String(320),
        nullable=True,
    )

    sender: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    subject: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now().astimezone(),
    )

    __table_args__ = (
        UniqueConstraint(
            "account",
            "email_uid",
            name="uq_processed_emails_account_email_uid",
        ),
        Index(
            "ix_processed_emails_processed_at",
            "processed_at",
        ),
    )


# ======================================================================
# Worker Run
# ======================================================================

class WorkerRun(Base):
    """
    Stores the execution history and summary of each scraper run.
    """

    __tablename__ = "worker_runs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now().astimezone(),
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="running",
    )

    emails_found: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    emails_processed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    emails_skipped: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    emails_failed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    jobs_found: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    jobs_created: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    jobs_existing: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    __table_args__ = (
        Index(
            "ix_worker_runs_started_at",
            "started_at",
        ),
        Index(
            "ix_worker_runs_status",
            "status",
        ),
    )
