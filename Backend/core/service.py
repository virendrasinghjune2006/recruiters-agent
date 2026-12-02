"""
Core jobs service: business and data-access operations for the job
catalog.

Module-owned services live beside their module:
    Scraper/service.py              — scrape-run lifecycle, worker runs
    job_intelligence/service.py — job intelligence lifecycle + dashboard
"""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from core.models import Job, Skill, Tag
from core.models import skill_key


# A stored description at or above this length counts as "has JD" for
# the has_jd banner/filter (mirrors the analyzer's full-JD threshold).
JD_HAS_MIN_CHARS = 200


class JobService:
    """
    Business and data-access operations for jobs.

    FastAPI, MCP, and the workers should use this service instead of
    interacting with SQLAlchemy models directly.
    """

    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------
    def create_job(self, job: Job) -> tuple[Job, bool]:
        """
        Create a job if it does not already exist.

        Returns:
            (job, True)  -> new job created
            (job, False) -> existing job found and enriched
        """

        # ---- default column values (Phase 2) ----
        if not job.job_type:
            job.job_type = "listing"
        if not job.contact_email:
            job.contact_email = None
        if not job.contact_phone:
            job.contact_phone = None
        if not job.contact_extra:
            job.contact_extra = None
        if not job.post_urn:
            job.post_urn = None
        if not job.raw_source:
            job.raw_source = None

        existing = self._find_duplicate(job)

        if existing:
            self._merge_job_data(existing, job)
            self.db.commit()
            self.db.refresh(existing)

            return existing, False

        if not job.discovered_at:
            job.discovered_at = datetime.now().astimezone()

        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        return job, True

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------
    def get_job(self, job_id: int) -> Job | None:
        return self.db.get(Job, job_id)

    def get_jobs(
        self,
        *,
        search: str | None = None,
        source: str | None = None,
        company: str | None = None,
        location: str | None = None,
        is_applied: bool | None = None,
        is_walkin: bool | None = None,
        posted_after: datetime | None = None,
        posted_before: datetime | None = None,
        discovered_after: datetime | None = None,
        discovered_before: datetime | None = None,
        # Job Intelligence structured filters
        category: str | None = None,
        employment_type: str | None = None,
        work_mode: str | None = None,
        seniority: str | None = None,
        analysis_status: str | None = None,
        skill: str | None = None,
        tag: str | None = None,
        # Lifecycle / pipeline filters
        has_jd: bool | None = None,
        is_not_interested: bool | None = None,
        application_source: str | None = None,
        activity: str | None = None,
        active_job_days: int | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Job], int]:
        """
        Retrieve jobs with filtering and pagination.

        Lifecycle filters:
            has_jd              - description length >= JD_HAS_MIN_CHARS
            is_not_interested   - third status flag
            application_source  - "user" | "agent" (applied-by attribution)
            activity            - "active" (discovered within the active
                                  window), "stale" (older), "all"/None
                                  (no age filter)

        Returns:
            (jobs, total_count)
        """

        page = max(page, 1)
        page_size = max(min(page_size, 100), 1)

        filters = self._build_filters(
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
        )

        count_statement = (
            select(func.count())
            .select_from(Job)
            .where(*filters)
        )

        total = self.db.scalar(count_statement) or 0

        statement = (
            select(Job)
            .where(*filters)
            .order_by(
                Job.discovered_at.desc(),
                Job.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        jobs = list(self.db.scalars(statement).all())

        return jobs, total

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def search_jobs(
        self,
        query: str,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Job], int]:
        """
        Search across the main job fields.
        """

        return self.get_jobs(
            search=query,
            page=page,
            page_size=page_size,
        )

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update_job(
        self,
        job_id: int,
        **updates: Any,
    ) -> Job | None:
        """
        Update an existing job.

        Only fields that exist on the Job model are accepted.
        """

        job = self.get_job(job_id)

        if not job:
            return None

        valid_fields = {
            "title",
            "company",
            "location",
            "experience",
            "salary",
            "description",
            "url",
            "source",
            "external_job_id",
            "posted_at",
            "is_applied",
            "is_walkin",
            "is_not_interested",
            "application_source",
        }

        for field, value in updates.items():
            if field not in valid_fields:
                continue

            setattr(job, field, value)

        self.db.commit()
        self.db.refresh(job)

        return job

    def mark_applied(
        self,
        job_id: int,
        value: bool = True,
        *,
        application_source: str | None = None,
    ) -> Job | None:
        """
        Set the applied flag and, when provided, who applied
        ("user" | "agent"). Unapplying resets the attribution.
        """
        job = self.get_job(job_id)

        if not job:
            return None

        job.is_applied = value

        if value:
            if application_source in ("user", "agent"):
                job.application_source = application_source
            job.applied_at = datetime.now().astimezone()
        else:
            job.application_source = None
            job.applied_at = None

        self.db.commit()
        self.db.refresh(job)
        return job

    def mark_not_interested(
        self,
        job_id: int,
        value: bool = True,
    ) -> Job | None:
        """
        Set the not-interested flag (third status beside applied/walkin).
        """
        job = self.get_job(job_id)

        if not job:
            return None

        job.is_not_interested = value

        self.db.commit()
        self.db.refresh(job)
        return job

    def mark_walkin(
        self,
        job_id: int,
        value: bool = True,
    ) -> Job | None:
        return self.update_job(
            job_id,
            is_walkin=value,
        )

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------
    def delete_job(self, job_id: int) -> bool:
        """
        Delete a job.

        Returns:
            True  -> job deleted
            False -> job not found
        """

        job = self.get_job(job_id)

        if not job:
            return False

        self.db.delete(job)
        self.db.commit()

        return True

    # ------------------------------------------------------------------
    # Cleanup: delete stale jobs
    # ------------------------------------------------------------------
    def prune_old_jobs(self, days: int, *, keep_applied: bool = True) -> dict:
        """
        Delete jobs discovered more than `days` days ago.

        Applied jobs are kept by default (applications are records of
        history, not clutter). Returns a report dict with the removed
        count.
        """
        from auth.preferences import normalize

        days = normalize({"jobs_auto_delete_days": int(days)})[
            "jobs_auto_delete_days"
        ]  # clamps to 1..365
        cutoff = datetime.now().astimezone() - timedelta(days=days)

        query = (
            select(Job)
            .where(
                Job.discovered_at.is_not(None),
                Job.discovered_at < cutoff,
            )
            .order_by(Job.id)
        )
        if keep_applied:
            query = query.where(Job.is_applied.is_(False))

        jobs = list(self.db.scalars(query))

        for job in jobs:
            self.db.delete(job)
        self.db.commit()

        return {
            "days": days,
            "cutoff": cutoff.isoformat(),
            "deleted": len(jobs),
        }

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------
    def get_statistics(self) -> dict[str, int]:
        """
        Return basic job statistics.
        """

        total = self.db.scalar(
            select(func.count()).select_from(Job)
        ) or 0

        applied = self.db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.is_applied.is_(True))
        ) or 0

        applied_by_source = dict(
            self.db.execute(
                select(
                    Job.application_source,
                    func.count(),
                )
                .where(Job.is_applied.is_(True))
                .group_by(Job.application_source)
            ).all()
        )

        walkins = self.db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.is_walkin.is_(True))
        ) or 0

        not_interested = self.db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.is_not_interested.is_(True))
        ) or 0

        unapplied = total - applied

        return {
            "total": total,
            "applied": applied,
            "unapplied": unapplied,
            "walkins": walkins,
            "applied_by_user": applied_by_source.get("user", 0),
            "applied_by_agent": applied_by_source.get("agent", 0),
            "not_interested": not_interested,
        }

    # ------------------------------------------------------------------
    # Deduplication
    # ------------------------------------------------------------------
    def _find_duplicate(
        self,
        job: Job,
    ) -> Job | None:
        """
        Find an existing job using the same identity rules as the
        previous JSON storage implementation.

        Priority:
            1. source + external_job_id
            2. normalized URL
            3. source + title + company + location
        """

        # --------------------------------------------------------------
        # 1. Strongest identity:
        # source + external job ID
        # --------------------------------------------------------------
        if job.source and job.external_job_id:
            statement = select(Job).where(
                Job.source == job.source,
                Job.external_job_id == job.external_job_id,
            )

            existing = self.db.scalar(statement)

            if existing:
                return existing

        # --------------------------------------------------------------
        # 2. Canonical URL
        # --------------------------------------------------------------
        normalized_url = self._normalize_url(job.url)

        if normalized_url:
            statement = select(Job).where(
                func.lower(
                    func.rtrim(Job.url, "/")
                ) == normalized_url
            )

            existing = self.db.scalar(statement)

            if existing:
                return existing

        # --------------------------------------------------------------
        # 3. Fallback identity
        # --------------------------------------------------------------
        if all(
            [
                job.source,
                job.title,
                job.company,
                job.location,
            ]
        ):
            statement = select(Job).where(
                func.lower(func.trim(Job.source))
                == job.source.lower().strip(),
                func.lower(func.trim(Job.title))
                == job.title.lower().strip(),
                func.lower(func.trim(Job.company))
                == job.company.lower().strip(),
                func.lower(func.trim(Job.location))
                == job.location.lower().strip(),
            )

            existing = self.db.scalar(statement)

            if existing:
                return existing

        return None

    # ------------------------------------------------------------------
    # Data enrichment
    # ------------------------------------------------------------------
    @staticmethod
    def _merge_job_data(
        existing: Job,
        incoming: Job,
    ) -> None:
        """
        Enrich an existing job without destroying previously collected
        information.

        Existing non-empty values are preserved.
        """

        fields = [
            "title",
            "company",
            "location",
            "experience",
            "salary",
            "description",
            "external_job_id",
            "posted_at",
        ]

        for field in fields:
            incoming_value = getattr(
                incoming,
                field,
                None,
            )

            existing_value = getattr(
                existing,
                field,
                None,
            )

            if incoming_value and not existing_value:
                setattr(
                    existing,
                    field,
                    incoming_value,
                )

    # ------------------------------------------------------------------
    # Filters
    # ------------------------------------------------------------------
    def _build_filters(
        self,
        search: str | None = None,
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
    ) -> list[Any]:
        filters: list[Any] = []

        if search:
            pattern = f"%{search.strip()}%"

            filters.append(
                or_(
                    Job.title.ilike(pattern),
                    Job.company.ilike(pattern),
                    Job.location.ilike(pattern),
                    Job.description.ilike(pattern),
                    Job.source.ilike(pattern),
                    Job.role.ilike(pattern),
                )
            )

        if source:
            filters.append(
                Job.source.ilike(
                    source.strip()
                )
            )

        if company:
            filters.append(
                Job.company.ilike(
                    company.strip()
                )
            )

        if location:
            filters.append(
                Job.location.ilike(
                    location.strip()
                )
            )

        if is_applied is not None:
            filters.append(
                Job.is_applied.is_(is_applied)
            )

        if is_walkin is not None:
            filters.append(
                Job.is_walkin.is_(is_walkin)
            )

        if is_not_interested is not None:
            filters.append(
                Job.is_not_interested.is_(is_not_interested)
            )

        if application_source:
            filters.append(
                Job.application_source
                == application_source.strip().lower()
            )

        if has_jd is not None:
            long_jd = (
                Job.description.isnot(None)
                & (
                    func.length(
                        func.trim(Job.description),
                    )
                    >= JD_HAS_MIN_CHARS
                )
            )

            filters.append(
                long_jd
                if has_jd
                else or_(
                    Job.description.is_(None),
                    func.length(
                        func.trim(Job.description),
                    )
                    < JD_HAS_MIN_CHARS,
                )
            )

        # --------------------------------------------------------------
        # Active window: jobs discovered outside the window are stale.
        # --------------------------------------------------------------
        if activity and activity != "all":
            if active_job_days is None:
                from auth.preferences import effective_runtime_prefs

                active_job_days = (
                    effective_runtime_prefs(self.db)["active_job_days"]
                )

            cutoff = datetime.now().astimezone() - timedelta(
                days=active_job_days
            )

            if activity == "active":
                filters.append(Job.discovered_at >= cutoff)
            elif activity == "stale":
                filters.append(Job.discovered_at < cutoff)

        if posted_after:
            filters.append(
                Job.posted_at >= posted_after
            )

        if posted_before:
            filters.append(
                Job.posted_at <= posted_before
            )

        if discovered_after:
            filters.append(
                Job.discovered_at >= discovered_after
            )

        if discovered_before:
            filters.append(
                Job.discovered_at <= discovered_before
            )

        # --------------------------------------------------------------
        # Job Intelligence structured filters
        # --------------------------------------------------------------
        if category:
            filters.append(
                Job.category.ilike(category.strip())
            )

        if employment_type:
            filters.append(
                Job.employment_type.ilike(
                    employment_type.strip()
                )
            )

        if work_mode:
            filters.append(
                Job.work_mode.ilike(work_mode.strip())
            )

        if seniority:
            filters.append(
                Job.seniority.ilike(seniority.strip())
            )

        if analysis_status:
            filters.append(
                Job.analysis_status
                == analysis_status.strip()
            )

        if skill:
            filters.append(
                Job.skills.any(
                    Skill.canonical_key == skill_key(skill)
                )
            )

        if tag:
            filters.append(
                Job.tags.any(
                    Tag.tag_key == skill_key(tag)
                )
            )

        return filters

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_url(
        value: str | None,
    ) -> str:
        if not value:
            return ""

        return value.rstrip("/").lower().strip()


    # ------------------------------------------------------------------
    # JD extraction (MCP agent pipeline)
    # ------------------------------------------------------------------
    def record_jd(
        self,
        job_id: int,
        raw_html: str,
        jd_page_url: str | None = None,
        structured: dict | None = None,
    ) -> tuple[Job | None, list[str]]:
        """
        Store an agent-extracted JD on the job and mark the fetch
        completed. Optional `structured` values (same schema as a
        single submit_job_analysis result, minus job_id/analysis keys)
        are validated and applied, but the analysis itself stays
        PENDING for the JD Analyzer queue.

        Returns:
            (job, errors) — job is None when not found; errors lists
            validation problems (description too short, invalid
            structured fields, ...).
        """
        from job_intelligence.contracts.contract import (
            AnalysisValidationError,
            clean_jd_html,
            validate_analysis_item,
        )

        job = self.get_job(job_id)

        if not job:
            return None, ["Job not found."]

        errors: list[str] = []

        description = clean_jd_html(raw_html)

        if not description:
            return job, ["raw_html produced no readable JD text."]

        job.description = description
        job.jd_fetch_status = "completed"
        job.jd_fetch_error = None
        job.jd_fetched_at = datetime.now().astimezone()

        if jd_page_url:
            job.jd_page_url = jd_page_url.strip()[:1000]

        if structured is not None:
            from job_intelligence.contracts.contract import AnalysisValidationError
            from job_intelligence.storage.service import JobIntelligenceService

            try:
                validated = validate_analysis_item(
                    {
                        **structured,
                        "job_id": job_id,
                    }
                )
            except AnalysisValidationError as exc:
                errors.extend(exc.errors)
                self.db.commit()
                return job, errors

            JobIntelligenceService(self.db).apply_structured_fields(
                job,
                validated,
            )

        self.db.commit()
        self.db.refresh(job)
        return job, errors


