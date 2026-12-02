"""
Scraper MCP tools: scraping runs and worker-run history.

Registered onto the shared MCPServer instance in mcp_tools.py; this
module never calls the LLM or touches other domains' tables.
"""

from sqlalchemy.orm import Session

from Scraper import service as scraper_service


def register(mcp, get_db) -> None:
    """
    Add the scraper tools to the MCP server.

    `get_db` is the shared tool-session factory that asserts the
    request carries an authenticated MCP principal (auth.mcp_context)
    before opening a DB session — the single per-tool guard.
    """

    @mcp.tool()
    def start_job_scraper() -> dict:
        """
        Start one Gmail job-scraping run.

        This operation performs external email and job-page
        processing and may take significantly longer than
        normal database operations.
        """
        db: Session = get_db()

        try:
            return scraper_service.start_scrape_cycle(db)

        finally:
            db.close()

    @mcp.tool()
    def get_worker_summary() -> dict:
        """
        Return a summary of the most recent worker run.
        """
        db: Session = get_db()

        try:
            run = scraper_service.latest_worker_run(db)

            if not run:
                return {
                    "found": False,
                    "run": None,
                }

            return {
                "found": True,
                "run": scraper_service.worker_run_to_dict(run),
            }

        finally:
            db.close()

    @mcp.tool()
    def get_worker_runs(
        limit: int = 10,
    ) -> dict:
        """
        Return recent scraper execution history.
        """
        db: Session = get_db()

        try:
            runs = scraper_service.list_worker_runs(db, limit)

            return {
                "items": [
                    scraper_service.worker_run_to_dict(run)
                    for run in runs
                ],
            }

        finally:
            db.close()
