"""
JD Analyzer (Agent) service: analysis lifecycle, validation, and
persistence of structured LLM analysis results, plus the analyzer
dashboard aggregates.

LLM-agnostic: this service never calls an LLM. It defines what the
LLM receives, what it must return, how output is validated, and how
validated data is persisted.
"""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from core.models import Job, Skill, Tag
from core.models import skill_key
from agent_models import AnalyzerRun
from auth.preferences import effective_runtime_prefs
from shared.models import LogEntry
from job_intelligence.contracts.contract import (
    ANALYSIS_VERSION,
    validate_analysis_payload,
)


class JobIntelligenceService:
    """
    Job Intelligence operations.
    """

    def __init__(self, db: Session):
        self.db = db

        # Runtime settings (Settings UI → user row) with env fallback
        # baked into the preference contract's defaults.
        prefs = effective_runtime_prefs(db)
        self.analysis_retries = prefs["jd_analysis_retries"]
        self.analysis_batch_size = prefs["jd_analysis_batch_size"]

    # ------------------------------------------------------------------
    # Pending analysis retrieval (batch contract)
    # ------------------------------------------------------------------
    def get_pending_analysis(
        self,
        limit: int | None = None,
        exclude_ids: list[int] | None = None,
        discovered_from: datetime | None = None,
        discovered_to: datetime | None = None,
    ) -> list[Job]:
        """
        Return jobs that need JD analysis, marking them PROCESSING.

        `exclude_ids` is unused by the MCP batch contract; the JD
        Analyzer passes job ids it already failed during the CURRENT
        run so retries happen across runs, never burning every
        attempt within one run.

        `discovered_from` / `discovered_to` optionally scope selection
        to a `discovered_at` window (half-open: [from, to)). Both must
        be timezone-aware datetimes; the caller resolves calendar
        dates into these boundaries.

        Included states:
        - pending:        fresh / retryable jobs
        - processing:     previously claimed but not completed
                          (reclaimed idempotently)
        - failed:         failed, while retries remain configured

        Ordering: latest DISCOVERED jobs first (discovered_at DESC,
        id DESC secondary) — the analyzer processes newest
        discoveries before older backlog.

        A single job is simply a batch of one; the caller decides the
        A single job is simply a batch of one; the caller decides the
        batch size and which LLM processes them.
        """
        limit = max(
            min(
                limit or self.analysis_batch_size,
                self.analysis_batch_size,
            ),
            1,
        )

        selection = or_(
            Job.analysis_status == "pending",
            Job.analysis_status == "processing",
            (Job.analysis_status == "failed")
            & (
                Job.analysis_attempts
                < self.analysis_retries
            ),
        )

        conditions = [selection]

        if exclude_ids:
            conditions.append(Job.id.notin_(list(exclude_ids)))

        if discovered_from is not None:
            conditions.append(Job.discovered_at >= discovered_from)

        if discovered_to is not None:
            conditions.append(Job.discovered_at < discovered_to)

        statement = (
            select(Job)
            .where(and_(*conditions))
            .order_by(
                Job.discovered_at.desc(),
                Job.id.desc(),
            )
            .limit(limit)
        )

        jobs = list(self.db.scalars(statement).all())

        for job in jobs:
            job.analysis_status = "processing"

        if jobs:
            self.db.commit()

        return jobs

    # ------------------------------------------------------------------
    # Structured analysis submission
    # ------------------------------------------------------------------
    def submit_analysis(
        self,
        payload: Any,
    ) -> dict:
        """
        Validate and persist a batch of LLM analysis results.

        Payload forms accepted (batch-oriented):
            {"results": [ ... ]}
            [ ... ]
            { single result object }   # batch of one

        Every result must carry the job_id that was provided in the
        analysis input. Results are associated by job_id, never by
        array ordering.

        Returns a report:
            {
                "submitted": n,
                "succeeded": [...job_ids...],
                "failed": [{"job_id": ..., "error": ...}, ...],
            }
        """
        valid, invalid = validate_analysis_payload(payload)

        report: dict = {
            "submitted": len(valid) + len(invalid),
            "succeeded": [],
            "failed": [
                {
                    "job_id": (
                        item["original"].get("job_id")
                        if isinstance(item["original"], dict)
                        else None
                    ),
                    "error": item["error"],
                }
                for item in invalid
            ],
        }

        for result in valid:
            job_id = result["job_id"]

            try:
                self._persist_analysis(result)
                report["succeeded"].append(job_id)

            except Exception as exc:  # noqa: BLE001
                self.db.rollback()

                self.record_analysis_failure(
                    job_id,
                    f"Persistence failed: {exc}",
                )

                report["failed"].append(
                    {
                        "job_id": job_id,
                        "error": str(exc),
                    }
                )

        return report

    def _persist_analysis(
        self,
        result: dict,
    ) -> None:
        """
        Apply one validated analysis result to its job, replacing any
        previous structured analysis (idempotent).
        """
        job = self.db.get(Job, result["job_id"])

        if not job:
            raise ValueError(
                f"Unknown job_id: {result['job_id']}"
            )

        self.apply_structured_fields(job, result)

        # --------------------------------------------------------------
        # Analysis state
        # --------------------------------------------------------------
        job.analysis_status = "completed"
        job.analysis_version = ANALYSIS_VERSION
        job.analysis_error = None
        job.analyzed_at = result["analyzed_at"]

        self.db.commit()

    def apply_structured_fields(
        self,
        job: Job,
        result: dict,
    ) -> None:
        """
        Apply a validated analysis result's structured metadata to a
        job WITHOUT touching its analysis lifecycle (idempotent).

        Shared by submit_analysis (analyzer flow) and the MCP agent's
        JD-extraction flow (update_job_jd).
        """
        # --------------------------------------------------------------
        # Structured metadata
        # --------------------------------------------------------------
        job.category = result["category"] or job.category
        job.role = result["role"] or job.role
        job.seniority = result["seniority"] or job.seniority
        job.employment_type = (
            result["employment_type"] or job.employment_type
        )
        job.work_mode = result["work_mode"] or job.work_mode

        location = result["location"] or {}

        job.city = location.get("city") or job.city
        job.state = location.get("state") or job.state
        job.country = location.get("country") or job.country

        education = result["education"] or {}

        job.education_level = (
            education.get("level") or job.education_level
        )
        job.degree = education.get("degree") or job.degree
        job.education_field = (
            education.get("field") or job.education_field
        )
        job.education_requirement = (
            education.get("requirement") or job.education_requirement
        )

        experience = result["experience"] or {}

        job.experience_min_years = (
            experience.get("min_years")
            if experience.get("min_years") is not None
            else job.experience_min_years
        )

        job.experience_max_years = (
            experience.get("max_years")
            if experience.get("max_years") is not None
            else job.experience_max_years
        )

        if experience.get("raw_text") and not job.experience:
            # Preserve the original requirement text alongside the
            # structured interpretation.
            job.experience = experience["raw_text"]

        job.experience_requirement = (
            experience.get("requirement") or job.experience_requirement
        )

        # --------------------------------------------------------------
        # Skills / tags (replace previous links - idempotent)
        # --------------------------------------------------------------
        skill_objects = [
            self._get_or_create_skill(
                name=skill["name"],
                category=skill["category"],
            )
            for skill in result["skills"]
        ]

        tag_objects = [
            self._get_or_create_tag(name)
            for name in result["tags"]
        ]

        job.skills = skill_objects
        job.tags = tag_objects

    # ------------------------------------------------------------------
    # Skills / tags normalization
    # ------------------------------------------------------------------
    def _get_or_create_skill(
        self,
        name: str,
        category: str | None = None,
    ) -> Skill:
        """
        Find a skill by canonical key or create it.

        Existing display names are preserved; newly created skills use
        the LLM-provided name (already alias-normalized by validation).
        """
        key = skill_key(name)

        skill = self.db.scalar(
            select(Skill).where(
                Skill.canonical_key == key
            )
        )

        if skill:
            if (
                category
                and skill.category == "Other"
            ):
                skill.category = category

            return skill

        skill = Skill(
            canonical_name=name,
            canonical_key=key,
            category=category or "Other",
        )

        self.db.add(skill)
        self.db.flush()

        return skill

    def _get_or_create_tag(
        self,
        name: str,
    ) -> Tag:
        """
        Find a tag by normalized key or create it.

        Alias normalization (GenAI / Generative AI / Gen AI) happens in
        validation before this is reached, preventing most duplicates.
        """
        key = skill_key(name)

        tag = self.db.scalar(
            select(Tag).where(Tag.tag_key == key)
        )

        if tag:
            return tag

        tag = Tag(
            name=name,
            tag_key=key,
        )

        self.db.add(tag)
        self.db.flush()

        return tag

    # ------------------------------------------------------------------
    # Analysis state management
    # ------------------------------------------------------------------
    def get_analysis_status(
        self,
        job_id: int,
    ) -> dict:
        job = self.get_job(job_id)

        if not job:
            return {
                "found": False,
                "job_id": job_id,
                "analysis_status": None,
            }

        return {
            "found": True,
            "job_id": job.id,
            "analysis_status": job.analysis_status,
            "analysis_version": job.analysis_version,
            "analysis_attempts": job.analysis_attempts,
            "analysis_error": job.analysis_error,
            "analyzed_at": (
                job.analyzed_at.isoformat()
                if job.analyzed_at
                else None
            ),
            "has_description": bool(job.description),
            "jd_fetch_status": job.jd_fetch_status,
        }

    def get_job(self, job_id: int) -> Job | None:
        return self.db.get(Job, job_id)

    def record_analysis_failure(
        self,
        job_id: int,
        error: str,
    ) -> Job | None:
        """
        Record an analysis failure for a job.

        Increments the attempt counter and returns the job to PENDING
        while retries remain; otherwise marks it FAILED so it stays
        identifiable and retriable later.
        """
        job = self.get_job(job_id)

        if not job:
            return None

        job.analysis_attempts += 1
        job.analysis_error = error[:2000]

        if job.analysis_attempts >= self.analysis_retries:
            job.analysis_status = "failed"
        else:
            job.analysis_status = "pending"

        self.db.commit()
        self.db.refresh(job)

        return job

    def reset_analysis(
        self,
        job_id: int,
    ) -> Job | None:
        """
        Return a job to PENDING analysis (e.g. for schema-version
        upgrades or manual retries).
        """
        job = self.get_job(job_id)

        if not job:
            return None

        job.analysis_status = "pending"
        job.analysis_error = None

        self.db.commit()
        self.db.refresh(job)

        return job

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------
    def get_analysis_statistics(self) -> dict:
        statement = select(
            Job.analysis_status,
            func.count(),
        ).group_by(
            Job.analysis_status,
        )

        counts = {
            status: count
            for status, count in self.db.execute(
                statement
            ).all()
        }

        return {
            "pending": counts.get("pending", 0),
            "processing": counts.get("processing", 0),
            "completed": counts.get("completed", 0),
            "failed": counts.get("failed", 0),
            "no_jd": counts.get("no_jd", 0),
            "analysis_retries_configured": (
                self.analysis_retries
            ),
            "analysis_version": ANALYSIS_VERSION,
        }