# ======================================================================
# Serialization
# ======================================================================


def job_to_dict(job: Job) -> dict:
    """
    Full JSON representation of a job, shared by the REST API
    (app.py) and the MCP tool layer (mcp_tools.py).
    """
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "experience": job.experience,
        "salary": job.salary,
        "description": job.description,
        "url": job.url,
        "source": job.source,
        "external_job_id": job.external_job_id,
        "posted_at": (
            job.posted_at.isoformat()
            if job.posted_at
            else None
        ),
        "discovered_at": (
            job.discovered_at.isoformat()
            if job.discovered_at
            else None
        ),
        "is_applied": job.is_applied,
        "is_walkin": job.is_walkin,
        "is_not_interested": job.is_not_interested,
        "application_source": job.application_source,
        "applied_at": (
            job.applied_at.isoformat()
            if job.applied_at
            else None
        ),
        # JD extraction trace (MCP agent pipeline)
        "jd_fetched_at": (
            job.jd_fetched_at.isoformat()
            if job.jd_fetched_at
            else None
        ),
        "jd_page_url": job.jd_page_url,
        # Job Intelligence
        "analysis_status": job.analysis_status,
        "analysis_version": job.analysis_version,
        "analysis_error": job.analysis_error,
        "jd_fetch_status": job.jd_fetch_status,
        "category": job.category,
        "role": job.role,
        "seniority": job.seniority,
        "employment_type": job.employment_type,
        "work_mode": job.work_mode,
        "city": job.city,
        "state": job.state,
        "country": job.country,
        "education_level": job.education_level,
        "degree": job.degree,
        "education_field": job.education_field,
        "education_requirement": job.education_requirement,
        "experience_min_years": job.experience_min_years,
        "experience_max_years": job.experience_max_years,
        "experience_requirement": job.experience_requirement,
        "skills": (
            [skill.canonical_name for skill in job.skills]
            if job.skills
            else []
        ),
        "tags": (
            [tag.name for tag in job.tags]
            if job.tags
            else []
        ),
    }
