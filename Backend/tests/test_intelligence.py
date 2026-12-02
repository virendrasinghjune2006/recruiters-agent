"""
Focused tests for the Job Intelligence upgrade.

Run with:  pytest test_intelligence.py -v

Uses an in-memory SQLite database so no real data is ever touched.
"""

# NOTE: models.py enables selectin lazy loading on Job.skills / Job.tags;
# both work identically on SQLite.

from datetime import datetime

import pytest

import job_intelligence.contracts.contract as intelligence
from job_intelligence.contracts.contract import (
    ANALYSIS_VERSION,
    AnalysisValidationError,
    clean_jd_html,
    skill_key,
)
from core.models import Job, Skill, Tag
from shared.base import Base
from core.service import JobService
from job_intelligence.storage.service import JobIntelligenceService
from core.models import skill_key as sk
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()

    yield session

    session.close()


# ======================================================================
# Helpers
# ======================================================================


def make_job(db, suffix="1", **overrides):
    job = Job(
        title=overrides.get("title", "Python Backend Developer"),
        company=overrides.get("company", "TestCorp"),
        location=overrides.get("location", "Bengaluru, Karnataka, India"),
        description=overrides.get(
            "description",
            "We need Python, FastAPI, Docker. 2-5 years. Remote. Full-time.",
        ),
        url=overrides.get("url", f"https://example.com/jobs/{suffix}"),
        source="test",
        external_job_id=f"ext-{suffix}",
        posted_at=datetime.now().astimezone(),
    )

    for field, value in overrides.items():
        if field in {
            "jd_fetch_status",
            "jd_fetch_error",
        }:
            setattr(job, field, value)

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


def valid_result(job_id):
    return {
        "job_id": job_id,
        "category": "Backend",
        "role": "Python Backend Developer",
        "seniority": "Mid",
        "employment_type": "Full Time",
        "work_mode": "Hybrid",
        "location": {
            "city": "Bengaluru",
            "state": "Karnataka",
            "country": "India",
        },
        "education": {
            "level": "Bachelor's",
            "degree": "B.Tech",
            "field": "Computer Science",
            "requirement": "preferred",
        },
        "experience": {
            "min_years": 2,
            "max_years": 5,
            "requirement": "required",
            "raw_text": "2-5 years",
        },
        "skills": [
            {"name": "Fast API", "category": "Backend"},
            {"name": "Docker", "category": "Environment"},
        ],
        "tags": ["Gen AI", "Microservices"],
    }


# ======================================================================
# Tests
# ======================================================================


def test_new_job_starts_pending(db):
    job = make_job(db)

    assert job.analysis_status == "pending"
    assert job.analysis_attempts == 0
    assert job.analysis_version is None


def test_pending_retrieval_marks_processing(db):
    make_job(db, "p1")
    make_job(db, "p2")

    service = JobIntelligenceService(db)
    claimed = service.get_pending_analysis(limit=5)

    assert claimed
    assert all(job.analysis_status == "processing" for job in claimed)


def test_job_id_roundtrip_single_and_batch(db):
    """
    Every input job carries its job_id; every submitted result carries
    the same job_id. Single-job == batch of one; nothing relies on
    array ordering.
    """
    service = JobIntelligenceService(db)

    role = make_job(db, "j1")
    data = service.get_pending_analysis(limit=5)

    from job_intelligence.contracts.contract import format_analysis_input_for_llm

    for job in data:
        job_input = format_analysis_input_for_llm(job)

        assert job_input["job_id"] == job.id

    report = service.submit_analysis(
        {"results": [valid_result(role.id)]}
    )

    assert report["succeeded"] == [role.id]
    assert report["failed"] == []

    db.expire_all()

    assert db.get(Job, role.id).analysis_status == "completed"


def test_structured_fields_persisted(db):
    service = JobIntelligenceService(db)
    role = make_job(db, "j1")
    service.submit_analysis(valid_result(role.id))

    db.expire_all()
    role = db.get(Job, role.id)

    assert role.category == "Backend"
    assert role.role == "Python Backend Developer"
    assert role.seniority == "Mid"
    assert role.employment_type == "Full Time"
    assert role.work_mode == "Hybrid"
    assert role.city == "Bengaluru"
    assert role.state == "Karnataka"
    assert role.country == "India"
    assert role.education_level == "Bachelor's"
    assert role.degree == "B.Tech"
    assert role.education_field == "Computer Science"
    assert role.education_requirement == "preferred"
    assert role.experience_min_years == 2
    assert role.experience_max_years == 5
    assert role.experience_requirement == "required"
    assert role.experience == "2-5 years"  # original text preserved
    assert role.analysis_version == ANALYSIS_VERSION
    assert role.analyzed_at is not None


def test_skill_and_tag_canonicalization_and_idempotency(db):
    """
    "Fast API" canonizes to FastAPI; duplicate variants produce no
    duplicate rows or links. Resubmitting must not create duplicates.
    """
    service = JobIntelligenceService(db)
    role = make_job(db, "j1")

    service.submit_analysis(valid_result(role.id))
    skills_before = db.query(Skill).count()
    tags_before = db.query(Tag).count()

    # resubmit identical analysis + more duplicates
    service.submit_analysis(
        {
            "results": [
                {
                    **valid_result(role.id),
                    "skills": [
                        {"name": "FastAPI", "category": "Backend"},
                        {"name": "Fast API", "category": "Backend"},
                        {"name": "Docker", "category": "Environment"},
                    ],
                    "tags": ["GenAI", "Gen AI", "Generative AI", "Microservices"],
                }
            ]
        }
    )

    db.expire_all()

    assert db.query(Skill).count() == skills_before
    assert db.query(Tag).count() == tags_before

    role = db.get(Job, role.id)
    assert len(role.skills) == 2
    assert len(role.tags) == 2
    assert role.skills[0].canonical_name in ("FastAPI", "Docker")
    assert role.tags[0].name in ("GenAI", "Microservices")