# ======================================================================
# JD Analyzer dashboard analytics (aggregate-only; no row serialization)
# ======================================================================

# A stored description shorter than this is considered a "partial" JD
# rather than a full one (JD availability summary).
JD_FULL_MIN_CHARS = 200
TIMELINE_DAYS = 14


def _day_bucket(expression):
    """Calendar-day bucket for a tz-aware timestamp expression."""
    return func.date(expression)


def _start_of_today() -> datetime:
    return datetime.combine(datetime.now().date(), datetime.min.time()).astimezone()


def analysis_dashboard(db: Session) -> dict:
    """
    One aggregate payload for GET /analysis/dashboard.

    Sources:
        jobs        — analysis_status counts + JD availability
                      (+analyzed-today/recent counters)
        analyzer_runs — run counters, rates and durations
        categories  — Job.category distribution (analyzed jobs)
        platforms   — Job.source distribution
        timeline    — last N days: discovered / analyzed / backend errors
    """
    now = datetime.now().astimezone()
    today_start = _start_of_today()
    week_start = today_start - timedelta(days=6)
    timeline_start = today_start - timedelta(days=TIMELINE_DAYS - 1)

    # ------------------------------------------------------------------
    # jobs
    # ------------------------------------------------------------------
    total_jobs = db.scalar(select(func.count(Job.id))) or 0

    status_counts = dict(
        db.execute(
            select(Job.analysis_status, func.count())
            .group_by(Job.analysis_status)
        ).all()
    )

    analyzed_today = db.scalar(
        select(func.count(Job.id)).where(
            Job.analysis_status == "completed",
            Job.analyzed_at >= today_start,
        )
    ) or 0

    analyzed_week = db.scalar(
        select(func.count(Job.id)).where(
            Job.analysis_status == "completed",
            Job.analyzed_at >= week_start,
        )
    ) or 0

    description_len = func.coalesce(
        func.length(func.btrim(Job.description)), 0
    )

    jd_with = db.scalar(
        select(func.count(Job.id)).where(description_len >= JD_FULL_MIN_CHARS)
    ) or 0
    jd_partial = db.scalar(
        select(func.count(Job.id)).where(
            description_len > 0, description_len < JD_FULL_MIN_CHARS
        )
    ) or 0
    jd_without = total_jobs - jd_with - jd_partial

    # Per-platform JD availability (every source actually present).
    availability_rows = db.execute(
        select(
            Job.source,
            func.count(),
            func.sum(
                case(
                    (description_len >= JD_FULL_MIN_CHARS, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    ((description_len > 0) & (description_len < JD_FULL_MIN_CHARS), 1),
                    else_=0,
                )
            ),
        )
        .group_by(Job.source)
        .order_by(func.count().desc())
    ).all()

    # ------------------------------------------------------------------
    # categories / platforms (actual values, no hardcoded lists)
    # ------------------------------------------------------------------
    category_rows = db.execute(
        select(Job.category, func.count())
        .where(Job.category.isnot(None))
        .group_by(Job.category)
        .order_by(func.count().desc())
    ).all()

    platform_rows = db.execute(
        select(Job.source, func.count())
        .group_by(Job.source)
        .order_by(func.count().desc())
    ).all()

    # ------------------------------------------------------------------
    # timeline (discovered / analyzed / error events)
    # ------------------------------------------------------------------
    discovered_rows = db.execute(
        select(
            _day_bucket(Job.discovered_at), func.count()
        )
        .where(Job.discovered_at >= timeline_start)
        .group_by(_day_bucket(Job.discovered_at))
    ).all()

    analyzed_rows = db.execute(
        select(
            _day_bucket(Job.analyzed_at), func.count()
        )
        .where(
            Job.analyzed_at.isnot(None),
            Job.analyzed_at >= timeline_start,
        )
        .group_by(_day_bucket(Job.analyzed_at))
    ).all()

    error_rows = db.execute(
        select(
            _day_bucket(LogEntry.created_at), func.count()
        )
        .where(
            LogEntry.kind == "error",
            LogEntry.created_at >= timeline_start,
        )
        .group_by(_day_bucket(LogEntry.created_at))
    ).all()

    discovered_by_day = {str(day): n for day, n in discovered_rows}
    analyzed_by_day = {str(day): n for day, n in analyzed_rows}
    errors_by_day = {str(day): n for day, n in error_rows}

    timeline = []
    for offset in range(TIMELINE_DAYS):
        # Past 14 days, oldest → today: TIMELINE_DAYS-1 days ago … today.
        day = (
            today_start
            - timedelta(days=TIMELINE_DAYS - 1 - offset)
        ).date()
        key = str(day)
        timeline.append(
            {
                "date": key,
                "discovered": discovered_by_day.get(key, 0),
                "analyzed": analyzed_by_day.get(key, 0),
                "errors": errors_by_day.get(key, 0),
            }
        )

    # ------------------------------------------------------------------
    # analyzer runs
    # ------------------------------------------------------------------
    runs_summary = db.execute(
        select(
            func.count(AnalyzerRun.id),
            func.coalesce(func.sum(AnalyzerRun.jobs_selected), 0),
            func.coalesce(func.sum(AnalyzerRun.jobs_analyzed), 0),
            func.coalesce(func.sum(AnalyzerRun.jobs_failed), 0),
            func.coalesce(func.sum(AnalyzerRun.jobs_no_jd), 0),
            func.coalesce(func.sum(AnalyzerRun.batches_processed), 0),
        )
    ).one()

    latest_run = db.scalars(
        select(AnalyzerRun).order_by(
            AnalyzerRun.started_at.desc(), AnalyzerRun.id.desc()
        ).limit(1)
    ).first()

    durations = [
        (r.finished_at - r.started_at).total_seconds()
        for r in db.scalars(
            select(AnalyzerRun).where(
                AnalyzerRun.status == "completed",
                AnalyzerRun.finished_at.isnot(None),
            )
        ).all()
    ]

    analyzed_total, failed_total = runs_summary[2], runs_summary[3]
    success_rate = (
        round(analyzed_total / (analyzed_total + failed_total), 4)
        if (analyzed_total + failed_total) > 0
        else None
    )

    avg_batch = (
        round(runs_summary[1] / runs_summary[5], 1)
        if runs_summary[5] > 0
        else None
    )

    def _run_view(run: AnalyzerRun | None) -> dict | None:
        if run is None:
            return None
        from job_intelligence.workers.worker import run_status

        return run_status(run)

    return {
        "generated_at": now.isoformat(),
        "jobs": {
            "total": total_jobs,
            "pending": status_counts.get("pending", 0),
            "processing": status_counts.get("processing", 0),
            "completed": status_counts.get("completed", 0),
            "failed": status_counts.get("failed", 0),
            "no_jd": status_counts.get("no_jd", 0),
            "analyzed_today": analyzed_today,
            "analyzed_last_7_days": analyzed_week,
        },
        "jd_availability": {
            "with_jd": jd_with,
            "partial_jd": jd_partial,
            "without_jd": jd_without,
            "full_min_chars": JD_FULL_MIN_CHARS,
            "by_platform": [
                {
                    "source": source,
                    "total": total,
                    "with_jd": with_jd or 0,
                    "partial_jd": partial or 0,
                    "without_jd": total - (with_jd or 0) - (partial or 0),
                }
                for source, total, with_jd, partial in availability_rows
            ],
        },
        "categories": [
            {"category": category, "count": count}
            for category, count in category_rows
        ],
        "platforms": [
            {"source": source, "count": count}
            for source, count in platform_rows
        ],
        "timeline": timeline,
        "runs": {
            "latest": _run_view(latest_run),
            "total_runs": runs_summary[0],
            "jobs_selected_total": runs_summary[1],
            "jobs_analyzed_total": analyzed_total,
            "jobs_failed_total": failed_total,
            "jobs_no_jd_total": runs_summary[4],
            "batches_processed_total": runs_summary[5],
            "avg_jobs_per_run": (
                round(runs_summary[1] / runs_summary[0], 1)
                if runs_summary[0] > 0
                else None
            ),
            "avg_batch_size": avg_batch,
            "avg_duration_seconds": (
                round(sum(durations) / len(durations), 1) if durations else None
            ),
            "success_rate": success_rate,
            "failure_rate": (
                round(1 - success_rate, 4) if success_rate is not None else None
            ),
        },
    }
