"""
Scraper REST endpoints (/worker/*).

Mounted by app.py; all job writes go through the scraper service,
which delegates job intake to the core JobService.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from shared.db import get_db
from Scraper import service as scraper_service


router = APIRouter()


# ======================================================================
# Worker - Start scraping
# ======================================================================


@router.post("/worker/scrape", operation_id="start_worker_scrape")
def start_job_scraper(
    db: Session = Depends(get_db),
):
    """
    Start one scraping run.

    The scraper currently executes synchronously.

    Background execution can be introduced later once the worker
    lifecycle and standalone tool have been fully verified.
    """
    return scraper_service.start_scrape_cycle(db)


# ======================================================================
# Worker history
# ======================================================================


@router.get("/worker/runs", operation_id="list_worker_runs")
def get_worker_runs(
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    db: Session = Depends(get_db),
):
    runs = scraper_service.list_worker_runs(db, limit)

    return {
        "items": [
            scraper_service.worker_run_to_dict(run)
            for run in runs
        ],
    }


@router.get("/worker/runs/{run_id}", operation_id="get_worker_run")
def get_worker_run(
    run_id: int,
    db: Session = Depends(get_db),
):
    run = scraper_service.get_worker_run(db, run_id)

    if not run:
        raise HTTPException(
            status_code=404,
            detail="Worker run not found.",
        )

    return scraper_service.worker_run_to_dict(run)
