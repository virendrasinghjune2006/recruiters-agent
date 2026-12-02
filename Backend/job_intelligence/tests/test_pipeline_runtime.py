import json
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from job_intelligence.pipeline import (
    JobDescriptionPipeline,
    validate_parsed_fields,
)
from job_intelligence.storage.pipeline_schema import ensure_pipeline_schema
from job_intelligence.support.rate_limiter import RateLimits, TokenRateLimiter
from core.models import Job
from shared.base import Base


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = Session(engine)
    ensure_pipeline_schema(session)
    yield session
    session.close()


class FakeFetcher:
    def __init__(self, html):
        self.html = html
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        return self.html


class FakeClient:
    def __init__(self, mode="valid"):
        self.mode = mode
        self.calls = []

    def complete_json(self, system_prompt, user_prompt):
        jobs_json = user_prompt.split("Jobs: ", 1)[1]
        jobs = json.loads(jobs_json)["jobs"]
        self.calls.append((system_prompt, jobs))
        if self.mode == "bad" or (self.mode == "bad_batch" and len(jobs) > 1):
            return '{"results": []}'
        results = []
        for item in jobs:
            source = item.get("parsed_fields") or {}
            fallback_text = item.get("cleaned_page_text") or ""
            results.append({
                "job_id": item["job_id"],
                "title": source.get("title") or "Fallback Engineer",
                "company": source.get("company") or "Fallback Company",
                "description": source.get("description") or (fallback_text + " role details " * 20),
                "location": {"city": "Pune", "state": None, "country": None},
                "location_text": source.get("location"),
                "salary": source.get("salary"),
                "experience_text": source.get("experience"),
                "category": "Backend",
                "role": "Backend Engineer",
                "seniority": "Mid",
                "employment_type": "Full Time",
                "work_mode": "Remote",
                "education": None,
                "experience": None,
                "skills": [{"name": "Python", "category": "Backend"}],
                "tags": ["Backend"],
                "parser_selectors": {"title": "h1", "description": "main"},
            })
        return json.dumps({
            "results": {str(result["job_id"]): result for result in results}
        })


