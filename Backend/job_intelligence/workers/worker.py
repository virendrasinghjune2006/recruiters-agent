"""
JD Analyzer run lifecycle (Agent worker).

    create run  →  load pending jobs  →  process batches
    →  update progress  →  finish run

FastAPI creates the AnalyzerRun row first (so POST /analysis/run can
return a run_id immediately), then schedules execute_run()
as a background task. The worker shares NOTHING with the scraper
worker (Scraper/worker.py) — no Gmail, no parsing, no scrape coupling.
"""

from datetime import datetime
import traceback

from shared import logs as logstore
from shared.config import Config
from agent_models import AnalyzerRun
from shared.db import SessionLocal

from ..analyzer import JdAnalyzer


def create_run(
    db,
    date_filter: str | None = None,
) -> AnalyzerRun:
    """
    Create an analyzer run row so the API can return its run_id
    immediately, before the background work starts.

    `date_filter` is the resolved selection label (e.g. "today",
    "last_7_days", "custom 2026-10-20..2026-10-28", "all") recorded
    for run history display.
    """
    run = AnalyzerRun(
        started_at=datetime.now().astimezone(),
        status="running",
        batch_size=Config.JD_ANALYSIS_BATCH_SIZE,
        date_filter=date_filter,
    )

    db.add(run)
    db.commit()
    db.refresh(run)

    return run


def execute_run(
    run_id: int,
    discovered_from=None,
    discovered_to=None,
) -> dict:
    """
    Execute one analyzer run by id (runs from its own DB session, so
    it is safe as a FastAPI background task or standalone function).
    The optional discovered_at bounds come from the trigger's date
    filter and must be timezone-aware datetimes (half-open window).
    """
    db = SessionLocal()

    try:
        run = db.get(AnalyzerRun, run_id)

        if run is None or run.status != "running":
            return {
                "analyzer_run_id": run_id,
                "status": "not_started",
            }

        return JdAnalyzerWorker(db).execute(
            run,
            discovered_from=discovered_from,
            discovered_to=discovered_to,
        )

    finally:
        db.close()


class JdAnalyzerWorker:
    """Owns run-row state: progress updates and final status."""

    def __init__(self, db, provider=None, **pipeline_kwargs):
        self.db = db
        self.provider = provider
        # Extra seam passthrough (fetcher / registry / html_dir /
        # parser_dir / rate_limiter / sleeper) forwarded to JdAnalyzer.
        self.pipeline_kwargs = pipeline_kwargs

    def execute(
        self,
        run: AnalyzerRun,
        discovered_from=None,
        discovered_to=None,
    ) -> dict:
        """
        Process the pending queue, updating the run row in place, and
        finish it. Never raises past the run row: a run failure is
        recorded as FAILED with its error message.
        """
        run.status = "running"
        run.batch_size = run.batch_size or Config.JD_ANALYSIS_BATCH_SIZE
        self.db.commit()

        logstore.record_app_log(
            "job_intelligence",
            f"Analysis run #{run.id} started"
            + (f" (date filter: {run.date_filter})" if run.date_filter else "")
            + ".",
            run_id=run.id,
            db=self.db,
        )

        def update_progress(stats: dict) -> None:
            run.jobs_selected = stats["selected"]
            run.jobs_no_jd = stats["no_jd"]
            run.jobs_analyzed = stats["analyzed"]
            run.jobs_failed = stats["failed"]
            run.batches_processed = stats["batches"]

            self.db.commit()

        try:
            stats = JdAnalyzer(
                self.db,
                provider=self.provider,
                run_id=run.id,
                **self.pipeline_kwargs,
            ).process_pending(
                progress_cb=update_progress,
                discovered_from=discovered_from,
                discovered_to=discovered_to,
            )
        except Exception as exc:  # noqa: BLE001 — run must finish visibly
            self.db.rollback()

            run.status = "failed"
            run.finished_at = datetime.now().astimezone()
            # Preserve any batch progress already committed.
            run.error_message = str(exc)[:2000]
            self.db.commit()

            logstore.record_error_log(
                "job_intelligence",
                f"Analysis run #{run.id} failed: {exc}",
                run_id=run.id,
                detail="".join(
                    traceback.format_exception(type(exc), exc, exc.__traceback__)
                )[-6000:],
                db=self.db,
            )

            return self._report(run)

        run.status = "completed"
        run.finished_at = datetime.now().astimezone()
        self.db.commit()

        logstore.record_app_log(
            "job_intelligence",
            (
                f"Analysis run #{run.id} completed: "
                f"{run.jobs_analyzed} analyzed, {run.jobs_failed} failed, "
                f"{run.jobs_no_jd} NO_JD, {run.batches_processed} batches."
            ),
            run_id=run.id,
            db=self.db,
        )

        return self._report(run)

    @staticmethod
    def _report(run: AnalyzerRun) -> dict:
        return {
            "analyzer_run_id": run.id,
            "status": run.status,
            "jobs_selected": run.jobs_selected,
            "jobs_no_jd": run.jobs_no_jd,
            "jobs_analyzed": run.jobs_analyzed,
            "jobs_failed": run.jobs_failed,
            "batch_size": run.batch_size,
            "batches_processed": run.batches_processed,
        }


def run_status(run: AnalyzerRun) -> dict:
    """Status/progress view of an analyzer run for the API layer."""
    return {
        "run_id": run.id,
        "status": run.status,
        "started_at": (
            run.started_at.isoformat() if run.started_at else None
        ),
        "finished_at": (
            run.finished_at.isoformat() if run.finished_at else None
        ),
        "jobs_selected": run.jobs_selected,
        "jobs_no_jd": run.jobs_no_jd,
        "jobs_analyzed": run.jobs_analyzed,
        "jobs_failed": run.jobs_failed,
        "batch_size": run.batch_size,
        "batches_processed": run.batches_processed,
        "date_filter": run.date_filter,
        "error_message": run.error_message,
    }
