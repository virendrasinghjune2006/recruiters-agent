"""
Structural tests for the Job Intelligence agent (`job_intelligence`).

Run with:  pytest test_analyzer.py -v

Contract note (deployment-readiness execution, Phase 5): the analyzer
now delegates to the unified URL→JD pipeline (job_intelligence.pipeline
JobDescriptionPipeline). The pipeline always fetches the job page (the
stored description is a cache, never the gate), structures the JD via
the LLM contract, and persists through JobIntelligenceService. The
`no_jd` job-status concept from the standalone analyzer era has been
retired — a job without a stored description is a normal pipeline input.

Uses one in-memory SQLite database per test, a stubbed fetcher
(no Chrome/CDP, no network), and a STUBBED provider — the real
PostgreSQL dataset is never touched.
"""

import json
import re
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app as fastapi_app
from shared.config import Config
from job_intelligence.contracts.contract import format_analysis_input_for_llm
from agent_models import AnalyzerRun
from core.models import Job, JobSkill
from shared.base import Base
from shared.db import get_db

# Testing seams.
from job_intelligence.support.rate_limiter import RateLimits, TokenRateLimiter
from job_intelligence.workers import worker as analyzer_worker
from job_intelligence.analyzer import JdAnalyzer
from job_intelligence.providers.groq_provider import GroqProviderError
from job_intelligence.contracts.schema import AnalyzerResponseError, parse_model_results
from job_intelligence.storage.service import JobIntelligenceService


# ======================================================================
# Infrastructure
# ======================================================================

@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = TestSession()

    yield session

    session.close()


def make_job(db, i, description="Python backend role", hours_ago=0):
    job = Job(
        title=f"Job {i}",
        company=f"Company {i}",
        description=description,
        url=f"https://example.com/job/{i}",
        source="test",
        discovered_at=datetime.now().astimezone() - timedelta(hours=hours_ago),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def analysis_item(job_id, category="Backend"):
    return {
        "job_id": job_id,
        "category": category,
        "role": "Python Backend Developer",
        "seniority": "Junior",
        "employment_type": "Full Time",
        "work_mode": "Remote",
        "location": {"city": None, "state": None, "country": "India"},
        "education": {
            "level": None, "degree": None, "field": None,
            "requirement": None,
        },
        "experience": {
            "min_years": 1, "max_years": 3,
            "requirement": "required", "raw_text": "1-3 years",
        },
        "skills": [{"name": "Python", "category": "Backend"}],
        "tags": ["Backend Development", "Python"],
    }


def extract_job_ids(user_prompt):
    return [int(m) for m in re.findall(r'"job_id":\s*(\d+)', user_prompt)]


# ======================================================================
# Provider stub (§23.6) — mockable by design
# ======================================================================

class FakeFetcher:
    """Stands in for the Chrome/CDP fetch stage: returns a canned
    schema.org JobPosting page for every URL."""

    def __init__(self, html=None):
        self.calls = []
        self.html = html or (
            '<script type="application/ld+json">'
            + json.dumps({
                "@context": "https://schema.org",
                "@type": "JobPosting",
                "title": "Posting Title",
                "description": "Page description of the posted role. " * 6,
                "hiringOrganization": {"name": "Posting Company"},
                "jobLocation": {"address": {"addressLocality": "Pune"}},
            })
            + "</script>"
        )

    def fetch(self, url):
        self.calls.append(url)
        return self.html


def analysis_seams(tmp_path, html=None) -> dict:
    """JdAnalyzer seam bundle for the unified pipeline contract.

    Substitutes the Chrome fetch, isolates HTML/parser storage dirs into
    tmp_path, and gives the pipeline a generous rate limiter so token
    budgets never split or stall test batches.
    """
    return {
        "fetcher": FakeFetcher(html),
        "html_dir": tmp_path / "html",
        "parser_dir": tmp_path / "parsers",
        "rate_limiter": TokenRateLimiter(
            RateLimits(rpm=10000, rpd=10000, tpm=10**9, tpd=10**9)
        ),
        "sleeper": lambda _seconds: None,
    }


def analyzer(db, provider, seams) -> JdAnalyzer:
    return JdAnalyzer(db, provider=provider, **seams)


class MockProvider:
    """
    Stands in for the GroqProvider path via the analyzer's provider
    adapter. Builds a canned valid response from the job_ids it finds
    IN THE PROMPT, in REVERSE order — so persistence can only be
    job_id-mapped, never order-mapped (§23.5).

    modes: "valid" | "no_jd_noise" | "invalid" | "error" | "garbage"
    """

    def __init__(self, mode="valid"):
        self.mode = mode
        self.calls = []          # (system_prompt, user_prompt)

    def analyze_batch(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))

        if self.mode == "error":
            raise GroqProviderError("simulated Groq outage")

        job_ids = extract_job_ids(user_prompt)

        if self.mode == "garbage":
            return "The model rambles and produces no JSON at all."

        items = []
        for job_id in reversed(job_ids):
            if self.mode == "invalid":
                item = analysis_item(job_id, category="Nuclear Physics")
            else:
                item = analysis_item(job_id, category="Backend")

            if self.mode == "no_jd_noise":
                item["tags"].insert(0, "NO_JD_LEAK")

            items.append(item)

        return json.dumps({"results": items})


