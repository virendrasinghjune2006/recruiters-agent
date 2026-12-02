"""
JD Analyzer REST endpoints (/analysis/*).

Mounted by app.py. The API TRIGGERS the agent; it does not implement
it. Groq calls happen only inside job_intelligence/providers/groq_provider.py.
Operational logs are served by app.py (GET /analysis/logs) through the
shared logging helpers, since scraper and API components log there too.
"""

from datetime import date, datetime, time, timedelta

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.db import SessionLocal, get_db
from shared import logs as logstore
from agent_models import AnalyzerRun
from job_intelligence.storage.service import JobIntelligenceService, analysis_dashboard


router = APIRouter()


def _day_boundary(day: date, *, next_day: int = 0) -> datetime:
    """
    Timezone-aware boundary at local midnight of a calendar day
    (+`next_day` days). Never compares naive datetimes against
    tz-aware DB columns. Also used by app.py for the shared
    GET /analysis/logs `since` filter.
    """
    return datetime.combine(
        day + timedelta(days=next_day),
        time.min,
    ).astimezone()


def _resolve_date_filter(
    raw,
) -> tuple[datetime | None, datetime | None, str | None]:
    """
    Resolve the trigger's date_filter into (from, to, label):
    a half-open [from, to) discovered_at window, or (None, None, None)
    for the default full-backlog behavior.
    """
    if raw is None:
        return None, None, None

    if not isinstance(raw, dict):
        raise HTTPException(
            status_code=422,
            detail="'date_filter' must be an object.",
        )

    ftype = raw.get("type", "all_pending")

    if ftype == "all_pending":
        return None, None, None

    today = datetime.now().astimezone().date()

    if ftype == "today":
        from_, to = _day_boundary(today), _day_boundary(today, next_day=1)
        return from_, to, "today"

    if ftype == "tomorrow":
        from_, to = _day_boundary(today, next_day=1), _day_boundary(
            today, next_day=2
        )
        return from_, to, "tomorrow"

    if ftype == "last_7_days":
        from_, to = _day_boundary(
            today - timedelta(days=6)
        ), _day_boundary(today, next_day=1)
        return from_, to, "last_7_days"

    if ftype == "custom":
        start_raw, end_raw = raw.get("start_date"), raw.get("end_date")

        try:
            start_day = date.fromisoformat(str(start_raw))
            end_day = date.fromisoformat(str(end_raw))
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "'date_filter.custom' needs ISO dates "
                    "'YYYY-MM-DD' for start_date/end_date."
                ),
            ) from exc

        if end_day < start_day:
            raise HTTPException(
                status_code=422,
                detail="date_filter end_date must be on or after start_date.",
            )

        from_, to = _day_boundary(start_day), _day_boundary(
            end_day, next_day=1
        )
        return from_, to, f"custom {start_day.isoformat()}..{end_day.isoformat()}"

    raise HTTPException(
        status_code=422,
        detail=(
            "Unsupported date_filter type. Use today, tomorrow, "
            "last_7_days, custom, or all_pending."
        ),
    )


# ======================================================================
# Job Intelligence
# ======================================================================


@router.get("/jobs/analysis/stats", operation_id="get_analysis_statistics")
def analysis_statistics(
    db: Session = Depends(get_db),
):
    """
    Job analysis lifecycle statistics.
    """
    service = JobIntelligenceService(db)

    return service.get_analysis_statistics()


@router.get("/jobs/{job_id}/analysis", operation_id="get_job_analysis")
def get_job_analysis(
    job_id: int,
    db: Session = Depends(get_db),
):
    """
    Get the JD analysis status for one job
    (PENDING / PROCESSING / COMPLETED / FAILED).
    """
    service = JobIntelligenceService(db)

    status = service.get_analysis_status(job_id)

    if not status["found"]:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return status


@router.post("/jobs/{job_id}/analysis/reset", operation_id="reset_job_analysis")
def reset_job_analysis(
    job_id: int,
    db: Session = Depends(get_db),
):
    """
    Return a job to PENDING analysis (manual retry / re-analysis).
    """
    service = JobIntelligenceService(db)

    job = service.reset_analysis(job_id)

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return {
        "reset": True,
        "job_id": job.id,
        "analysis_status": job.analysis_status,
    }


# ======================================================================
# JD Analyzer agent runs
# ======================================================================


@router.post("/analysis/run", operation_id="start_analysis_run")
def start_analysis_run(
    background_tasks: BackgroundTasks,
    payload: dict | None = Body(default=None),
):
    """
    Start one JD Analyzer run in the background.

    Creates and persists the analyzer run immediately and returns its
    run_id without waiting for the analysis to finish. Use
    GET /analysis/runs/{run_id} for progress.

    Optionally accepts a date scope:

        {"date_filter": {"type": "today"}}
        {"date_filter": {"type": "tomorrow"}}
        {"date_filter": {"type": "last_7_days"}}
        {"date_filter": {"type": "custom",
                         "start_date": "2026-10-20",
                         "end_date": "2026-10-28"}}
        {"date_filter": {"type": "all_pending"}}

    Date semantics (§ date filter): selection is scoped by the job's
    `discovered_at`, converted to timezone-aware boundaries server
    side. Omitting the filter preserves the default behavior (the
    whole pending backlog, newest discovered first).
    """
    from job_intelligence.workers.worker import create_run, execute_run

    discovered_from, discovered_to, label = _resolve_date_filter(
        (payload or {}).get("date_filter")
    )

    with SessionLocal() as run_db:
        run_id = create_run(run_db, date_filter=label).id

    background_tasks.add_task(
        execute_run,
        run_id,
        discovered_from,
        discovered_to,
    )

    logstore.record_app_log(
        "api",
        f"Analysis run #{run_id} triggered via API"
        + (f" (date filter: {label})" if label else " (default queue)."),
        run_id=run_id,
    )

    return {
        "run_id": run_id,
        "status": "started",
    }


@router.get("/analysis/runs", operation_id="list_analysis_runs")
def list_analysis_runs(
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    db: Session = Depends(get_db),
):
    """
    Recent JD Analyzer run history (analyzer runs are tracked
    separately from scraper worker runs).
    """
    from job_intelligence.workers.worker import run_status

    statement = (
        select(AnalyzerRun)
        .order_by(
            AnalyzerRun.started_at.desc(),
        )
        .limit(limit)
    )

    runs = list(
        db.scalars(statement).all()
    )

    return {
        "items": [
            run_status(run)
            for run in runs
        ],
    }


@router.get("/analysis/runs/{run_id}", operation_id="get_analysis_run")
def get_analysis_run(
    run_id: int,
    db: Session = Depends(get_db),
):
    """
    JD Analyzer run status/progress
    (running / completed / failed + counters).
    """
    from job_intelligence.workers.worker import run_status

    run = db.get(
        AnalyzerRun,
        run_id,
    )

    if not run:
        raise HTTPException(
            status_code=404,
            detail="Analyzer run not found.",
        )

    return run_status(run)


@router.get("/analysis/dashboard", operation_id="get_analysis_dashboard")
def get_analysis_dashboard(
    db: Session = Depends(get_db),
):
    """
    One aggregate payload for the JD Analyzer dashboard:

        runs            latest run + totals, rates, durations
        jobs            analysis status counts + analyzed-today/recency
        jd_availability with/partial/without JD, by platform
        categories      analyzed category distribution
        platforms       jobs by source
        timeline        discovered / analyzed / errors per day (14 days)

    All numbers are computed in PostgreSQL aggregates — no mock data.
    """
    return analysis_dashboard(db)
