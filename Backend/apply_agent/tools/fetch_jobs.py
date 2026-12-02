#!/usr/bin/env python3
"""
fetch_jobs.py - pull unapplied job URLs from the running Recruiter Agent API.

The scraper API must be up (usually: run `uvicorn app:app --port 8000` in the
parent `Backend/` folder; see `GET /jobs` there).

Usage:
    python tools/fetch_jobs.py                      # pretty-print recent unapplied jobs
    python tools/fetch_jobs.py --limit 20 --out runtime/urls.txt
    python tools/fetch_jobs.py --source internshala --search "python"
    python tools/fetch_jobs.py --walkin             # only walk-in jobs (careful: usually needs a physical visit)

Then optionally feed the file to the agent:
    python apply_agent.py batch urls.txt
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request

API = "http://127.0.0.1:8000"


def get(path):
    with urllib.request.urlopen(f"{API}{path}", timeout=15) as r:
        return json.loads(r.read())


def jobs(search, source, limit, walkin_only):
    params = {"is_applied": "false", "page_size": min(max(limit, 1), 100)}
    if search:
        params["search"] = search
    if source:
        params["source"] = source
    if walkin_only:
        params["is_walkin"] = "true"
    res = get("/jobs?" + urllib.parse.urlencode(params))
    return res["items"], res["total"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--search", help="text search in title/company/location/description")
    ap.add_argument("--source", help="e.g. internshala / indeed")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--out", help="write one URL per line to this file (for batch)")
    ap.add_argument("--walkin", action="store_true")
    args = ap.parse_args()

    try:
        items, total = jobs(args.search, args.source, args.limit, args.walkin)
    except Exception as e:
        sys.exit(f"Cannot reach the scraper API at {API}: {e}\n"
                 "Start it first:  uvicorn app:app --port 8000  (from the Backend folder)")

    if not items:
        print(f"No unapplied jobs matched ({total} total in DB).")
        return

    print(f"{len(items)} of {total} unapplied jobs:\n")
    for j in items:
        if not j["url"]:
            continue
        print(f'  [{j["id"]}] {j["title"]} - {j["company"] or "?"} ({j["source"]})')
        print(f"        {j['url']}")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for j in items:
                if j["url"]:
                    f.write(j["url"] + "\n")
        print(f"\n=> wrote {sum(1 for j in items if j['url'])} URLs to {args.out}")


if __name__ == "__main__":
    main()