@pytest.fixture()
def batch_size_10(monkeypatch):
    monkeypatch.setattr(Config, "JD_ANALYSIS_BATCH_SIZE", 10)


# ======================================================================
# Selection, ordering, stored-description independence (§23.1 / §23.2)
# ======================================================================

def test_jobs_with_jd_selected_and_analyzed(db, tmp_path, batch_size_10):
    job = make_job(db, 1)
    seams = analysis_seams(tmp_path)

    stats = analyzer(db, MockProvider(), seams).process_pending()

    db.refresh(job)
    assert job.analysis_status == "completed"
    assert stats["selected"] == 1
    assert stats["analyzed"] == 1


def test_jobs_selected_newest_first(db, tmp_path, batch_size_10):
    make_job(db, 1, hours_ago=3)
    make_job(db, 2, hours_ago=1)
    make_job(db, 3, hours_ago=2)

    provider = MockProvider()
    analyzer(db, provider, analysis_seams(tmp_path)).process_pending()

    # Single batch with all 3 jobs, newest discovered first.
    assert len(provider.calls) == 1
    job_order = extract_job_ids(provider.calls[0][1])

    newest_first = [
        row[0]
        for row in db.execute(
            select(Job.id).order_by(Job.discovered_at.desc(), Job.id.desc())
        ).all()
    ]
    assert job_order == newest_first


def test_jobs_without_stored_description_run_the_url_pipeline(
    db, tmp_path, batch_size_10
):
    """The unified pipeline fetches pages for ALL selected jobs; a
    missing/blank stored description is normal pipeline input, not a
    terminal state. (Legacy NO_JD status/skip behavior was retired.)"""
    make_job(db, 1, description="Backend role")
    make_job(db, 2, description=None)
    make_job(db, 3, description="   \n  ")

    provider = MockProvider()
    stats = analyzer(db, provider, analysis_seams(tmp_path)).process_pending()

    # Every job, including those without a stored description, reached
    # the model in a single batch.
    assert len(provider.calls) == 1
    reached = extract_job_ids(provider.calls[0][1])
    assert len(reached) == 3

    for job in db.scalars(select(Job)).all():
        db.refresh(job)
        assert job.analysis_status == "completed", job.id

    # The retired no_jd concept reports zero now.
    assert stats["no_jd"] == 0
    assert stats["selected"] == 3
    assert stats["analyzed"] == 3


# ======================================================================
# Batching (§23.4)
# ======================================================================

def test_batching_uses_configured_batch_size(db, tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "JD_ANALYSIS_BATCH_SIZE", 2)

    for i in range(5):
        make_job(db, i)

    provider = MockProvider()
    analyzer(db, provider, analysis_seams(tmp_path)).process_pending()

    batch_sizes = [
        len(extract_job_ids(user_prompt))
        for _, user_prompt in provider.calls
    ]
    assert batch_sizes == [2, 2, 1]


# ======================================================================
# job_id mapping + validation + persistence (§23.5 / §23.7 / §23.8)
# ======================================================================

def test_results_mapped_by_job_id_not_order(db, tmp_path, batch_size_10):
    job_a = make_job(db, 11)
    job_b = make_job(db, 22)

    provider = MockProvider()
    analyzer(db, provider, analysis_seams(tmp_path)).process_pending()

    db.refresh(job_a)
    db.refresh(job_b)

    assert job_a.category == "Backend"
    assert job_b.category == "Backend"
    assert job_a.role == "Python Backend Developer"
    assert job_a.analysis_status == "completed"


def test_invalid_result_recorded_not_persisted(db, tmp_path, batch_size_10):
    job = make_job(db, 1)

    analyzer(
        db, MockProvider(mode="invalid"), analysis_seams(tmp_path)
    ).process_pending()

    db.refresh(job)
    assert job.category is None              # nothing invalid persisted
    assert job.analysis_status == "pending"  # retryable again
    assert job.analysis_attempts == 1
    assert job.analysis_error                # a concrete reason recorded


def test_garbage_response_recorded(db, tmp_path, batch_size_10):
    job = make_job(db, 1)

    analyzer(
        db, MockProvider(mode="garbage"), analysis_seams(tmp_path)
    ).process_pending()

    db.refresh(job)
    assert job.category is None
    assert job.analysis_attempts == 1
    assert job.analysis_error