def test_unknown_job_id_rejected_without_corruption(db):
    service = JobIntelligenceService(db)

    report = service.submit_analysis(
        {"results": [{"job_id": 777777, "category": "Backend"}]}
    )

    assert report["succeeded"] == []
    assert report["failed"][0]["error"] == "Unknown job_id: 777777"


def test_malformed_llm_output_rejected(db):
    """
    Invalid enums, wrong types, and wrong shapes must not corrupt the
    database; each result is rejected individually.
    """
    service = JobIntelligenceService(db)
    role = make_job(db, "j1")

    report = service.submit_analysis(
        {
            "results": [
                {
                    "job_id": role.id,
                    "category": "Quantum",
                    "employment_type": "Side Gig",
                    "experience": {"min_years": "lots"},
                    "skills": "python",
                },
                {
                    "job_id": role.id,
                    "category": "Data",
                    "role": "Data Engineer",
                    "skills": [{"name": "PySpark", "category": "Data/ML"}],
                    "tags": ["Spark"],
                },
            ]
        }
    )

    assert len(report["failed"]) == 1
    assert "Quantum" in report["failed"][0]["error"]
    assert report["succeeded"] == [role.id]

    db.expire_all()
    role = db.get(Job, role.id)

    assert role.category == "Data"
    assert any(s.canonical_name == "PySpark" for s in role.skills)


def test_analysis_failure_retry_lifecycle(db, monkeypatch):
    from shared.config import Config

    monkeypatch.setattr(Config, "JD_ANALYSIS_RETRIES", 2)

    service = JobIntelligenceService(db)
    role = make_job(db, "fail-1")

    service.record_analysis_failure(role.id, "LLM malformed JSON")
    db.expire_all()
    role = db.get(Job, role.id)

    assert role.analysis_status == "pending"
    assert role.analysis_attempts == 1

    service.record_analysis_failure(role.id, "second failure")
    db.expire_all()
    role = db.get(Job, role.id)

    assert role.analysis_status == "failed"
    assert "second failure" in role.analysis_error

    # exhausted failed jobs are not re-claimed
    claimed = service.get_pending_analysis(limit=100)
    assert role.id not in [j.id for j in claimed]


def test_reset_analysis(db):
    service = JobIntelligenceService(db)
    role = make_job(db, "reset-1")
    service.record_analysis_failure(role.id, "temp fail")

    service.reset_analysis(role.id)

    db.expire_all()
    role = db.get(Job, role.id)

    assert role.analysis_status == "pending"
    assert role.analysis_error is None


def test_batch_sizes_share_one_contract(db):
    """
    batch of 1, 3, and N must use the same submission contract.
    """
    service = JobIntelligenceService(db)
    roles = [make_job(db, f"b{i}") for i in range(3)]

    # batch of 1
    report = service.submit_analysis({"results": [valid_result(roles[0].id)]})
    assert report["succeeded"] == [roles[0].id]

    # batch of 2
    report = service.submit_analysis(
        {"results": [valid_result(roles[1].id), valid_result(roles[2].id)]}
    )
    assert sorted(report["succeeded"]) == sorted([roles[1].id, roles[2].id])

    # single object as batch of one
    report = service.submit_analysis(valid_result(roles[0].id))
    assert report["succeeded"] == [roles[0].id]


def test_analysis_statistics(db):
    service = JobIntelligenceService(db)
    roles = [make_job(db, f"s{i}") for i in range(2)]

    roles[0].analysis_status = "completed"
    db.commit()

    stats = service.get_analysis_statistics()

    assert stats["completed"] >= 1
    assert stats["failed"] == 0
    assert stats["analysis_version"] == ANALYSIS_VERSION


# ======================================================================
# Pure helpers
# ======================================================================


def test_clean_jd_html():
    cleaned = clean_jd_html(
        "<script>alert(1)</script><style>x{}</style><p>Hello <b>world</b></p>"
    )

    assert cleaned is not None
    assert "<" not in cleaned
    assert "script" not in cleaned
    assert "Hello" in cleaned and "world" in cleaned

    assert clean_jd_html(None) is None
    assert clean_jd_html("") is None
    assert clean_jd_html("Plain text JD") == "Plain text JD"


def test_skill_key_collapses_variants():
    assert skill_key("Fast API") == skill_key("FastAPI")
    assert skill_key("Gen-AI") == skill_key("genai")
    assert sk("C++") == "cplusplus"


def test_rewrite_input_contract_carries_useful_metadata():
    from job_intelligence.contracts.contract import format_analysis_input_for_llm

    result = intelligence.validate_analysis_item(valid_result(1))

    # schema version is stamped on the result, not a historical table
    assert result["analysis_version"] == 1
    assert dict == type(result["location"])
