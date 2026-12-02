"""
Pipeline tests for the v2 feature batch:

- user preferences REST (masking, clamping, no wipe on masked echo)
- applied/not-interested status endpoints + attribution
- job lifecycle filters (has_jd, application_source, activity window)
- MCP job pipeline helpers (record_jd + stats split)

Uses one in-memory SQLite database per test, same pattern as
test_api_contract.py.
"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app as fastapi_app
from core.models import Job
from core.service import JobService
from shared.base import Base
from shared.db import get_db


def _bound_override(engine):
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    return override


@pytest.fixture()
def api():
    """
    (client, session) sharing ONE in-memory SQLite database.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = TestSession()

    fastapi_app.app.dependency_overrides[get_db] = _bound_override(engine)

    with TestClient(fastapi_app.app) as client:
        import auth as auth_core

        user = auth_core.create_user(
            session,
            email="pipeline-test@example.com",
            password="test-password-123",
            name="Pipeline Tests",
            is_admin=True,
        )
        client.headers.update(
            {"Authorization": f"Bearer {auth_core.create_access_token(user)}"}
        )
        yield client, session

    fastapi_app.app.dependency_overrides.clear()
    session.close()


def make_job(session, idx, **overrides):
    defaults = dict(
        title=f"Backend Dev {idx}",
        company="TestCorp",
        location="Remote",
        description="Python, FastAPI. " * 30,  # > 200 chars = has JD
        url=f"https://example.com/job/{idx}",
        source="test",
        external_job_id=f"job-{idx}",
    )
    defaults.update(overrides)
    job = Job(**defaults)
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


# ======================================================================
# Preferences
# ======================================================================


def test_preferences_masked_and_clamped(api):
    client, _ = api

    r = client.put(
        "/api/auth/preferences",
        json={
            "active_job_days": 365,
            "jd_analysis_retries": 0,
            "resumes_sync_mode": "auto",
            "gmail_email": "me@gmail.com",
            "gmail_password": "appsecret",
        },
    )
    assert r.status_code == 200
    prefs = r.json()["preferences"]
    assert prefs["active_job_days"] == 365
    assert prefs["jd_analysis_retries"] == 0
    assert prefs["resumes_sync_mode"] == "auto"
    # secrets masked, never echoed
    assert prefs["gmail_password"] != "appsecret"
    assert prefs["gmail_password_set"] is True

    # masked echo keeps the stored secret
    r = client.put(
        "/api/auth/preferences",
        json={"gmail_password": prefs["gmail_password"]},
    )
    assert r.status_code == 200
    assert r.json()["preferences"]["gmail_password_set"] is True

    # unknown keys are rejected by the contract (extra="forbid")
    r = client.put(
        "/api/auth/preferences",
        json={"not_a_setting": True},
    )
    assert r.status_code == 422

    # REST bounds: out-of-range values are rejected
    assert (
        client.put("/api/auth/preferences", json={"active_job_days": 0}).status_code
        == 422
    )

    # contract-level clamping (used by MCP/internal writers)
    from auth.preferences import normalize

    clamped = normalize(
        {
            "active_job_days": 9999,
            "jd_analysis_retries": -5,
            "resumes_sync_mode": "weird",
        }
    )
    assert clamped["active_job_days"] == 365
    assert clamped["jd_analysis_retries"] == 0
    assert clamped["resumes_sync_mode"] == "manual"


# ======================================================================
# Status endpoints + attribution
# ======================================================================