def test_valid_results_persisted(db, tmp_path, batch_size_10):
    job = make_job(db, 1)

    analyzer(db, MockProvider(), analysis_seams(tmp_path)).process_pending()

    db.refresh(job)
    assert job.category == "Backend"
    assert job.analysis_version is not None
    assert job.analyzed_at is not None

    skill_rows = db.scalars(
        select(JobSkill).where(JobSkill.job_id == job.id)
    ).all()
    assert skill_rows, "expected JobSkill rows persisted"


def test_parse_model_results_contract():
    with pytest.raises(AnalyzerResponseError):
        parse_model_results("no json anywhere")

    with pytest.raises(AnalyzerResponseError):
        parse_model_results('{"wrong": 1}')

    # Tolerates fences:
    fence = '```json\n{"results": []}\n```'
    assert parse_model_results(fence) == {"results": []}


# ======================================================================
# Failures / retries (§23.9 / §23.10)
# ======================================================================

def test_failures_increment_attempts(db, tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "JD_ANALYSIS_RETRIES", 5)
    job = make_job(db, 1)

    # One run fails the job ONCE; retries happen across runs, never
    # burning all attempts inside a single pass.
    analyzer(
        db, MockProvider(mode="error"), analysis_seams(tmp_path)
    ).process_pending()

    db.refresh(job)
    assert job.analysis_attempts == 1
    assert job.analysis_status == "pending"   # still retryable
    assert "simulated Groq outage" in job.analysis_error


def test_retry_limit_respected(db, tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "JD_ANALYSIS_RETRIES", 2)
    job = make_job(db, 1)
    seams = analysis_seams(tmp_path)

    # Each RUN consumes one attempt; the cap marks the job FAILED.
    for _ in range(5):
        remaining = JobIntelligenceService(db).get_pending_analysis()
        if not remaining:
            break
        analyzer(db, MockProvider(mode="error"), seams).process_pending()

    db.refresh(job)
    assert job.analysis_attempts == 2      # capped at retry limit
    assert job.analysis_status == "failed"  # FAILED after the limit

    # No longer selectable for analysis.
    assert JobIntelligenceService(db).get_pending_analysis() == []


# ======================================================================
# Run tracking / run_id (§23.11) + API surface
# ======================================================================

def test_run_lifecycle_returns_run_id(db, tmp_path, batch_size_10):
    make_job(db, 1)
    make_job(db, 2)

    run = analyzer_worker.create_run(db)
    assert run.id is not None

    report = analyzer_worker.JdAnalyzerWorker(
        db,
        provider=MockProvider(),
        **analysis_seams(tmp_path),
    ).execute(run)

    assert report["analyzer_run_id"] == run.id
    assert report["status"] == "completed"

    db.refresh(run)
    assert run.status == "completed"
    assert run.finished_at is not None
    assert run.jobs_selected == 2
    assert run.jobs_analyzed == 2
    assert run.batches_processed == 1


def test_run_failure_recorded_on_run_row(db, tmp_path, batch_size_10):
    make_job(db, 1)

    run = analyzer_worker.create_run(db)
    analyzer_worker.JdAnalyzerWorker(
        db,
        provider=MockProvider(mode="error"),
        **analysis_seams(tmp_path),
    ).execute(run)

    db.refresh(run)
    assert run.status == "completed"      # run finished; job attempt failed
    assert run.jobs_failed == 1


def test_run_status_shape(db, batch_size_10):
    run = analyzer_worker.create_run(db)
    payload = analyzer_worker.run_status(run)

    assert payload["run_id"] == run.id
    for key in (
        "status", "started_at", "finished_at",
        "jobs_selected", "jobs_no_jd", "jobs_analyzed",
        "jobs_failed", "batch_size", "batches_processed",
        "error_message",
    ):
        assert key in payload


@pytest.fixture()
def api(db, monkeypatch):
    """
    TestClient with the in-memory DB override. The background
    analyzer execution is stubbed out so NO real run (and no real
    Groq call / PostgreSQL write) can ever happen from tests.
    """
    engine = db.get_bind()
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override():
        yield db

    fastapi_app.app.dependency_overrides[get_db] = override

    started = {}
    monkeypatch.setattr(
        analyzer_worker,
        "create_run",
        lambda session, date_filter=None: type(
            "FakeRun", (), {"id": 777}
        )(),
    )
    monkeypatch.setattr(
        analyzer_worker,
        "execute_run",
        lambda run_id, *args, **kwargs: (
            started.update(run_id=run_id) or {}
        ),
    )
    # The trigger endpoint also logs through logs.record_app_log, which
    # opens its own SessionLocal — stub it out so tests never write log
    # rows into the real PostgreSQL database.
    from shared import logs as logstore

    monkeypatch.setattr(logstore, "record_app_log", lambda *a, **k: None)

    with TestClient(fastapi_app.app) as client:
        # Auth enforcement: route requests need a Bearer JWT (the
        # middleware validates it exactly as it does for browsers).
        import auth as auth_core

        user = auth_core.create_user(
            db,
            email="analyzer-test@example.com",
            password="test-password-123",
            name="Analyzer Tests",
            is_admin=True,
        )
        client.headers.update(
            {"Authorization": f"Bearer {auth_core.create_access_token(user)}"}
        )
        yield client, started

    fastapi_app.app.dependency_overrides.clear()


