"""
API contract tests for the frontend-facing FastAPI surface.

Run with:  pytest test_api_contract.py -v

Uses one in-memory SQLite database per test (via dependency override)
so the real database is never touched. These tests verify the
responses the frontend will consume and keep `Docs/api/api-contract.md` honest.
"""

from datetime import datetime

import pytest
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app as fastapi_app
from shared.config import Config
from core.models import Job
from shared.base import Base
from shared.db import get_db


@pytest.fixture()
def api():
    """
    (client, session) sharing ONE in-memory SQLite database.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # single shared connection = shared DB
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = TestSession()

    # Request handlers use a fresh session bound to the SAME engine,
    # so they see exactly the data this fixture writes.
    fastapi_app.app.dependency_overrides[get_db] = _bound_override(engine)

    with TestClient(fastapi_app.app) as client:
        # Auth enforcement: all protected routes need a Bearer access
        # JWT. Seed one admin user in the test DB and validate the
        # token through the real pipeline (same code path the browser
        # uses — nothing skipped).
        import auth as auth_core

        user = auth_core.create_user(
            session,
            email="contract-test@example.com",
            password="test-password-123",
            name="Contract Tests",
            is_admin=True,
        )
        client.headers.update(
            {"Authorization": f"Bearer {auth_core.create_access_token(user)}"}
        )
        yield client, session

    fastapi_app.app.dependency_overrides.clear()
    session.close()


def _bound_override(engine):
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    return override


JOB_FIELDS = {
    "id", "title", "company", "location", "experience", "salary",
    "description", "url", "source", "external_job_id", "posted_at",
    "discovered_at", "is_applied", "is_walkin",
    "is_not_interested", "application_source", "applied_at",
    "jd_fetched_at", "jd_page_url",
    "analysis_status", "analysis_version", "analysis_error",
    "jd_fetch_status", "category", "role", "seniority",
    "employment_type", "work_mode", "city", "state", "country",
    "education_level", "degree", "education_field",
    "education_requirement", "experience_min_years",
    "experience_max_years", "experience_requirement",
    "skills", "tags",
}

ANALYSIS_STATUS_FIELDS = {
    "found", "job_id", "analysis_status", "analysis_version",
    "analysis_attempts", "analysis_error", "analyzed_at",
    "has_description", "jd_fetch_status",
}


def add_job(session, **overrides):
    defaults = dict(
        title="Python Backend Developer",
        company="TestCorp",
        location="Bengaluru, India",
        description="Python, FastAPI, Docker. 2-5 years. Remote.",
        url="https://example.com/jobs/1",
        source="test",
        external_job_id="ext-1",
        posted_at=datetime.now().astimezone(),
        category="Backend",
        role="Python Backend Developer",
        seniority="Mid",
        employment_type="Full Time",
        work_mode="Hybrid",
        city="Bengaluru",
        state="Karnataka",
        country="India",
        analysis_status="completed",
        analysis_version=1,
        experience_min_years=2,
        experience_max_years=5,
        experience_requirement="required",
    )
    defaults.update(overrides)

    session.add(Job(**defaults))
    session.commit()

    return session.query(Job).order_by(Job.id.desc()).first()


# ======================================================================
# Health
# ======================================================================


def test_health_contract(api):
    client, _ = api

    r = client.get("/health")

    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "job-scraper"}


# ======================================================================
# Job list + pagination + filters
# ======================================================================


def test_job_list_shape_and_fields(api):
    client, session = api
    add_job(session, external_job_id="a")
    add_job(session, external_job_id="b")

    r = client.get("/jobs")

    assert r.status_code == 200
    body = r.json()

    assert set(body.keys()) == {"items", "total", "page", "page_size", "pages"}
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 50
    assert body["pages"] == 1

    assert set(body["items"][0].keys()) == JOB_FIELDS
    assert isinstance(body["items"][0]["skills"], list)
    assert isinstance(body["items"][0]["tags"], list)
    assert body["items"][0]["description"] is not None  # raw JD in list


def test_job_list_pagination(api):
    client, session = api
    for i in range(3):
        add_job(session, external_job_id=f"ext-{i}")

    r = client.get("/jobs", params={"page": 2, "page_size": 2})

    body = r.json()
    assert body["total"] == 3
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert body["pages"] == 2
    assert len(body["items"]) == 1


def test_job_list_filters(api):
    client, session = api
    add_job(session, external_job_id="a", category="Backend", work_mode="Remote")
    add_job(
        session,
        external_job_id="b",
        category="Data",
        analysis_status="pending",
    )

    assert client.get("/jobs", params={"category": "Backend"}).json()["total"] == 1
    assert client.get("/jobs", params={"category": "Data"}).json()["total"] == 1
    assert client.get("/jobs", params={"work_mode": "remote"}).json()["total"] == 1  # case-insensitive
    assert client.get("/jobs", params={"analysis_status": "pending"}).json()["total"] == 1
    assert client.get("/jobs", params={"search": "python"}).json()["total"] == 2
    assert client.get("/jobs", params={"employment_type": ".Invalid"}).json()["total"] == 0
    assert client.get("/jobs", params={"seniority": "Mid"}).json()["total"] == 2


def test_job_list_date_filters(api):
    client, session = api
    add_job(session)

    assert client.get(
        "/jobs", params={"discovered_after": "2000-01-01T00:00:00"}
    ).json()["total"] == 1
    assert client.get(
        "/jobs", params={"posted_before": "2000-01-01T00:00:00"}
    ).json()["total"] == 0


# ======================================================================
# Job detail / create / update / delete / status
# ======================================================================


def test_job_detail(api):
    client, session = api
    job = add_job(session)

    r = client.get(f"/jobs/{job.id}")

    assert r.status_code == 200
    assert set(r.json().keys()) == JOB_FIELDS
    assert r.json()["analysis_status"] == "completed"


def test_job_detail_404(api):
    client, _ = api

    r = client.get("/jobs/999999")

    assert r.status_code == 404
    assert r.json()["detail"] == "Job not found."


def test_job_detail_non_integer_id(api):
    client, _ = api

    r = client.get("/jobs/not-a-number")

    assert r.status_code == 422  # FastAPI validation error


def test_job_create_and_duplicate_merge(api):
    client, _ = api
    payload = {
        "title": "QA Engineer",
        "url": "https://example.com/jobs/qa-1",
        "source": "manual",
    }

    r = client.post("/jobs", json=payload)
    assert r.status_code == 200

    body = r.json()
    assert body["created"] is True
    assert set(body.keys()) == {"created", "job"}
    assert set(body["job"].keys()) == JOB_FIELDS

    # duplicate: merged into existing, created=False
    r2 = client.post("/jobs", json=payload)
    assert r2.status_code == 200
    assert r2.json()["created"] is False
    assert r2.json()["job"]["id"] == body["job"]["id"]


def test_job_patch_supported_fields(api):
    client, session = api
    job = add_job(session)

    r = client.patch(
        f"/jobs/{job.id}",
        json={"title": "Senior Backend Dev", "is_applied": True, "bogus_field": 1},
    )

    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Senior Backend Dev"
    assert body["is_applied"] is True
    assert "bogus_field" not in body  # unknown fields silently ignored


def test_job_patch_invalid_posted_at(api):
    client, session = api
    job = add_job(session)

    r = client.patch(f"/jobs/{job.id}", json={"posted_at": "not-a-date"})

    assert r.status_code == 422


def test_job_delete(api):
    client, session = api
    job = add_job(session)

    r = client.delete(f"/jobs/{job.id}")
    assert r.status_code == 200
    assert r.json() == {"deleted": True, "job_id": job.id}

    assert client.get(f"/jobs/{job.id}").status_code == 404

    r = client.delete(f"/jobs/{job.id}")
    assert r.status_code == 404


def test_mark_applied_and_walkin(api):
    client, session = api
    job = add_job(session)

    # `value` is a query parameter, not a body field
    r = client.patch(f"/jobs/{job.id}/applied", params={"value": True})
    assert r.status_code == 200
    assert r.json()["is_applied"] is True

    r = client.patch(f"/jobs/{job.id}/walkin")
    assert r.status_code == 200
    assert r.json()["is_walkin"] is True  # defaults to True

    r = client.patch(f"/jobs/{job.id}/applied", params={"value": False})
    assert r.json()["is_applied"] is False

    assert client.patch("/jobs/999999/applied").status_code == 404


# ======================================================================
# Statistics + intelligence endpoints
# ======================================================================


def test_job_stats(api):
    client, session = api
    add_job(session, is_applied=True, is_walkin=False)

    r = client.get("/jobs/stats")
    assert r.status_code == 200
    assert r.json() == {
        "total": 1,
        "applied": 1,
        "unapplied": 0,
        "walkins": 0,
        "applied_by_user": 0,
        "applied_by_agent": 0,
        "not_interested": 0,
    }


def test_analysis_stats(api):
    client, session = api
    add_job(session, external_job_id="a")
    add_job(session, external_job_id="b", analysis_status="pending")

    r = client.get("/jobs/analysis/stats")

    body = r.json()
    assert body["completed"] == 1
    assert body["pending"] == 1
    assert body["processing"] == 0
    assert body["failed"] == 0
    assert body["analysis_retries_configured"] == Config.JD_ANALYSIS_RETRIES
    assert body["analysis_version"] == 1


def test_job_analysis_status(api):
    client, session = api
    job = add_job(session)

    r = client.get(f"/jobs/{job.id}/analysis")

    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == ANALYSIS_STATUS_FIELDS
    assert body["analysis_status"] == "completed"
    assert body["analysis_version"] == 1
    assert body["has_description"] is True

    assert client.get("/jobs/999999/analysis").status_code == 404


def test_job_analysis_reset(api):
    client, session = api
    job = add_job(session)

    r = client.post(f"/jobs/{job.id}/analysis/reset")

    assert r.status_code == 200
    assert r.json() == {
        "reset": True,
        "job_id": job.id,
        "analysis_status": "pending",
    }

    assert (
        client.get(f"/jobs/{job.id}/analysis").json()["analysis_status"]
        == "pending"
    )

    assert client.post("/jobs/999999/analysis/reset").status_code == 404


# ======================================================================
# Worker endpoints
# ======================================================================


def test_worker_runs_empty(api):
    client, _ = api

    r = client.get("/worker/runs")

    assert r.status_code == 200
    assert r.json() == {"items": []}


def test_worker_run_404(api):
    client, _ = api

    r = client.get("/worker/runs/999999")

    assert r.status_code == 404
    assert r.json()["detail"] == "Worker run not found."


# ======================================================================
# OpenAPI / CORS
# ======================================================================


def test_openapi_available(api):
    client, _ = api

    r = client.get("/openapi.json")

    assert r.status_code == 200
    schema = r.json()
    assert schema["info"]["title"] == "Job Scraper API"

    expected_paths = {
        "/health",
        "/jobs/stats",
        "/jobs/analysis/stats",
        "/jobs",
        "/jobs/{job_id}",
        "/jobs/{job_id}/applied",
        "/jobs/{job_id}/walkin",
        "/jobs/{job_id}/analysis",
        "/jobs/{job_id}/analysis/reset",
        "/worker/runs",
        "/worker/runs/{run_id}",
        "/worker/scrape",
    }

    assert expected_paths.issubset(set(schema["paths"].keys()))


def test_cors_configured():
    cors_middlewares = [
        m
        for m in fastapi_app.app.user_middleware
        if m.cls is CORSMiddleware
    ]

    assert cors_middlewares, "CORS middleware must be configured"
    assert "http://localhost:5173" in cors_middlewares[0].kwargs["allow_origins"]


def test_cors_preflight(api):
    client, _ = api

    r = client.options(
        "/jobs",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert r.status_code in (200, 204)
    assert (
        r.headers.get("access-control-allow-origin")
        == "http://localhost:5173"
    )
