"""
Core job-catalog schema: jobs, skills, tags and their relations.

Module-owned models live beside their module:
    Scraper/models.py  — ProcessedEmail, WorkerRun (scrape runs)
    agent_models.py    — AnalyzerRun (Job Intelligence runs)
    shared/models.py   — LogEntry (operational logging)
    auth/models.py     — User, AuthToken

All tables share the single declarative Base; every module's models
module gets imported via the app assembly, so create_all() sees them.
"""

import re
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from shared.base import Base


# ======================================================================
# Skill canonicalization
# ======================================================================
#
# Matching is done on a canonical_key: lowercase with separators
# collapsed, so "Fast API" and "FastAPI" collapse to "fastapi".
# Well-known variants are mapped explicitly via SKILL_ALIAS_BY_KEY.
# ======================================================================

SKILL_SEPARATOR_PATTERN = re.compile(r"[\s_\-\.]+")


def skill_key(name: str) -> str:
    """
    Collapse a skill name into its canonical matching key.
    """
    collapsed = SKILL_SEPARATOR_PATTERN.sub("", (name or "").strip())
    # Keep +/# characters (C++, C#) but collapse everything else.
    return collapsed.lower().replace("+", "plus")


_SKILL_VARIANT_ALIASES = {
    "fast api": "FastAPI",
    "gen ai": "GenAI",
    "generative ai": "GenAI",
    "generative-ai": "GenAI",
    "generativeai": "GenAI",
    "genai": "GenAI",
    "k8s": "Kubernetes",
    "js": "JavaScript",
    "ts": "TypeScript",
}

SKILL_ALIAS_BY_KEY = {
    skill_key(key): name
    for key, name in _SKILL_VARIANT_ALIASES.items()
}


def alias_canonical_name(name: str) -> str | None:
    """
    Return the preferred canonical display name for a known skill
    variant, or None if the name is not a recognized alias.
    """
    return SKILL_ALIAS_BY_KEY.get(skill_key(name))


# ======================================================================
# Job
# ======================================================================

class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    title: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    company: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    location: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    experience: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    salary: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    url: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )


    job_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    contact_email: Mapped[str | None] = mapped_column(
        String(320),
        nullable=True,
    )

    contact_phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    contact_extra: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    post_urn: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    raw_source: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    source: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    external_job_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now().astimezone(),
    )

    is_applied: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    is_walkin: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # ------------------------------------------------------------------
    # Job Intelligence (structured JD analysis)
    #
    # Raw JD content is preserved in `description`; everything below is
    # derived structured data produced by validated LLM analysis.
    # ------------------------------------------------------------------

    analysis_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    analysis_version: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    analysis_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    analysis_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    analyzed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    category: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    role: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    seniority: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    employment_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    work_mode: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    city: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    state: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    country: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    education_level: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    degree: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    education_field: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    education_requirement: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    experience_min_years: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    experience_max_years: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # required / preferred / flexible
    experience_requirement: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    jd_fetch_status: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    jd_fetch_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # ------------------------------------------------------------------
    # Application tracking / JD extraction (MCP agent pipeline)
    # ------------------------------------------------------------------

    # third status flag beside is_applied / is_walkin
    is_not_interested: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    # user | agent — who actually submitted the application
    application_source: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Set when an agent submits JD content via MCP (update_job_jd).
    jd_fetched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # The page the JD was actually extracted from (can differ from url).
    jd_page_url: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    skills = relationship(
        "Skill",
        secondary="job_skills",
        lazy="selectin",
    )

    tags = relationship(
        "Tag",
        secondary="job_tags",
        lazy="selectin",
    )

    __table_args__ = (
        UniqueConstraint(
            "source",
            "external_job_id",
            name="uq_jobs_source_external_job_id",
        ),
        Index("ix_jobs_source", "source"),
        Index("ix_jobs_company", "company"),
        Index("ix_jobs_location", "location"),
        Index("ix_jobs_posted_at", "posted_at"),
        Index("ix_jobs_discovered_at", "discovered_at"),
        Index("ix_jobs_is_applied", "is_applied"),
        Index("ix_jobs_is_walkin", "is_walkin"),
        Index("ix_jobs_analysis_status", "analysis_status"),
        Index("ix_jobs_category", "category"),
        Index("ix_jobs_employment_type", "employment_type"),
        Index("ix_jobs_work_mode", "work_mode"),
        Index("ix_jobs_seniority", "seniority"),
        Index("ix_jobs_raw_source", "raw_source"),
        CheckConstraint(
            "job_type IN ('listing','post')",
            name="chk_job_type",
        ),
    )


class Skill(Base):
    """
    Master skills table.

    Canonical skills contributed by either JDs or resumes. Matching is
    performed on `canonical_key` (a collapsed lowercase form), while
    `canonical_name` keeps the preferred display form.
    """

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    canonical_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    canonical_key: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="Other",
    )

    __table_args__ = (
        UniqueConstraint(
            "canonical_key",
            name="uq_skills_canonical_key",
        ),
        Index("ix_skills_category", "category"),
    )


class Tag(Base):
    """
    Controlled-yet-extensible tag table for granular filtering.
    """

    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    tag_key: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "tag_key",
            name="uq_tags_tag_key",
        ),
    )


class JobSkill(Base):
    __tablename__ = "job_skills"

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True,
    )

    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"),
        primary_key=True,
    )


class JobTag(Base):
    __tablename__ = "job_tags"

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True,
    )

    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )
