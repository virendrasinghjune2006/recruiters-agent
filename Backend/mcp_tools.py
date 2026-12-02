"""
MCP tool layer (core): job-catalog tools + module tool registration.

The MCPServer lives here so REST and MCP are served by ONE uvicorn
process (mounted into app.py at POST/GET/DELETE /mcp). Tools owned by
a module are defined in that module — Scraper/mcp.py and
job_intelligence/mcp.py register themselves onto this instance at
import time; this file keeps only the core job-catalog tools.

Note: this file was named `mcp.py` in an earlier layout. It was
renamed because a top-level `mcp.py` inside Backend/ shadowed the
`mcp` SDK package whenever Backend/ was the working directory, which
crashed every uvicorn start (`from mcp.server import MCPServer` →
"'mcp' is not a package"). Both modules now import cleanly under the
documented command `python -m uvicorn app:app` run from Backend/.
"""

from sqlalchemy.orm import Session

from mcp.server import MCPServer

from core.models import Job
from core.service import JobService, job_to_dict
from shared.db import SessionLocal


mcp = MCPServer(
    "Job Scraper",
    description=(
        "Exposes the JobLens job-intelligence database over the "
        "Model Context Protocol: job discovery, application status, "
        "statistics, scraper runs, and JD analysis batching."
    ),
    instructions=(
        "Use list_jobs or search_jobs to explore stored jobs, get_job "
        "for full detail, and mark_job_applied / mark_job_walkin / "
        "mark_job_not_interested to record application status. To "
        "extract a job's JD: get the job url, visit the page, parse "
        "the JD, then submit it with update_job_jd (structured fields "
        "per the analysis schema are optional but encouraged; the job "
        "is then queued for JD analysis). get_pending_job_analysis "
        "returns a batch of jobs that need JD analysis (they are "
        "marked PROCESSING) alongside the expected structured output "
        "contract; submit the validated results with "
        "submit_job_analysis and check progress with "
        "get_job_analysis_status. start_job_scraper performs one "
        "Gmail scraping run and may take minutes."
    ),
)


# ======================================================================
# Helpers
# ======================================================================


def _get_db() -> Session:
    """
    Open a DB session for a tool call AND assert the request context
    carries an authenticated MCP principal.

    Every tool — core and module-registered alike — calls _get_db, so
    this is the single defense-in-depth choke point (per-tool scope
    check, plan §6): even if the MCP HTTP layer were to change shape,
    no tool runs unauthenticated.
    """
    from auth.mcp_context import require_mcp_principal

    require_mcp_principal()  # raises MCPPincipalError unauthenticated
    return SessionLocal()


# ======================================================================
# Job discovery
# ======================================================================


