import argparse
import json
import time

from sqlalchemy import text

from job_intelligence.pipeline import JobDescriptionPipeline
from job_intelligence.storage.pipeline_schema import ensure_pipeline_schema
from shared.db import SessionLocal


def _ids(db, status: str, limit: int | None = None) -> list[int]:
    statement = (
        "SELECT id FROM jobs WHERE jd_pipeline_status = :status ORDER BY id"
        + (" LIMIT :limit" if limit else "")
    )
    params = {"status": status}
    if limit:
        params["limit"] = max(limit, 1)
    return [row[0] for row in db.execute(text(statement), params).all()]


def _fetch_ids(db, limit: int | None = None) -> list[int]:
    statement = (
        "SELECT id FROM jobs WHERE jd_pipeline_status = 'pending' "
        "OR (jd_pipeline_status = 'failed' AND failed_stage = 'fetch') "
        "ORDER BY id"
        + (" LIMIT :limit" if limit else "")
    )
    params = {"limit": max(limit, 1)} if limit else {}
    return [row[0] for row in db.execute(text(statement), params).all()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="JD fetch, parse, and structuring worker")
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="Fetch pending job pages into local HTML files")
    fetch.add_argument("--limit", type=int)
    fetch.add_argument("--force", action="store_true", help="Refetch even if HTML is stored")

    parse = commands.add_parser("parse", help="Parse already-fetched HTML")
    parse.add_argument("--limit", type=int)

    reparse = commands.add_parser("reparse", help="Reparse stored HTML for a source site")
    reparse.add_argument("--site", required=True)
    reparse.add_argument("--parser-version")

    worker = commands.add_parser("run-worker", help="Resume all eligible pipeline jobs")
    worker.add_argument("--limit", type=int)
    worker.add_argument("--watch", action="store_true", help="Keep polling for new/retryable jobs")
    worker.add_argument("--interval-seconds", type=int, default=900)
    commands.add_parser("stats", help="Show pipeline counts grouped by site, method, and status")

    args = parser.parse_args(argv)
    with SessionLocal() as db:
        ensure_pipeline_schema(db)
        pipeline = JobDescriptionPipeline(db)

        if args.command == "run-worker":
            while True:
                report = pipeline.run_pending(args.limit)
                print(json.dumps(report, indent=2, default=str))
                if not args.watch:
                    break
                db.expire_all()
                time.sleep(max(args.interval_seconds, 1))
        elif args.command == "reparse":
            report = pipeline.reparse(site=args.site, parser_version=args.parser_version)
        elif args.command == "stats":
            report = pipeline.stats_by_site()
        elif args.command == "fetch":
            ids = _fetch_ids(db, args.limit)
            if args.force:
                ids = [row[0] for row in db.execute(text("SELECT id FROM jobs ORDER BY id")).all()]
            report = pipeline.fetch_jobs(ids, force=args.force)
        else:
            ids = _ids(db, "html_fetched", args.limit)
            report = pipeline.parse_jobs(ids)

    if args.command != "run-worker":
        print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
