"""
JD Analyzer (Agent) persistence: analyzer run history.

Deliberately separate from Scraper/models.py WorkerRun: that table is
shaped around the Gmail/job funnel (emails_*, jobs_created), and
analyzer runs would need to write meaningless zeros into those columns
and would surface in scraper run history. A dedicated table keeps
SCRAPING ≠ INTELLIGENCE ANALYSIS at the persistence layer too.
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from shared.base import Base


# ======================================================================
# Analyzer Run (JD Intelligence Agent)
# ======================================================================

class AnalyzerRun(Base):
    """
    Stores the execution history of each JD Analyzer (Agent) run,
    tracked separately from scraper worker runs.
    """

    __tablename__ = "analyzer_runs"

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

    # running / completed / failed
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="running",
    )

    # ------------------------------------------------------------------
    # Job selection / outcome counters
    # ------------------------------------------------------------------

    # Claimed from the queue (pending + processing + retryable failed).
    jobs_selected: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Jobs without a stored JD — never sent to the LLM.
    jobs_no_jd: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Validated analyses persisted this run.
    jobs_analyzed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Jobs whose analysis failed this run (attempts incremented).
    jobs_failed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # ------------------------------------------------------------------
    # Batch progress
    # ------------------------------------------------------------------

    batch_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    batches_processed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Selection scope of the run, e.g. "today", "last_7_days",
    # "custom 2026-10-20..2026-10-28", "all". Purely informational —
    # the boundaries used were resolved from it at trigger time.
    date_filter: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    __table_args__ = (
        Index(
            "ix_analyzer_runs_started_at",
            "started_at",
        ),
        Index(
            "ix_analyzer_runs_status",
            "status",
        ),
    )
