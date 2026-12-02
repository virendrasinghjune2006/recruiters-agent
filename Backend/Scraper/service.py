"""
Scraper service: scrape-run lifecycle and worker-run history queries.

Scraper-facing REST routes (Scraper/routes.py) and MCP tools
(Scraper/mcp.py) use these helpers instead of querying WorkerRun rows
directly; job intake itself goes through the core JobService.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from Scraper.models import WorkerRun


def start_scrape_cycle(db: Session) -> dict:
    """
    Run one Gmail scrape cycle synchronously and return its summary.

    External email/job-page processing happens inside Scraper.worker;
    may take significantly longer than normal database operations.
    """
    from Scraper.worker import JobScraper

    return JobScraper(db).run()


# ======================================================================
# Worker-run history
# ======================================================================


def worker_run_to_dict(run: WorkerRun) -> dict:
    return {
        "id": run.id,
        "started_at": (
            run.started_at.isoformat()
            if run.started_at
            else None
        ),
        "finished_at": (
            run.finished_at.isoformat()
            if run.finished_at
            else None
        ),
        "status": run.status,
        "emails_found": run.emails_found,
        "emails_processed": run.emails_processed,
        "emails_skipped": run.emails_skipped,
        "emails_failed": run.emails_failed,
        "jobs_found": run.jobs_found,
        "jobs_created": run.jobs_created,
        "jobs_existing": run.jobs_existing,
        "error_message": run.error_message,
    }


def latest_worker_run(db: Session) -> WorkerRun | None:
    return db.scalar(
        select(WorkerRun)
        .order_by(WorkerRun.started_at.desc())
        .limit(1)
    )


def list_worker_runs(
    db: Session,
    limit: int = 10,
) -> list[WorkerRun]:
    limit = max(1, min(limit, 100))

    return list(
        db.scalars(
            select(WorkerRun)
            .order_by(WorkerRun.started_at.desc())
            .limit(limit)
        ).all()
    )


def get_worker_run(
    db: Session,
    run_id: int,
) -> WorkerRun | None:
    return db.get(WorkerRun, run_id)