def add_job(db, index, url=None):
    job = Job(
        title=f"Stored Job {index}",
        company="Stored Company",
        description="Stored description " * 12,
        url=url or f"https://example.com/job/{index}",
        source="test",
        discovered_at=datetime.now().astimezone(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def jsonld_html(title="Platform Engineer", company="Example Ltd"):
    description = "Build reliable backend services and collaborate with product teams. " * 4
    return (
        '<script type="application/ld+json">'
        + json.dumps({
            "@type": "JobPosting",
            "title": title,
            "description": description,
            "hiringOrganization": {"name": company},
            "jobLocation": {"address": {"addressLocality": "Pune"}},
        })
        + "</script>"
    )


def pipeline(db, tmp_path, fetcher, client):
    return JobDescriptionPipeline(
        db,
        fetcher=fetcher,
        client=client,
        rate_limiter=TokenRateLimiter(RateLimits(100, 100, 100000, 1000000)),
        sleeper=lambda _: None,
        html_dir=tmp_path / "html",
        parser_dir=tmp_path / "parsers",
    )


def test_schema_upgrade_is_idempotent(db):
    ensure_pipeline_schema(db)
    columns = {column["name"] for column in inspect(db.get_bind()).get_columns("jobs")}
    assert {
        "jd_pipeline_status", "raw_html_path", "parse_method", "parser_version",
        "source_site", "fetched_at", "parsed_at", "retry_count", "failed_stage",
        "error_message", "last_error",
    } <= columns


def test_schema_upgrade_backfills_completed_pipeline_metadata(db):
    job = add_job(db, 101)
    db.execute(
        text(
            "UPDATE jobs SET jd_pipeline_status = 'completed', parse_method = 'llm', "
            "fetched_at = CURRENT_TIMESTAMP WHERE id = :job_id"
        ),
        {"job_id": job.id},
    )
    db.commit()
    ensure_pipeline_schema(db)
    row = db.execute(
        text("SELECT parser_version, parsed_at FROM jobs WHERE id = :job_id"),
        {"job_id": job.id},
    ).one()
    assert row.parser_version == "llm-fallback-1"
    assert row.parsed_at is not None


def test_fetch_parse_and_resume_never_refetches(db, tmp_path):
    job = add_job(db, 1)
    fetcher = FakeFetcher(jsonld_html())
    client = FakeClient()
    worker = pipeline(db, tmp_path, fetcher, client)

    item = worker._prepare(job.id)
    meta = worker._meta(job.id)
    assert item["fallback"] is False
    assert meta["jd_pipeline_status"] == "parsed"
    assert meta["raw_html_path"]
    assert Path(meta["raw_html_path"]).read_text(encoding="utf-8") == fetcher.html

    worker._prepare(job.id)
    assert len(fetcher.calls) == 1
    assert "<script" not in client.calls[0][1][0]["parsed_fields"]["description"] if client.calls else True


def test_run_completes_and_persists_structured_fields(db, tmp_path):
    job = add_job(db, 2)
    worker = pipeline(db, tmp_path, FakeFetcher(jsonld_html()), FakeClient())
    report = worker.process_jobs([job.id])
    meta = worker._meta(job.id)
    db.refresh(job)

    assert report["completed"] == 1, meta["error_message"]
    assert meta["jd_pipeline_status"] == "completed"
    assert meta["parse_method"] == "script"
    assert job.title == "Platform Engineer"
    assert job.analysis_status == "completed"
    assert "<" not in job.description


def test_invalid_script_parse_uses_cleaned_text_llm_fallback(db, tmp_path):
    job = add_job(db, 3)
    html = "<html><nav>Nav noise</nav><main>" + "Useful job information. " * 30 + "</main></html>"
    fetcher = FakeFetcher(html)
    client = FakeClient()
    worker = pipeline(db, tmp_path, fetcher, client)

    report = worker.process_jobs([job.id])
    meta = worker._meta(job.id)
    assert report["completed"] == 1
    assert meta["parse_method"] == "llm"
    assert meta["parser_version"].startswith("llm-selector-")
    sent = json.dumps(client.calls[0][1])
    assert "<html>" not in sent
    assert "Nav noise" not in sent


def test_fallback_uses_existing_title_and_company_when_model_omits_them(db, tmp_path):
    worker = pipeline(db, tmp_path, FakeFetcher(""), FakeClient())
    fields, _ = worker._validate_model_result(
        {
            "job_id": 88,
            "title": None,
            "company": None,
            "description": None,
            "category": "Backend",
            "skills": [],
            "tags": [],
        },
        {
            "job_id": 88,
            "url": "https://example.com/job/88",
            "title": "Stored Engineer",
            "company": "Stored Company",
            "fallback": True,
            "fallback_text": "Backend engineering role. " * 8,
        },
    )
    assert fields["title"] == "Stored Engineer"
    assert fields["company"] == "Stored Company"
    assert fields["description"].startswith("Backend engineering role.")


def test_fractional_experience_is_preserved_as_raw_text(db, tmp_path):
    worker = pipeline(db, tmp_path, FakeFetcher(""), FakeClient())
    _, analysis = worker._validate_model_result(
        {
            "job_id": 89,
            "title": "Engineer",
            "company": "Example Co",
            "description": "Backend engineering role. " * 8,
            "category": "Backend",
            "experience": {
                "min_years": 0.5,
                "max_years": 2.5,
                "requirement": "required",
                "raw_text": "6 months to 2.5 years",
            },
            "skills": [],
            "tags": [],
        },
        {"job_id": 89, "url": "https://example.com/job/89", "fallback": False},
    )
    assert analysis["experience"]["min_years"] is None
    assert analysis["experience"]["max_years"] is None
    assert analysis["experience"]["raw_text"] == "6 months to 2.5 years"


def test_failed_llm_records_stage_and_retry_count(db, tmp_path):
    job = add_job(db, 4)
    worker = pipeline(db, tmp_path, FakeFetcher(jsonld_html()), FakeClient("bad"))
    report = worker.process_jobs([job.id])
    meta = worker._meta(job.id)
    assert report["failed"] == 1
    assert meta["jd_pipeline_status"] == "failed"
    assert meta["failed_stage"] == "llm"
    assert meta["retry_count"] == 1
    assert meta["error_message"]


def test_batch_validation_failure_retries_as_single_jobs(db, tmp_path, monkeypatch):
    from job_intelligence.support.pipeline_config import PipelineConfig

    monkeypatch.setattr(PipelineConfig, "MAX_BATCH_JOBS", 3)
    jobs = [add_job(db, index) for index in range(5, 7)]
    client = FakeClient("bad_batch")
    worker = pipeline(db, tmp_path, FakeFetcher(jsonld_html()), client)
    report = worker.process_jobs([job.id for job in jobs])

    assert report["completed"] == 2, [worker._meta(job.id)["error_message"] for job in jobs]
    assert [len(call[1]) for call in client.calls] == [2, 1, 1]


def test_input_validation_rejects_missing_required_fields():
    with pytest.raises(ValueError, match="title"):
        validate_parsed_fields({"title": "", "company": "Acme", "description": "x"}, "https://example.com/job")
    with pytest.raises(ValueError, match="valid HTTP"):
        validate_parsed_fields(
            {"title": "Engineer", "company": "Acme", "description": "Build systems. " * 5},
            "javascript:alert(1)",
        )


def test_rate_limiter_tracks_rolling_tokens_and_waits():
    now = [100.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    limiter = TokenRateLimiter(
        RateLimits(rpm=3, rpd=10, tpm=10, tpd=100),
        clock=lambda: now[0],
        sleeper=sleep,
    )
    limiter.reserve(7)
    limiter.reserve(4)
    assert sleeps
    assert limiter.tokens_used_today == 11


def test_batch_splitting_respects_token_budget(db, tmp_path, monkeypatch):
    from job_intelligence.support.pipeline_config import PipelineConfig
    from job_intelligence.support.rate_limiter import estimate_tokens
    from job_intelligence.pipeline import PIPELINE_SYSTEM_PROMPT, build_pipeline_prompt

    monkeypatch.setattr(PipelineConfig, "MAX_BATCH_TOKENS", 1800)
    monkeypatch.setattr(PipelineConfig, "MAX_BATCH_JOBS", 3)
    worker = pipeline(db, tmp_path, FakeFetcher(""), FakeClient())
    items = [
        {
            "job_id": index,
            "url": f"https://example.com/{index}",
            "fields": {"description": "Backend engineering responsibilities. " * 1000},
            "fallback": False,
        }
        for index in range(3)
    ]

    batches = worker._batches(items)
    assert len(batches) > 1
    for batch in batches:
        prompt = build_pipeline_prompt(
            [worker._prompt_item(item) for item in batch], fallback=False
        )
        assert estimate_tokens(PIPELINE_SYSTEM_PROMPT + prompt) <= 1800


def test_retry_after_is_honored(db, tmp_path, monkeypatch):
    from job_intelligence.support.pipeline_config import PipelineConfig

    monkeypatch.setattr(PipelineConfig, "MAX_RETRIES", 2)
    worker = pipeline(db, tmp_path, FakeFetcher(""), FakeClient())
    delays = []

    class RetryClient:
        def __init__(self):
            self.calls = 0

        def complete_json(self, system_prompt, user_prompt):
            self.calls += 1
            if self.calls == 1:
                error = RuntimeError("rate limited")
                error.status_code = 429
                error.retry_after = "2"
                raise error
            return "{}"

    client = RetryClient()
    worker.client = client
    worker.sleeper = delays.append
    assert worker._call("small prompt") == "{}"
    assert client.calls == 2
    assert delays == [2.0]
    assert worker.request_count == 2


def test_daily_limit_uses_failover_client(db, tmp_path):
    class RecordingClient:
        def __init__(self):
            self.calls = 0

        def complete_json(self, system_prompt, user_prompt):
            self.calls += 1
            return "{}"

    primary = RecordingClient()
    failover = RecordingClient()
    worker = JobDescriptionPipeline(
        db,
        fetcher=FakeFetcher(""),
        client=primary,
        failover_client=failover,
        rate_limiter=TokenRateLimiter(RateLimits(10, 10, 1, 1)),
        sleeper=lambda _: None,
        html_dir=tmp_path / "html",
        parser_dir=tmp_path / "parsers",
    )

    assert worker._call("a prompt") == "{}"
    assert primary.calls == 0
    assert failover.calls == 1


def test_parser_configs_keep_versioned_files(tmp_path):
    from job_intelligence.parsing import ParserRegistry

    registry = ParserRegistry(tmp_path)
    first = registry.save_config("jobs.example.com", {"title": "h1"})
    second = registry.save_config("jobs.example.com", {"title": "h1.job-title"})

    assert first != second
    assert first.exists() and second.exists()
    loaded = ParserRegistry(tmp_path).resolve("https://jobs.example.com/role")
    assert loaded.version == second.stem
