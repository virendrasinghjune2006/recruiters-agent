import json
import random
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import text
from sqlalchemy.orm import Session

from job_intelligence.contracts.contract import validate_analysis_payload
from job_intelligence.contracts.schema import AnalyzerResponseError, parse_model_results
from job_intelligence.parsing import ParserRegistry
from job_intelligence.parsing.html_cleaner import clean_html_text
from job_intelligence.providers.llm import create_client
from job_intelligence.stages.fetch import Fetcher, PersistentChromeFetcher
from job_intelligence.stages.parse import (
    PageAccessBlocked,
    parse_job_html,
    validate_parsed_fields,
)
from job_intelligence.stages.persist import apply_job_description
from job_intelligence.stages.structure import (
    PIPELINE_SYSTEM_PROMPT,
    PipelineResultSchema,
    build_pipeline_prompt,
)
from job_intelligence.storage.pipeline_schema import ensure_pipeline_schema
from job_intelligence.storage.service import JobIntelligenceService
from job_intelligence.support.pipeline_config import PipelineConfig
from job_intelligence.support.rate_limiter import (
    DailyLimitReached,
    RateLimits,
    TokenRateLimiter,
    estimate_tokens,
)
from core.models import Job


PIPELINE_STATUSES = (
    "pending",
    "html_fetched",
    "parsed",
    "processing",
    "completed",
    "failed",
)
PARSER_VERSION = "builtin-1"
def _domain(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


class JobDescriptionPipeline:
    def __init__(
        self,
        db: Session,
        *,
        fetcher: Fetcher | None = None,
        registry: ParserRegistry | None = None,
        client=None,
        failover_client=None,
        fallback_model_client=None,
        rate_limiter: TokenRateLimiter | None = None,
        sleeper=time.sleep,
        html_dir: str | Path | None = None,
        parser_dir: str | Path | None = None,
    ):
        self.db = db
        ensure_pipeline_schema(db)
        root = Path(__file__).resolve().parent
        self.html_dir = (
            Path(html_dir)
            if html_dir is not None
            else Path(PipelineConfig.HTML_DIR)
            if PipelineConfig.HTML_DIR
            else root / "jd_files"
        )
        parser_dir = (
            Path(parser_dir)
            if parser_dir is not None
            else Path(PipelineConfig.PARSER_DIR)
            if PipelineConfig.PARSER_DIR
            else root / "parser_configs"
        )
        self.fetcher = fetcher or PersistentChromeFetcher()
        self.registry = registry or ParserRegistry(parser_dir)
        self.client = client or create_client(PipelineConfig.PROVIDER)
        self.failover_client = failover_client
        self.fallback_model_client = fallback_model_client or (
            client
            if client is not None
            else create_client(PipelineConfig.PROVIDER, fallback=True)
        )
        self.primary_limiter = rate_limiter or self._new_limiter()
        self.failover_limiter = self._new_limiter()
        self.sleeper = sleeper
        self.token_usage = 0
        self.request_count = 0

    @staticmethod
    def _new_limiter() -> TokenRateLimiter:
        return TokenRateLimiter(
            RateLimits(
                rpm=PipelineConfig.RPM,
                rpd=PipelineConfig.RPD,
                tpm=PipelineConfig.TPM,
                tpd=PipelineConfig.TPD,
            )
        )

    def _meta(self, job_id: int) -> dict | None:
        row = self.db.execute(
            text("SELECT * FROM jobs WHERE id = :job_id"),
            {"job_id": job_id},
        ).mappings().first()
        return dict(row) if row else None

    def _update(self, job_id: int, **values) -> None:
        allowed = {
            "jd_pipeline_status", "raw_html_path", "parse_method", "parser_version",
            "source_site", "fetched_at", "parsed_at", "retry_count", "failed_stage",
            "error_message", "last_error",
        }
        if not values or values.keys() - allowed:
            raise ValueError("Unsupported pipeline metadata field.")
        assignments = ", ".join(f"{key} = :{key}" for key in values)
        self.db.execute(
            text(f"UPDATE jobs SET {assignments} WHERE id = :job_id"),
            {**values, "job_id": job_id},
        )
        self.db.commit()

    def _fetch(self, job: Job, meta: dict, *, force: bool) -> dict:
        status = meta["jd_pipeline_status"]
        retry_fetch = status == "failed" and meta.get("failed_stage") == "fetch"
        # Jobs extracted from alert-email cards carry jd_fetch_status='partial':
        # their card fields may be incomplete (e.g. no company). The real page
        # fetch completes the JD body, so re-fetch those too.
        incomplete_partial = (
            meta.get("jd_fetch_status") == "partial"
            and (not job.company or not job.description)
        )
        if (
            status not in ("pending", "html_fetched")
            and not force
            and not retry_fetch
            and not incomplete_partial
        ):
            return meta

        html = self.fetcher.fetch(job.url)
        self.html_dir.mkdir(parents=True, exist_ok=True)
        path = (self.html_dir / f"{job.id}.html").resolve()
        temporary = path.with_suffix(".html.tmp")
        temporary.write_text(html, encoding="utf-8")
        temporary.replace(path)
        self._update(
            job.id,
            jd_pipeline_status="html_fetched",
            raw_html_path=str(path),
            source_site=_domain(job.url),
            fetched_at=datetime.now().astimezone(),
            failed_stage=None,
            error_message=None,
            last_error=None,
        )
        return self._meta(job.id)

    def _prepare(self, job_id: int, *, force_fetch: bool = False) -> dict | None:
        job = self.db.get(Job, job_id)
        meta = self._meta(job_id)
        if not job or not meta:
            return None

        try:
            meta = self._fetch(job, meta, force=force_fetch)
        except Exception as exc:
            self._record_failure(job_id, "fetch", exc)
            return None

        if meta["jd_pipeline_status"] == "completed":
            return None
        if meta["jd_pipeline_status"] == "parsed":
            fields = {
                "title": job.title,
                "company": job.company,
                "description": job.description,
                "location": job.location,
                "salary": job.salary,
                "experience": job.experience,
            }
            return {"job_id": job.id, "url": job.url, "fields": fields, "fallback": False}

        raw_path = meta.get("raw_html_path")
        if not raw_path:
            self._record_failure(job_id, "parse", "Fetched HTML path is missing.")
            return None
        try:
            raw_html = Path(raw_path).read_text(encoding="utf-8")
        except OSError as exc:
            self._record_failure(job_id, "parse", f"Stored HTML is unavailable: {exc}")
            return None

        parser = self.registry.resolve(job.url)
        try:
            fields = parse_job_html(raw_html, job.url, parser)
        except PageAccessBlocked as exc:
            self._record_failure(job_id, "fetch", exc)
            return None
        except Exception as exc:
            cleaned = clean_html_text(raw_html, max_tokens=PipelineConfig.MAX_JD_TOKENS)
            if not cleaned:
                self._record_failure(job_id, "parse", exc)
                return None
            self._update(job_id, jd_pipeline_status="processing")
            return {
                "job_id": job.id,
                "url": job.url,
                "title": job.title,
                "company": job.company,
                "fallback_text": cleaned,
                "parse_error": str(exc),
                "fallback": True,
            }

        apply_job_description(job, fields)
        self.db.commit()
        self._update(
            job_id,
            jd_pipeline_status="parsed",
            parse_method="script",
            parser_version=parser.version,
            source_site=_domain(job.url),
            parsed_at=datetime.now().astimezone(),
            failed_stage=None,
            error_message=None,
            last_error=None,
        )
        return {"job_id": job.id, "url": job.url, "fields": fields, "fallback": False}

    def _prompt_item(self, item: dict) -> dict:
        if item["fallback"]:
            return {
                "job_id": item["job_id"],
                "url": item["url"],
                "title_hint": item.get("title"),
                "company_hint": item.get("company"),
                "cleaned_page_text": item["fallback_text"],
            }
        return {
            "job_id": item["job_id"],
            "url": item["url"],
            "parsed_fields": item["fields"],
        }

    def _batches(self, items: list[dict]) -> list[list[dict]]:
        batches = []
        current = []
        for item in items:
            candidate = current + [item]
            if current and bool(current[0]["fallback"]) != bool(item["fallback"]):
                batches.append(current)
                current = [item]
                continue
            fallback = bool(candidate[0]["fallback"])
            prompt = build_pipeline_prompt(
                [self._prompt_item(value) for value in candidate],
                fallback=fallback,
            )
            cost = estimate_tokens(PIPELINE_SYSTEM_PROMPT + prompt)
            if current and (
                len(candidate) > PipelineConfig.MAX_BATCH_JOBS
                or cost > PipelineConfig.MAX_BATCH_TOKENS
            ):
                batches.append(current)
                current = [item]
            else:
                current = candidate
            if estimate_tokens(
                PIPELINE_SYSTEM_PROMPT
                + build_pipeline_prompt(
                    [self._prompt_item(value) for value in current],
                    fallback=bool(current[0]["fallback"]),
                )
            ) > PipelineConfig.MAX_BATCH_TOKENS:
                # Last-resort bound: never exceed the configured prompt budget.
                if current[0]["fallback"]:
                    item["fallback_text"] = clean_html_text(
                        item["fallback_text"],
                        max_tokens=max(PipelineConfig.MAX_BATCH_TOKENS - 1000, 1),
                    )
                else:
                    item["fields"]["description"] = clean_html_text(
                        item["fields"]["description"],
                        max_tokens=max(PipelineConfig.MAX_BATCH_TOKENS - 1000, 1),
                    )
        if current:
            batches.append(current)
        return batches

    def _call(self, prompt: str, *, fallback: bool = False) -> str:
        tokens = estimate_tokens(PIPELINE_SYSTEM_PROMPT + prompt)
        preferred = self.fallback_model_client if fallback else self.client
        clients = [(preferred, self.primary_limiter)]
        if self.failover_client is not None:
            clients.append((self.failover_client, self.failover_limiter))
        elif PipelineConfig.FAILOVER_PROVIDER:
            clients.append((create_client(PipelineConfig.FAILOVER_PROVIDER, fallback=True), self.failover_limiter))

        last_error = None
        for client, limiter in clients:
            for attempt in range(PipelineConfig.MAX_RETRIES):
                try:
                    limiter.reserve(tokens)
                    self.token_usage += tokens
                    self.request_count += 1
                    result = client.complete_json(PIPELINE_SYSTEM_PROMPT, prompt)
                    return result
                except DailyLimitReached as exc:
                    last_error = exc
                    break
                except Exception as exc:
                    last_error = exc
                    status_code = getattr(exc, "status_code", None)
                    retry_after = getattr(exc, "retry_after", None)
                    if retry_after is None:
                        response = getattr(exc, "response", None)
                        headers = getattr(response, "headers", {}) or {}
                        retry_after = headers.get("retry-after")
                    if status_code != 429 and "429" not in str(exc):
                        break
                    delay = (
                        float(retry_after)
                        if retry_after is not None
                        else min(60.0, 2**attempt + random.uniform(0, 1))
                    )
                    self.sleeper(max(delay, 0))
        raise RuntimeError(f"All configured JD LLM providers failed: {last_error}")

    def _validate_model_result(self, result: dict, item: dict) -> tuple[dict, dict]:
        try:
            result = PipelineResultSchema.model_validate(result).model_dump()
        except Exception as exc:
            raise ValueError(f"Model result does not match the structured schema: {exc}") from exc
        if result.get("job_id") != item["job_id"]:
            raise ValueError("Model result is missing the exact input job_id.")

        if isinstance(result.get("location"), str):
            result["location_text"] = result.get("location_text") or result["location"]
            result["location"] = None
        if isinstance(result.get("education"), str):
            result["education"] = None
        if isinstance(result.get("experience"), str):
            result["experience"] = {
                "min_years": None,
                "max_years": None,
                "requirement": None,
                "raw_text": result["experience"],
            }
        if isinstance(result.get("experience"), dict):
            for bound in ("min_years", "max_years"):
                value = result["experience"].get(bound)
                if isinstance(value, float):
                    result["experience"][bound] = (
                        int(value) if value.is_integer() else None
                    )
        skills = result.get("skills")
        if isinstance(skills, str):
            skills = [name.strip() for name in skills.split(",") if name.strip()]
        result["skills"] = [
            {"name": skill, "category": None}
            if isinstance(skill, str)
            else skill
            for skill in (skills or [])
        ]
        tags = result.get("tags")
        result["tags"] = (
            [tag.strip() for tag in tags.split(",") if tag.strip()]
            if isinstance(tags, str)
            else tags or []
        )

        source_fields = item.get("fields", {})
        if item.get("fallback") and item.get("fallback_text"):
            source_fields = {
                **source_fields,
                "description": item["fallback_text"],
            }
        pipeline_fields = {
            key: result.get(key)
            or source_fields.get(key)
            or item.get(key)
            for key in ("title", "company", "description", "salary")
        }
        pipeline_fields["location"] = (
            result.get("location_text") or source_fields.get("location")
        )
        pipeline_fields["experience"] = (
            result.get("experience_text") or source_fields.get("experience")
        )
        fields = validate_parsed_fields(pipeline_fields, item["url"])

        valid, invalid = validate_analysis_payload({"results": [result]})
        if invalid or len(valid) != 1:
            raise ValueError(invalid[0]["error"] if invalid else "Invalid structured result.")
        return fields, valid[0]

    def _process_batch(self, items: list[dict]) -> None:
        for item in items:
            self._update(item["job_id"], jd_pipeline_status="processing")
        fallback = bool(items[0]["fallback"])
        prompt = build_pipeline_prompt(
            [self._prompt_item(item) for item in items], fallback=fallback
        )
        try:
            validated = self._extract_validated(
                self._call(prompt, fallback=fallback), items
            )
        except Exception as exc:
            if len(items) > 1:
                for item in items:
                    self._process_batch([item])
                return
            self._record_failure(items[0]["job_id"], "llm", exc)
            return

        # Small models sometimes drop the intelligence block (skills /
        # tags / category / seniority) for individual jobs inside a batch
        # while still returning well-formed fields. Re-ask those jobs one
        # at a time and keep whichever result carries more structure.
        validated = self._retry_empty_intelligence(validated)

        for item, fields, analysis, raw_result in validated:
            job = self.db.get(Job, item["job_id"])
            if not job:
                self._record_failure(item["job_id"], "llm", "Job disappeared before persistence.")
                continue
            apply_job_description(job, fields)
            self.db.commit()

            report = JobIntelligenceService(self.db).submit_analysis({"results": [analysis]})
            if report["failed"]:
                self._record_failure(item["job_id"], "llm", report["failed"][0]["error"])
                continue

            parser_version = self._save_suggested_parser(item, raw_result)
            current = self._meta(item["job_id"])
            self._update(
                item["job_id"],
                jd_pipeline_status="completed",
                parse_method="llm" if item["fallback"] else current["parse_method"],
                parser_version=(
                    parser_version
                    or ("llm-fallback-1" if item["fallback"] else current["parser_version"])
                ),
                parsed_at=current["parsed_at"] or datetime.now().astimezone(),
                failed_stage=None,
                error_message=None,
                last_error=None,
            )

    def _extract_validated(
        self, raw_response: str, items: list[dict]
    ) -> list[tuple[dict, dict, dict, dict]]:
        """Parse a raw LLM response into validated
        (item, fields, analysis, raw_result) tuples, one per input job."""
        try:
            keyed_payload = json.loads(raw_response)
        except (TypeError, json.JSONDecodeError):
            keyed_payload = None
        if isinstance(keyed_payload, dict) and isinstance(keyed_payload.get("results"), dict):
            keyed_results = []
            for job_id, result in keyed_payload["results"].items():
                if not isinstance(result, dict):
                    raise ValueError(f"Result for job_id {job_id} must be an object.")
                expected_id = int(job_id) if str(job_id).isdigit() else job_id
                if result.get("job_id") not in (None, expected_id):
                    raise ValueError("Keyed result job_id does not match its object key.")
                keyed_results.append({**result, "job_id": expected_id})
            response = {"results": keyed_results}
        else:
            response = parse_model_results(raw_response)
        results = response["results"]
        by_id = {
            result.get("job_id"): result
            for result in results
            if isinstance(result, dict)
        }
        if len(by_id) != len(items) or any(item["job_id"] not in by_id for item in items):
            raise ValueError("Batch response did not contain exactly one result per job_id.")
        return [
            (item, *self._validate_model_result(by_id[item["job_id"]], item),
             by_id[item["job_id"]])
            for item in items
        ]

    @staticmethod
    def _intelligence_is_empty(analysis: dict) -> bool:
        return not (
            analysis.get("skills")
            or analysis.get("tags")
            or analysis.get("category")
            or analysis.get("seniority")
        )

    def _retry_empty_intelligence(
        self, validated: list[tuple[dict, dict, dict, dict]]
    ) -> list[tuple[dict, dict, dict, dict]]:
        """Re-ask jobs whose batched analysis came back without any
        intelligence, one call per job. Keeps the original result when the
        retry is also empty (an honest JD may have nothing to extract)."""
        retried: list[tuple[dict, dict, dict, dict]] = []
        for entry in validated:
            item, fields, analysis = entry[0], entry[1], entry[2]
            if not self._intelligence_is_empty(analysis):
                retried.append(entry)
                continue
            fallback = bool(item["fallback"])
            try:
                single = self._extract_validated(
                    self._call(
                        build_pipeline_prompt(
                            [self._prompt_item(item)], fallback=fallback
                        ),
                        fallback=fallback,
                    ),
                    [item],
                )
            except Exception:
                single = None
            if single and not self._intelligence_is_empty(single[0][2]):
                retried.append(single[0])
            else:
                retried.append(entry)
        return retried

    def _save_suggested_parser(self, item: dict, result: dict) -> str | None:
        suggestions = result.get("parser_selectors")
        if not item["fallback"] or not isinstance(suggestions, dict):
            return None
        try:
            self.registry.save_config(_domain(item["url"]), suggestions)
        except (OSError, ValueError):
            return None
        return self.registry.resolve(item["url"]).version

    def _record_failure(self, job_id: int, stage: str, error) -> None:
        meta = self._meta(job_id)
        if not meta:
            return
        message = str(error)[:2000]
        self._update(
            job_id,
            jd_pipeline_status="failed",
            failed_stage=stage,
            error_message=message,
            last_error=message,
            retry_count=int(meta.get("retry_count") or 0) + 1,
        )

    def process_jobs(self, job_ids: list[int], *, force_fetch: bool = False) -> dict:
        ready = []
        counts = {"selected": len(job_ids), "completed": 0, "failed": 0, "llm_requests": 0}
        for job_id in job_ids:
            item = self._prepare(job_id, force_fetch=force_fetch)
            if item:
                ready.append(item)

        for batch in self._batches(ready):
            self._process_batch(batch)

        for job_id in job_ids:
            meta = self._meta(job_id)
            if meta and meta["jd_pipeline_status"] == "completed":
                counts["completed"] += 1
            elif meta and meta["jd_pipeline_status"] == "failed":
                counts["failed"] += 1
        counts["llm_requests"] = self.request_count
        counts["llm_tokens"] = self.token_usage
        return counts

    def fetch_jobs(self, job_ids: list[int], *, force: bool = False) -> dict:
        report = {"selected": len(job_ids), "fetched": 0, "failed": 0}
        for job_id in job_ids:
            job = self.db.get(Job, job_id)
            meta = self._meta(job_id)
            if not job or not meta:
                report["failed"] += 1
                continue
            previous_path = meta.get("raw_html_path")
            try:
                updated = self._fetch(job, meta, force=force)
                if updated and updated.get("raw_html_path") and (force or not previous_path):
                    report["fetched"] += 1
            except Exception as exc:
                self._record_failure(job_id, "fetch", exc)
                report["failed"] += 1
        return report

    def parse_jobs(self, job_ids: list[int]) -> dict:
        report = {
            "selected": len(job_ids),
            "parsed": 0,
            "fallback_required": 0,
            "failed": 0,
        }
        for job_id in job_ids:
            item = self._prepare(job_id)
            if item is None:
                meta = self._meta(job_id)
                if meta and meta["jd_pipeline_status"] == "failed":
                    report["failed"] += 1
                continue
            if item["fallback"]:
                self._update(job_id, jd_pipeline_status="html_fetched")
                report["fallback_required"] += 1
            else:
                report["parsed"] += 1
        return report

    def run_pending(self, limit: int | None = None) -> dict:
        ensure_pipeline_schema(self.db)
        self.db.commit()
        max_attempts = PipelineConfig.MAX_RETRIES
        statement = text(
            "SELECT id FROM jobs WHERE jd_pipeline_status IN "
            "('pending', 'html_fetched', 'parsed', 'processing', 'failed') "
            "AND (jd_pipeline_status != 'failed' OR retry_count < :max_attempts) "
            "ORDER BY id ASC"
            + (" LIMIT :limit" if limit else "")
        )
        params = {"max_attempts": max_attempts}
        if limit:
            params["limit"] = max(int(limit), 1)
        ids = [row[0] for row in self.db.execute(statement, params).all()]
        return self.process_jobs(ids)

    def reparse(self, *, site: str, parser_version: str | None = None) -> dict:
        ensure_pipeline_schema(self.db)
        statement = text(
            "SELECT id FROM jobs WHERE source_site = :site AND raw_html_path IS NOT NULL "
            "AND (:parser_version IS NULL OR parser_version = :parser_version) "
            "ORDER BY id"
        )
        ids = [
            row[0]
            for row in self.db.execute(
                statement,
                {"site": site.lower(), "parser_version": parser_version},
            ).all()
        ]
        for job_id in ids:
            self._update(
                job_id,
                jd_pipeline_status="html_fetched",
                parse_method=None,
                parsed_at=None,
                failed_stage=None,
                error_message=None,
            )
        return self.process_jobs(ids)

    def stats_by_site(self) -> list[dict]:
        ensure_pipeline_schema(self.db)
        rows = self.db.execute(
            text(
                "SELECT source_site, parse_method, jd_pipeline_status, COUNT(*) AS count "
                "FROM jobs GROUP BY source_site, parse_method, jd_pipeline_status "
                "ORDER BY source_site, parse_method, jd_pipeline_status"
            )
        ).mappings().all()
        return [dict(row) for row in rows]
