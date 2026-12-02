"""Unified JD analysis coordinator.

Job URLs are discovered by the mail scraper and stored in ``jobs``. This
coordinator hands those records to the fetch/parse/structure pipeline; it
does not scrape mail or maintain a second LLM analysis implementation.
"""

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from core.models import Job
from shared.config import Config

from .pipeline import JobDescriptionPipeline
from .storage.service import JobIntelligenceService


class _ProviderAdapter:
    """Bridge the legacy provider interface to the pipeline JSON client."""

    def __init__(self, provider):
        self.provider = provider

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        method = getattr(self.provider, "analyze_json_batch", None)
        if method is None:
            method = self.provider.analyze_batch
        return method(system_prompt, user_prompt)


class JdAnalyzer:
    """Select pending jobs and run the unified URL-to-database pipeline."""

    def __init__(
        self,
        db: Session,
        provider=None,
        run_id: int | None = None,
        *,
        fetcher=None,
        registry=None,
        html_dir=None,
        parser_dir=None,
        rate_limiter=None,
        sleeper=None,
    ):
        # `provider` fits the LLM client seam of JobDescriptionPipeline
        # (an analyze_batch/analyze_json_batch side adapts via
        # _ProviderAdapter). The remaining keyword arguments pass
        # straight through to JobDescriptionPipeline so tests (and a
        # future worker host) can substitute the Chrome fetch stage
        # without browser access; production defaults are unchanged.
        self.db = db
        self.provider = provider
        self.run_id = run_id
        self._pipeline_kwargs = {}
        if fetcher is not None:
            self._pipeline_kwargs["fetcher"] = fetcher
        if registry is not None:
            self._pipeline_kwargs["registry"] = registry
        if html_dir is not None:
            self._pipeline_kwargs["html_dir"] = html_dir
        if parser_dir is not None:
            self._pipeline_kwargs["parser_dir"] = parser_dir
        if rate_limiter is not None:
            self._pipeline_kwargs["rate_limiter"] = rate_limiter
        if sleeper is not None:
            self._pipeline_kwargs["sleeper"] = sleeper

    def process_pending(
        self,
        progress_cb=None,
        discovered_from=None,
        discovered_to=None,
    ) -> dict:
        service = JobIntelligenceService(self.db)
        batch_size = max(min(service.analysis_batch_size, Config.JD_ANALYSIS_BATCH_SIZE), 1)
        retries = service.analysis_retries
        client = _ProviderAdapter(self.provider) if self.provider else None
        pipeline = JobDescriptionPipeline(self.db, client=client, **self._pipeline_kwargs)
        excluded: set[int] = set()
        stats = {
            "selected": 0,
            "no_jd": 0,
            "analyzed": 0,
            "failed": 0,
            "batches": 0,
        }

        while True:
            conditions = [
                or_(
                    Job.analysis_status.in_(("pending", "processing")),
                    and_(
                        Job.analysis_status == "failed",
                        Job.analysis_attempts < retries,
                    ),
                )
            ]
            if excluded:
                conditions.append(Job.id.notin_(excluded))
            if discovered_from is not None:
                conditions.append(Job.discovered_at >= discovered_from)
            if discovered_to is not None:
                conditions.append(Job.discovered_at < discovered_to)

            jobs = list(
                self.db.scalars(
                    select(Job)
                    .where(*conditions)
                    .order_by(Job.discovered_at.desc(), Job.id.desc())
                    .limit(batch_size)
                ).all()
            )
            if not jobs:
                break

            job_ids = [job.id for job in jobs]
            excluded.update(job_ids)
            stats["selected"] += len(job_ids)
            stats["batches"] += 1
            for job in jobs:
                job.analysis_status = "processing"
            self.db.commit()

            pipeline.process_jobs(job_ids)
            for job_id in job_ids:
                job = self.db.get(Job, job_id)
                if not job:
                    continue
                if job.analysis_status == "completed":
                    stats["analyzed"] += 1
                else:
                    if job.analysis_status == "processing":
                        metadata = pipeline._meta(job_id) or {}
                        service.record_analysis_failure(
                            job_id,
                            metadata.get("error_message") or "JD processing failed.",
                        )
                    stats["failed"] += 1

            if progress_cb:
                progress_cb(dict(stats))

        return stats