@mcp.tool()
def list_jobs(
    search: str | None = None,
    source: str | None = None,
    company: str | None = None,
    location: str | None = None,
    is_applied: bool | None = None,
    is_walkin: bool | None = None,
    has_jd: bool | None = None,
    is_not_interested: bool | None = None,
    application_source: str | None = None,
    category: str | None = None,
    employment_type: str | None = None,
    work_mode: str | None = None,
    seniority: str | None = None,
    analysis_status: str | None = None,
    skill: str | None = None,
    tag: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """
    List jobs currently stored in the database.

    Supports text search, source, company, location,
    application status, walk-in status, pagination, and
    Job Intelligence structured filters (category,
    employment_type, work_mode, seniority, analysis_status,
    skill, tag) plus lifecycle filters (has_jd,
    is_not_interested, application_source). Jobs are returned
    unfiltered by age; use the active window in the app for that.
    """
    db = _get_db()

    try:
        service = JobService(db)

        jobs, total = service.get_jobs(
            search=search,
            source=source,
            company=company,
            location=location,
            is_applied=is_applied,
            is_walkin=is_walkin,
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

    finally:
        db.close()


@mcp.tool()
def search_jobs(
    query: str,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """
    Search stored jobs by title, company, location,
    description, or source.
    """
    db = _get_db()

    try:
        service = JobService(db)

        jobs, total = service.search_jobs(
            query,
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

    finally:
        db.close()


@mcp.tool()
def get_job(
    job_id: int,
) -> dict:
    """
    Get complete information about a single job.
    """
    db = _get_db()

    try:
        service = JobService(db)

        job = service.get_job(job_id)

        if not job:
            return {
                "found": False,
                "job": None,
            }

        return {
            "found": True,
            "job": job_to_dict(job),
        }

    finally:
        db.close()


# ======================================================================
# Job status
# ======================================================================


@mcp.tool()
def mark_job_applied(
    job_id: int,
    applied: bool = True,
) -> dict:
    """
    Mark a job as applied or unapplied.
    """
    db = _get_db()

    try:
        service = JobService(db)

        job = service.mark_applied(
            job_id,
            applied,
        )

        if not job:
            return {
                "success": False,
                "error": "Job not found.",
            }

        return {
            "success": True,
            "job": job_to_dict(job),
        }

    finally:
        db.close()


@mcp.tool()
def mark_job_walkin(
    job_id: int,
    walkin: bool = True,
) -> dict:
    """
    Mark a job as a walk-in opportunity
    or remove the walk-in flag.
    """
    db = _get_db()

    try:
        service = JobService(db)

        job = service.mark_walkin(
            job_id,
            walkin,
        )

        if not job:
            return {
                "success": False,
                "error": "Job not found.",
            }

        return {
            "success": True,
            "job": job_to_dict(job),
        }

    finally:
        db.close()


@mcp.tool()
def mark_job_not_interested(
    job_id: int,
    not_interested: bool = True,
) -> dict:
    """
    Mark or clear a job's not-interested flag
    (third status beside applied / walk-in).
    """
    db = _get_db()

    try:
        service = JobService(db)

        job = service.mark_not_interested(
            job_id,
            not_interested,
        )

        if not job:
            return {
                "success": False,
                "error": "Job not found.",
            }

        return {
            "success": True,
            "job": job_to_dict(job),
        }

    finally:
        db.close()


# ----------------------------------------------------------------------
# JD extraction (the agent's page-visit pipeline)
# ----------------------------------------------------------------------
# The agent visits the job URL in its own browser, parses the page,
# extracts the fields per the intelligence schema, and submits them
# with update_job_jd — one call, schema-validated.


@mcp.tool()
def update_job_jd(
    job_id: int,
    raw_html: str,
    jd_page_url: str | None = None,
    structured: dict | None = None,
    is_applied: bool | None = None,
    application_source: str | None = None,
    is_walkin: bool | None = None,
    is_not_interested: bool | None = None,
) -> dict:
    """
    Submit an extracted JD for one job (agent pipeline).

    Visit the job's URL, extract the JD and the structured fields, and
    call this tool once with:
      raw_html       - raw JD text or HTML from the page (required)
      jd_page_url    - the page the JD was actually taken from
      structured     - optional intelligence fields, same schema as the
                       submit_job_analysis result contract:
                       {category, role, seniority, employment_type,
                       work_mode, location{city,state,country},
                       education{level,degree,field,requirement},
                       experience{min_years,max_years,requirement,raw_text},
                       skills[{name,category}], tags[str]}
      is_applied / application_source ("user"|"agent") / is_walkin /
      is_not_interested - optional status updates

    The JD is stored, jd_fetch_status becomes COMPLETED, and the job is
    queued for JD analysis (analysis stays PENDING).
    """
    db = _get_db()

    try:
        service = JobService(db)

        job, errors = service.record_jd(
            job_id,
            raw_html,
            jd_page_url=jd_page_url,
            structured=structured,
        )

        if job is None:
            return {
                "success": False,
                "error": "Job not found.",
            }

        # Optional status updates ride along in the same call.
        if is_applied is not None or application_source:
            job = (
                service.mark_applied(
                    job_id,
                    bool(is_applied) if is_applied is not None else (
                        job.is_applied or bool(application_source)
                    ),
                    application_source=application_source,
                )
                or job
            )

        if is_walkin is not None:
            job = service.mark_walkin(job_id, is_walkin) or job

        if is_not_interested is not None:
            job = (
                service.mark_not_interested(job_id, is_not_interested)
                or job
            )

        return {
            "success": True,
            "errors": errors,
            "job": job_to_dict(job),
        }

    finally:
        db.close()


# ----------------------------------------------------------------------
# Job intake (Telegram links, LinkedIn-post monitor, manual additions)
# ----------------------------------------------------------------------
# The apply agent and its Telegram bridge NEVER get a DB connection string;
# they register new links through this tool. It mirrors the REST POST /jobs
# contract: unknown payload fields are simply ignored, and the service layer
# decides de-duplication (merge vs. create).


@mcp.tool()
def add_job(
    title: str,
    url: str = "",
    company: str = "",
    location: str = "",
    experience: str = "",
    salary: str = "",
    description: str = "",
    source: str = "telegram",
    external_job_id: str | None = None,
    is_walkin: bool = False,
) -> dict:
    """
    Register a new job link in the catalogue (intake from the apply agent,
    the Telegram bridge, or the LinkedIn post monitor). Duplicate links are
    merged into the existing job instead of creating a new row.
    """
    db = _get_db()

    try:
        job = Job(
            title=title,
            company=company or None,
            location=location or None,
            experience=experience or None,
            salary=salary or None,
            description=description or None,
            url=url or "",
            source=source or "telegram",
            external_job_id=external_job_id,
            is_walkin=is_walkin,
        )

        service = JobService(db)
        saved_job, is_new = service.create_job(job)

        return {
            "success": True,
            "created": is_new,
            "job_id": saved_job.id,
        }

    finally:
        db.close()


# ======================================================================
# Statistics
# ======================================================================


@mcp.tool()
def get_job_statistics() -> dict:
    """
    Return overall statistics for stored jobs.
    """
    db = _get_db()

    try:
        service = JobService(db)
        return service.get_statistics()

    finally:
        db.close()


# ======================================================================
# Module tool registration
# ======================================================================
# Scraper and JD-analyzer tools live with their modules; importing their
# registration functions here is the wiring only. Order never matters
# for MCP tool discovery.

from Scraper.mcp import register as register_scraper_tools  # noqa: E402
from job_intelligence.mcp import register as register_analysis_tools  # noqa: E402

register_scraper_tools(mcp, _get_db)
register_analysis_tools(mcp, _get_db)


# ======================================================================
# Entry point
# ======================================================================


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8000,
    )