def test_api_start_analysis_run(api):
    client, started = api

    response = client.post("/analysis/run")

    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == 777
    assert body["status"] == "started"


def test_api_get_analysis_run(api, db):
    client, _ = api

    run = AnalyzerRun(status="completed", started_at=datetime.now().astimezone())
    db.add(run)
    db.commit()
    db.refresh(run)

    response = client.get(f"/analysis/runs/{run.id}")
    assert response.status_code == 200
    assert response.json()["run_id"] == run.id

    response = client.get("/analysis/runs/999999")
    assert response.status_code == 404


# ======================================================================
# Date filter (discovered_at scoping)
# ======================================================================

def test_resolve_date_filter_types():
    from datetime import date as date_type, timedelta
    import job_intelligence.routes as analysis_routes

    import app as app_module

    today = datetime.now().astimezone().date()

    # all pending / default → no boundaries
    assert analysis_routes._resolve_date_filter(None) == (None, None, None)
    assert analysis_routes._resolve_date_filter({"type": "all_pending"}) == (
        None,
        None,
        None,
    )

    # today: [local midnight, +1 day)
    frm, to, label = analysis_routes._resolve_date_filter({"type": "today"})
    assert frm.tzinfo is not None
    assert frm == analysis_routes._day_boundary(today)
    assert to == analysis_routes._day_boundary(today, next_day=1)
    assert label == "today"

    # tomorrow
    frm, to, label = analysis_routes._resolve_date_filter({"type": "tomorrow"})
    assert frm == analysis_routes._day_boundary(today, next_day=1)
    assert to == analysis_routes._day_boundary(today, next_day=2)

    # last 7 days: 7 calendar days, inclusive of today
    frm, to, label = analysis_routes._resolve_date_filter({
        "type": "last_7_days"
    })
    assert frm == analysis_routes._day_boundary(today - timedelta(days=6))
    assert to == analysis_routes._day_boundary(today, next_day=1)

    # custom: inclusive range → half-open [start, end+1)
    frm, to, label = analysis_routes._resolve_date_filter({
        "type": "custom",
        "start_date": "2026-10-20",
        "end_date": "2026-10-22",
    })
    assert frm == analysis_routes._day_boundary(date_type(2026, 10, 20))
    assert to == analysis_routes._day_boundary(date_type(2026, 10, 22), next_day=1)
    assert label == "custom 2026-10-20..2026-10-22"


def test_resolve_date_filter_errors(api):
    client, _ = api

    for body in (
        {"date_filter": {"type": "bogus"}},
        {"date_filter": {"type": "custom", "start_date": "oops"}},
        {"date_filter": "not-an-object"},
        {"date_filter": {"type": "custom",
                         "start_date": "2026-10-22",
                         "end_date": "2026-10-20"}},
    ):
        assert client.post("/analysis/run", json=body).status_code == 422


def test_date_filter_scopes_selection(db):
    from datetime import date as date_type, timedelta
    import job_intelligence.routes as analysis_routes
    import app as app_module

    new_job = Job(
        title="New",
        description="fresh jd",
        url="https://example.com/new",
        source="test",
        discovered_at=datetime.combine(
            datetime.now().astimezone().date(), datetime.min.time()
        ).astimezone(),
    )
    old_job = Job(
        title="Old",
        description="old jd",
        url="https://example.com/old",
        source="test",
        discovered_at=datetime.now().astimezone() - timedelta(days=30),
    )
    db.add_all([new_job, old_job])
    db.commit()

    frm, to, _ = analysis_routes._resolve_date_filter({"type": "today"})

    selected = JobIntelligenceService(db).get_pending_analysis(
        discovered_from=frm,
        discovered_to=to,
    )

    selected_ids = [job.id for job in selected]
    assert new_job.id in selected_ids
    assert old_job.id not in selected_ids

    # Unfiltered default still finds the backlog.
    all_pending = JobIntelligenceService(db).get_pending_analysis()
    assert old_job.id in [job.id for job in all_pending]
