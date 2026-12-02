"""
JD-analysis MCP tools: the batch contract for any LLM client.

Registered onto the shared MCPServer instance in mcp_tools.py.
"""

from job_intelligence.contracts.contract import format_analysis_input_for_llm
from job_intelligence.storage.service import JobIntelligenceService


def register(mcp, get_db) -> None:
    """
    Add the JD-analysis tools to the MCP server.

    `get_db` is the shared tool-session factory that asserts the
    request carries an authenticated MCP principal (auth.mcp_context)
    before opening a DB session — the single per-tool guard.
    """

    @mcp.tool()
    def get_pending_job_analysis(
        limit: int | None = None,
    ) -> dict:
        """
        Retrieve jobs that need JD analysis.

        Returns a batch of jobs with the data required by the LLM
        (job_id, title, company, cleaned description, and useful
        metadata). The returned jobs are marked PROCESSING.

        A single job is simply a batch of one; the same contract covers
        batch-of-1 through batch-of-N. LLM-agnostic: any LLM capable of
        returning the documented structured JSON can process the batch,
        then submit results via submit_job_analysis.
        """
        db = get_db()

        try:
            service = JobIntelligenceService(db)

            if limit is not None:
                limit = max(
                    min(limit, service.analysis_batch_size),
                    1,
                )

            jobs = service.get_pending_analysis(limit)

            return {
                "batch_size": len(jobs),
                "jobs": [
                    format_analysis_input_for_llm(job)
                    for job in jobs
                ],
                "expected_output_contract": (
                    "Submit results via submit_job_analysis using a payload "
                    "like {'results': [{'job_id': <int>, 'category': str, "
                    "'role': str, 'seniority': str, 'employment_type': str, "
                    "'work_mode': str, 'location': {'city', 'state', "
                    "'country'}, 'education': {'level', 'degree', 'field', "
                    "'requirement'}, 'experience': {'min_years', "
                    "'max_years', 'requirement', 'raw_text'}, 'skills': "
                    "[{'name', 'category'}], 'tags': [str]}]}. Every "
                    "result must carry its job_id."
                ),
            }

        finally:
            db.close()

    @mcp.tool()
    def submit_job_analysis(
        results: dict | list,
    ) -> dict:
        """
        Submit structured JD analysis results (validated LLM output).

        Accepts {"results": [...]}, a bare list, or a single result
        object. Each result must contain the job_id it belongs to.
        Invalid results are rejected with an explicit error; valid
        results are persisted and marked COMPLETED.
        """
        db = get_db()

        try:
            service = JobIntelligenceService(db)

            return service.submit_analysis(results)

        finally:
            db.close()

    @mcp.tool()
    def get_job_analysis_status(
        job_id: int,
    ) -> dict:
        """
        Get the JD analysis status for one job
        (PENDING / PROCESSING / COMPLETED / FAILED).
        """
        db = get_db()

        try:
            service = JobIntelligenceService(db)

            return service.get_analysis_status(job_id)

        finally:
            db.close()
