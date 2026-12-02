"""
Shared persistence: operational log rows.

LogEntry is used by every module (scraper worker, JD Analyzer agent,
API layer), so its definition lives in the shared module together with
the logging helpers (shared/logs.py).
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from shared.base import Base


# ======================================================================
# Log Entry (application events + backend errors)
# ======================================================================

class LogEntry(Base):
    """
    Durable operational log rows for the Logs/Operations screen.

    Two clearly separated kinds:
        "app"    — normal application activity (INFO/WARNING),
                   e.g. analyzer/scraper run lifecycle, batch progress.
        "error"  — backend/terminal failures (ERROR/CRITICAL), e.g.
                   Groq API errors, database exceptions, worker
                   crashes; may carry a traceback in `detail`.

    Deliberately minimal: no external logging platform, just rows in
    the same PostgreSQL database, written through shared/logs.py
    helpers.
    """

    __tablename__ = "log_entries"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now().astimezone(),
        index=True,
    )

    # INFO / WARNING / ERROR / CRITICAL
    level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # app / error — see docstring
    kind: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="app",
    )

    # job_intelligence / scraper / api / groq
    component: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # Analyzer or worker run this event belongs to, when applicable.
    run_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Optional technical detail (exception text/traceback).
    detail: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