def test_applied_attribution_and_not_interested(api):
    client, session = api
    job = make_job(session, 1)

    r = client.patch(
        f"/jobs/{job.id}/applied",
        params={"value": True, "application_source": "agent"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_applied"] is True
    assert body["application_source"] == "agent"
    assert body["applied_at"] is not None

    r = client.patch(f"/jobs/{job.id}/not-interested")
    assert r.json()["is_not_interested"] is True

    # invalid source is rejected
    r = client.patch(
        f"/jobs/{job.id}/applied",
        params={"application_source": "robot"},
    )
    assert r.status_code == 422


def test_stats_user_agent_split(api):
    client, session = api
    make_job(session, 1)
    make_job(session, 2)
    make_job(session, 3)

    client.patch(f"/jobs/1/applied", params={"application_source": "user"})
    client.patch(f"/jobs/2/applied", params={"application_source": "agent"})

    body = client.get("/jobs/stats").json()
    assert body["applied"] == 2
    assert body["applied_by_user"] == 1
    assert body["applied_by_agent"] == 1


# ======================================================================
# Lifecycle filters
# ======================================================================


def test_job_list_lifecycle_filters(api):
    client, session = api
    make_job(session, 1)  # has JD (long description)
    make_job(session, 2, description="tiny")  # no JD
    make_job(session, 3)

    body = client.get("/jobs", params={"has_jd": True}).json()
    assert body["total"] == 2

    body = client.get("/jobs", params={"has_jd": False}).json()
    assert body["total"] == 1

    body = client.get(
        "/jobs", params={"activity": "stale", "active_job_days": 7}
    ).json()
    assert body["total"] == 0

    body = client.get(
        "/jobs", params={"activity": "active", "active_job_days": 7}
    ).json()
    assert body["total"] == 3


def test_not_interested_filter_excludes_by_default(api):
    client, session = api
    make_job(session, 1)
    make_job(session, 2)

    client.patch("/jobs/1/not-interested")

    body = client.get("/jobs").json()
    assert body["total"] == 2  # flags must not change default listing

    body = client.get("/jobs", params={"is_not_interested": True}).json()
    assert body["total"] == 1


# ======================================================================
# JD extraction pipeline (MCP update_job_jd flow)
# ======================================================================


def test_record_jd_sets_fetch_state_and_keeps_analysis_pending(api):
    client, session = api
    job = make_job(session, 1, description="placeholder")

    service = JobService(session)
    saved, errors = service.record_jd(
        job.id,
        "<html><body><h1>Senior Python Dev</h1><p>we use fastapi</p></body></html>",
        jd_page_url="https://example.com/job/1/real",
        structured={
            "role": "Backend Developer",
            "skills": [{"name": "Python", "category": "Programming"}],
            "tags": ["remote"],
        },
    )

    assert errors == []
    assert saved.jd_fetch_status == "completed"
    assert saved.jd_fetched_at is not None
    assert saved.jd_page_url == "https://example.com/job/1/real"
    assert "Senior Python Dev" in saved.description
    assert "<" not in saved.description
    # queued for analysis, not marked complete
    assert saved.analysis_status == "pending"
    assert [s.canonical_name for s in saved.skills] == ["Python"]


def test_record_jd_invalid_structured_and_missing_job(api):
    _, session = api
    service = JobService(session)

    job, errors = service.record_jd(9999, "irrelevant")
    assert job is None
    assert "not found" in errors[0].lower()

    job = make_job(session, 1)
    job, errors = service.record_jd(
        job.id,
        "<p>ok text</p>",
        structured={"seniority": "WIZARD"},
    )
    assert errors
    assert "seniority" in errors[0].lower()
    # description still persisted; fetch state still completed
    assert job.jd_fetch_status == "completed"


# ======================================================================
# Preferences → service consumption
# ======================================================================


def test_analyzer_uses_configured_batch_size(api):
    client, session = api
    client.put(
        "/api/auth/preferences",
        json={"jd_analysis_batch_size": 2, "jd_analysis_retries": 1},
    )

    for i in range(5):
        make_job(session, i)

    from job_intelligence.storage.service import JobIntelligenceService

    jobs = JobIntelligenceService(session).get_pending_analysis()
    assert len(jobs) == 2


# ======================================================================
# Job cleanup (prune stale jobs)
# ======================================================================


def _aged(session, job, days: int):
    """Back-date a job's discovered_at by `days` days."""
    job.discovered_at = datetime.now().astimezone() - timedelta(days=days)
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def test_prune_keeps_applied_and_recent(api):
    from core.service import JobService

    _, session = api
    from datetime import datetime

    old_stale = _aged(session, make_job(session, 1), 40)
    old_applied = _aged(session, make_job(session, 2), 40)
    fresh = _aged(session, make_job(session, 3), 2)

    old_applied.is_applied = True
    session.commit()

    service = JobService(session)
    report = service.prune_old_jobs(30)

    assert report["deleted"] == 1  # applied + fresh survive
    assert session.get(Job, old_stale.id) is None
    assert session.get(Job, old_applied.id) is not None
    assert session.get(Job, fresh.id) is not None

    # days are clamped to the contract bounds
    assert service.prune_old_jobs(99999)["days"] == 365


def test_prune_rest_endpoint(api):
    client, session = api
    _aged(session, make_job(session, 1), 40)
    _aged(session, make_job(session, 2), 40)
    _aged(session, make_job(session, 3), 2)

    r = client.post("/jobs/prune", params={"days": 30})
    assert r.status_code == 200
    assert r.json()["deleted"] == 2

    remaining = client.get("/jobs").json()
    assert remaining["total"] == 1

    # query-contract enforcement
    r = client.post("/jobs/prune", params={"days": 0})
    assert r.status_code == 422
    r = client.post("/jobs/prune", params={"days": 999})
    assert r.status_code == 422


def test_job_cleanup_preferences_roundtrip(api):
    client, _ = api

    r = client.put(
        "/api/auth/preferences",
        json={
            "jobs_auto_delete_enabled": False,
            "jobs_auto_delete_days": 14,
        },
    )
    assert r.status_code == 200
    prefs = r.json()["preferences"]
    assert prefs["jobs_auto_delete_enabled"] is False
    assert prefs["jobs_auto_delete_days"] == 14

    # out of range is rejected at the REST boundary
    assert (
        client.put(
            "/api/auth/preferences", json={"jobs_auto_delete_days": 0}
        ).status_code
        == 422
    )

    # contract-level clamping
    from auth.preferences import normalize

    clamped = normalize({"jobs_auto_delete_days": 9999})
    assert clamped["jobs_auto_delete_days"] == 365
