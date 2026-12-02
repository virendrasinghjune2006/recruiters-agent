"""
Job Scraper API — core REST assembly.

app.py is the assembly point only: lifespan/MCP mount, CORS, auth
wiring, the health probe, and the core job-catalog routes it owns.
Everything a module owns lives in that module:

    Scraper/routes.py               POST /worker/scrape, GET /worker/runs...
    job_intelligence/routes.py      /jobs/{id}/analysis, /analysis/run(s), dashboard
    mcp_tools.py                    MCP tool layer (MCPServer instance + tool defs)
    auth/routes.py                  /api/auth/*

GET /analysis/logs stays here: operational logs are shared
infrastructure written by all modules through shared/logs.py.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from shared import logs as logstore
from shared.config import Config
from core.models import Job
from core.service import JobService, job_to_dict
from shared.db import get_db


# ----------------------------------------------------------------------
# MCP over Streamable HTTP (mounted from mcp_tools.py)
#
# The MCP server and the REST API are served by the SAME uvicorn
# process: REST handlers plus `POST/GET/DELETE /mcp` for the
# Model Context Protocol. Tool definitions live in mcp_tools.py and in
# the module tool files (Scraper/mcp.py, job_intelligence/mcp.py).
#
# The mounted StreamableHTTP sub-app owns a session manager that must
# run inside this app's lifespan, and a session manager cannot be
# reused across lifespan startup/shutdown cycles (ASGI test clients
# cycle them per test). So the sub-app and its route are (re)created
# and attached/detached per lifespan run.
# ----------------------------------------------------------------------

from mcp_tools import mcp as mcp_server  # noqa: E402  (tool registration side effect)


@asynccontextmanager
async def _lifespan(_: FastAPI):
    # Production hard gate: refuse to serve traffic with an incomplete
    # production configuration (database URL, JWT secret strength,
    # CORS origins, MCP host allowlist, cookie domain). No-op in
    # development so every local default keeps working.
    Config.validate_deployment()

    # create_all only creates missing tables — safe to run on every
    # startup; adds new tables without touching existing schema.
    # Column additions to existing tables are handled by
    # shared.db.ensure_intelligence_schema (idempotent, Postgres
    # ADD COLUMN IF NOT EXISTS).
    from shared.db import create_tables, ensure_intelligence_schema

    # Transient DNS failures (e.g. mobile-hotspot resolvers silently
    # dropping queries) killed startup before; bootstrap retries a few
    # times so one blip doesn't take the app down.
    _retry_delay = 5.0
    _retry_attempts = 6
    for _attempt in range(1, _retry_attempts + 1):
        try:
            create_tables()
            ensure_intelligence_schema()
            break
        except Exception:
            if _attempt == _retry_attempts:
                raise
            await asyncio.sleep(_retry_delay)

    # In-memory DB == a test process. Background schedulers must never
    # run there (they would hit the real dev database and prune/sync
    # real data during pytest).
    from shared.config import Config as _Config

    _is_test_db = str(_Config.DATABASE_URL).lower().startswith("sqlite")

    # Resume auto-sync (Settings-driven): when the user's preference
    # resumes_sync_mode == "auto", reconcile the Drive resumes folder
    # on the configured cadence. Mode "manual" uses POST /resumes/sync.
    from shared.db import SessionLocal as _SL

    from resumes import drive_sync as _resume_drive_sync
    from resumes.service import ensure_single_default as _resume_ensure_default

    _auto_sync_stop = asyncio.Event()
    _auto_sync_task: asyncio.Task | None = None

    async def _drive_auto_sync() -> None:
        while not _auto_sync_stop.is_set():
            interval = 5
            try:
                db = _SL()
                try:
                    prefs = _resume_drive_sync.effective_runtime_prefs(db)
                    interval = max(
                        1,
                        int(prefs.get("resumes_sync_interval_minutes") or 5),
                    )
                    if prefs.get("resumes_sync_mode") == "auto":
                        report = _resume_drive_sync.reconcile(db)
                        logstore.record_app_log(
                            "resumes",
                            f"Drive resume sync: added={report['added']} "
                            f"updated={report['updated']} removed={report['removed']}.",
                        )
                    _resume_ensure_default(db)
                finally:
                    db.close()
            except Exception:  # noqa: BLE001
                logstore.record_error_log(
                    "resumes",
                    "Drive resume auto-sync cycle failed.",
                )
                interval = 5

            await asyncio.sleep(interval)

    def _start_drive_auto_sync() -> None:
        nonlocal _auto_sync_task
        if _auto_sync_task is None or _auto_sync_task.done():
            _auto_sync_task = asyncio.create_task(_drive_auto_sync())

    def _stop_drive_auto_sync() -> None:
        nonlocal _auto_sync_task
        if _auto_sync_task is not None and not _auto_sync_task.done():
            _auto_sync_stop.set()
            _auto_sync_task.cancel()
            _auto_sync_task = None

    _start_drive_auto_sync() if not _is_test_db else None

    # Stale-job auto-delete (Settings-driven): when the user's
    # jobs_auto_delete_enabled preference is on, delete non-applied
    # jobs older than jobs_auto_delete_days every 60 minutes.
    _job_cleanup_stop = asyncio.Event()
    _job_cleanup_task: asyncio.Task | None = None

    async def _job_auto_cleanup() -> None:
        while not _job_cleanup_stop.is_set():
            try:
                from auth.preferences import effective_runtime_prefs as _prefs

                db = _SL()
                try:
                    prefs = _prefs(db)
                    if prefs.get("jobs_auto_delete_enabled"):
                        report = JobService(db).prune_old_jobs(
                            int(
                                prefs.get("jobs_auto_delete_days")
                                or 30
                            )
                        )
                        if report["deleted"]:
                            logstore.record_app_log(
                                "jobs",
                                (
                                    "Auto-cleanup: deleted "
                                    f"{report['deleted']} job(s) older than "
                                    f"{report['days']} day(s)."
                                ),
                            )
                finally:
                    db.close()
            except Exception:  # noqa: BLE001
                logstore.record_error_log(
                    "jobs",
                    "Job auto-cleanup cycle failed.",
                )

            await asyncio.sleep(3600)

    def _stop_job_cleanup() -> None:
        nonlocal _job_cleanup_task
        if _job_cleanup_task is not None and not _job_cleanup_task.done():
            _job_cleanup_stop.set()
            _job_cleanup_task.cancel()
            _job_cleanup_task = None

    _job_cleanup_task = (
        asyncio.create_task(_job_auto_cleanup()) if not _is_test_db else None
    )

    from mcp.server.transport_security import TransportSecuritySettings

    # Host-allowlist for MCP (DNS rebinding protection). Loopback +
    # testserver always; public domains come from MCP_ALLOWED_HOSTS.
    transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "localhost:*",
            "127.0.0.1:*",
            "[::1]:*",
            "testserver",
            *Config.MCP_ALLOWED_HOSTS,
        ],
    )

    mcp_http_app = mcp_server.streamable_http_app(
        host="127.0.0.1",
        transport_security=transport_security,
    )

    added_routes = list(mcp_http_app.routes)
    app.router.routes.extend(added_routes)

    try:
        async with mcp_server.session_manager.run():
            yield
    finally:
        for route in added_routes:
            if route in app.router.routes:
                app.router.routes.remove(route)
        _stop_drive_auto_sync()
        _stop_job_cleanup()


app = FastAPI(
    title="Job Scraper API",
    description="API for scraped job data and scraper operations.",
    version="1.0.0",
    lifespan=_lifespan,
)

# ----------------------------------------------------------------------
# Auth enforcement (protected-by-default)
#
# Starlette stacks user middleware so the LAST `add_middleware` call
# is the OUTERMOST layer. We register the auth gate FIRST and CORS
# SECOND on purpose: CORSMiddleware (outer) answers browser preflight
# OPTIONS requests without credentials and decorates every other
# response (including 401s from the auth gate) with CORS headers.
#
# Every path not in the explicit public allowlist (health, docs,
# /api/auth/login|refresh|register|logout) requires a valid access
# JWT; /mcp* additionally accepts Bearer mcp_ personal access tokens.
# See auth/middleware.py.
# ----------------------------------------------------------------------

from auth.middleware import AuthGateMiddleware  # noqa: E402
from auth.routes import mcp_token_router, router as auth_router  # noqa: E402


app.add_middleware(AuthGateMiddleware)

if Config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=Config.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth_router)
app.include_router(mcp_token_router)

# ---------------------------------------------------------------------
# Module REST routers (Scraper + JD Analyzer)
# ---------------------------------------------------------------------

from Scraper.routes import router as scraper_router  # noqa: E402
from job_intelligence.routes import (
    _day_boundary,  # shared by the /analysis/logs `since` filter
    router as analysis_router,  # noqa: E402
)
from resumes.routes import router as resumes_router  # noqa: E402

app.include_router(scraper_router)
app.include_router(analysis_router)
app.include_router(resumes_router)


# ======================================================================
# Health
# ======================================================================


@app.get("/health", operation_id="health")
def health():
    return {
        "status": "ok",
        "service": "job-scraper",
    }


# ======================================================================
# Jobs - Statistics
# ======================================================================
#
# Keep static routes such as /jobs/stats before /jobs/{job_id}.
# ======================================================================


@app.get("/jobs/stats", operation_id="get_job_statistics")
def job_statistics(
    db: Session = Depends(get_db),
):
    service = JobService(db)

    return service.get_statistics()


# ======================================================================
# Jobs - List
# ======================================================================


@app.get("/jobs", operation_id="list_jobs")
def list_jobs(
    search: str | None = Query(
        default=None,
        description=(
            "Search jobs by title, company, location, "
            "description, or source."
        ),
    ),
    source: str | None = None,
    company: str | None = None,
    location: str | None = None,
    is_applied: bool | None = None,
    is_walkin: bool | None = None,
    posted_after: datetime | None = None,
    posted_before: datetime | None = None,
    discovered_after: datetime | None = None,
    discovered_before: datetime | None = None,
    category: str | None = None,
    employment_type: str | None = None,
    work_mode: str | None = None,
    seniority: str | None = None,
    analysis_status: str | None = None,
    skill: str | None = None,
    tag: str | None = None,
    has_jd: bool | None = None,
    is_not_interested: bool | None = None,
    application_source: str | None = None,
    activity: str | None = None,
    active_job_days: int | None = None,
    page: int = Query(
        default=1,
        ge=1,
    ),
    page_size: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    db: Session = Depends(get_db),
):
    service = JobService(db)

    jobs, total = service.get_jobs(
        search=search,
        source=source,
        company=company,
        location=location,
        is_applied=is_applied,
        is_walkin=is_walkin,
        posted_after=posted_after,
        posted_before=posted_before,
        discovered_after=discovered_after,
        discovered_before=discovered_before,
        category=category,
        employment_type=employment_type,
        work_mode=work_mode,
        seniority=seniority,
        analysis_status=analysis_status,
        skill=skill,
        tag=tag,
        has_jd=has_jd,
        is_not_interested=is_not_interested,
        application_source=application_source,
        activity=activity,
        active_job_days=active_job_days,
        page=page,
        page_size=page_size,
    )

    return {
        "items": [
            job_to_dict(job)
            for job in jobs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (
            (total + page_size - 1) // page_size
            if total
            else 0
        ),
    }


# ======================================================================
# Jobs - Single
# ======================================================================


@app.get("/jobs/{job_id}", operation_id="get_job")
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
):
    service = JobService(db)

    job = service.get_job(job_id)

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return job_to_dict(job)


# ======================================================================
# Jobs - Create
# ======================================================================


@app.post("/jobs", operation_id="create_job")
def create_job(
    job_data: dict,
    db: Session = Depends(get_db),
):
    """
    Create a job or merge it into an existing job when the service
    determines that it is a duplicate.

    Pydantic request schemas will be introduced separately.
    """

    job = Job(
        title=job_data.get("title"),
        company=job_data.get("company"),
        location=job_data.get("location"),
        experience=job_data.get("experience"),
        salary=job_data.get("salary"),
        description=job_data.get("description"),
        url=job_data.get("url", ""),
        source=job_data.get("source", ""),
        external_job_id=job_data.get(
            "external_job_id"
        ),
        posted_at=_parse_datetime(
            job_data.get("posted_at")
        ),
        is_applied=job_data.get(
            "is_applied",
            False,
        ),
        is_walkin=job_data.get(
            "is_walkin",
            False,
        ),
    )

    service = JobService(db)

    saved_job, is_new = service.create_job(job)

    return {
        "created": is_new,
        "job": job_to_dict(saved_job),
    }


# ======================================================================
# Jobs - Update
# ======================================================================


@app.patch("/jobs/{job_id}", operation_id="update_job")
def update_job(
    job_id: int,
    updates: dict,
    db: Session = Depends(get_db),
):
    """
    Update supported Job fields.

    JobService is responsible for deciding which fields are actually
    accepted and persisted.
    """

    if "posted_at" in updates:
        updates["posted_at"] = _parse_datetime(
            updates["posted_at"]
        )

    service = JobService(db)

    job = service.update_job(
        job_id,
        **updates,
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return job_to_dict(job)


# ======================================================================
# Jobs - Delete
# ======================================================================


@app.delete("/jobs/{job_id}", operation_id="delete_job")
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
):
    service = JobService(db)

    deleted = service.delete_job(job_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return {
        "deleted": True,
        "job_id": job_id,
    }


# ======================================================================
# Job status
# ======================================================================


@app.patch("/jobs/{job_id}/applied", operation_id="mark_job_applied")
def mark_job_applied(
    job_id: int,
    value: bool = True,
    application_source: str | None = Query(
        default=None,
        pattern="^(user|agent)$",
        description=(
            "Who submitted the application: 'user' or 'agent'."
        ),
    ),
    db: Session = Depends(get_db),
):
    service = JobService(db)

    job = service.mark_applied(
        job_id,
        value,
        application_source=application_source,
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return job_to_dict(job)


@app.patch("/jobs/{job_id}/not-interested", operation_id="mark_job_not_interested")
def mark_job_not_interested(
    job_id: int,
    value: bool = True,
    db: Session = Depends(get_db),
):
    service = JobService(db)

    job = service.mark_not_interested(
        job_id,
        value,
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return job_to_dict(job)


@app.post("/jobs/prune", operation_id="prune_old_jobs")
def prune_old_jobs(
    days: int = Query(
        ge=1,
        le=365,
        description="Delete jobs discovered more than this many days ago",
    ),
    keep_applied: bool = Query(
        default=True,
        description="Keep jobs marked applied (history records).",
    ),
    db: Session = Depends(get_db),
):
    """
    Manual run of the stale-job cleanup: deletes non-applied jobs
    older than `days`, regardless of the auto-delete toggle.

    Used by the "Delete jobs older than N days" action in Settings —
    the UI asks for the number of days and calls this endpoint.
    """
    service = JobService(db)
    return service.prune_old_jobs(int(days), keep_applied=keep_applied)


@app.patch("/jobs/{job_id}/walkin", operation_id="mark_job_walkin")
def mark_job_walkin(
    job_id: int,
    value: bool = True,
    db: Session = Depends(get_db),
):
    service = JobService(db)

    job = service.mark_walkin(
        job_id,
        value,
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    return job_to_dict(job)


# ======================================================================
# Operational logs (shared infrastructure — Logs screen)
# ======================================================================


@app.get("/analysis/logs", operation_id="get_analysis_logs")
def get_analysis_logs(
    kind: str | None = Query(default=None),
    level: str | None = Query(default=None),
    component: str | None = Query(default=None),
    run_id: int | None = Query(default=None),
    q: str | None = Query(default=None),
    since: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """
    Operational logs for the Logs screen.

    kind="app"      → normal application activity (INFO/WARNING)
    kind="error"    → backend/terminal failures (ERROR/CRITICAL)

    Optional filters: exact level, component, run_id, text search `q`,
    and `since` (ISO date "YYYY-MM-DD" — inclusive local-day start).
    Ordered newest first.
    """
    since_dt = None

    if since:
        try:
            since_day = date.fromisoformat(since)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="'since' must be an ISO date (YYYY-MM-DD).",
            ) from exc

        since_dt = _day_boundary(since_day)

    return logstore.query_logs(
        db,
        kind=kind,
        level=level,
        component=component,
        run_id=run_id,
        search=q,
        since=since_dt,
        limit=limit,
        offset=offset,
    )


# ======================================================================
# MCP
# ======================================================================


# Expose `POST/GET/DELETE /mcp` (Model Context Protocol over Streamable
# HTTP) from the same uvicorn process as the REST API. Route objects are
# appended after the REST routes; the REST route /mcp/servers below must
# therefore be declared via decorator (matched in order).


@app.get("/mcp/servers", operation_id="get_mcp_servers")
async def get_mcp_servers():
    """
    Describe the MCP server(s) exposed by this backend.

    All fields are introspected from the live MCPServer instance in
    mcp_tools.py — names, descriptions and tools are the real ones an
    MCP client would discover via `initialize` / `tools/list`.
    """
    tools = await mcp_server.list_tools()

    server = {
        "name": mcp_server.name,
        "description": mcp_server.description,
        "instructions": mcp_server.instructions,
        "transport": "streamable-http",
        "endpoint_path": "/mcp",
        "tools_count": len(tools),
        "tools": [
            {
                "name": tool.name,
                "description": (tool.description or "").strip(),
                "param_count": len((tool.input_schema or {}).get("properties", {})),
                "required_params": (tool.input_schema or {}).get("required", []),
            }
            for tool in tools
        ],
    }

    return {
        "servers": [server],
    }


# ======================================================================
# Helpers
# ======================================================================


def _parse_datetime(
    value,
) -> datetime | None:
    """
    Convert supported datetime input into a datetime object.

    FastAPI/Pydantic will eventually handle this automatically once
    request schemas are introduced, but the API currently accepts
    raw dictionaries.
    """

    if value is None:
        return None

    if isinstance(value, datetime):
        return value

    if isinstance(value, str):
        try:
            return datetime.fromisoformat(
                value.replace(
                    "Z",
                    "+00:00",
                )
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Invalid datetime value for "
                    "'posted_at'. Expected ISO-8601 format."
                ),
            ) from exc

    raise HTTPException(
        status_code=422,
        detail=(
            "Invalid datetime value for "
            "'posted_at'. Expected ISO-8601 string."
        ),
    )
