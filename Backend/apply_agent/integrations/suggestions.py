#!/usr/bin/env python3
"""
suggestions.py - Internshala "suggested internships" intake (Phase: worker
local, no DB imports).

Constraint (documented in docs/internshala_suggestions.md): whenever a job
finishes and Internshala shows "Recommended internships for you" in the
easy-apply modal, those detail links must be captured so a free parallel
worker can apply to them in the same run.

Engine side keeps DB-free: apply_agent only calls collect_suggestions(), which
appends rows to suggestions.jsonl. run_round then calls drain_push() after
each job, which pushes NEW rows into the scraper DB via the mcp_source
`add_job` MCP tool with source="suggestion" (dedup by URL, tracked in
_pushed.jsonl so the DB also ends up knowing these jobs exist - and
mark_job_applied semantics stay untouched for the real application record).
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent.resolve()
RUNTIME = HERE.parent / "runtime"
SUGGESTIONS = RUNTIME / "suggestions.jsonl"
PUSHED = RUNTIME / "_suggestions_pushed.jsonl"

# detail pages of interest (internships AND fresher jobs)
DETAIL_RE = re.compile(r"https://internshala\.com/(internship|job)/detail/[^\"'\s?#]+")


def collect_suggestions(page, origin_url=""):
    """Engine hook, called right before a successful tab closes.

    Scans the live page (usually the post-apply easy-apply modal showing
    'Recommended internships for you') for detail links and appends them.
    Never raises - suggestions are a bonus, not a requirement.
    """
    rows = []
    try:
        hrefs = page.evaluate(
            """() => [...document.querySelectorAll('a')].map(a => a.href)""")
        for u in hrefs:
            m = DETAIL_RE.match(u or "")
            if not m:
                continue
            u = m.group(0)
            if u == origin_url or u.rstrip("/") in origin_url:
                continue
            title, company = "", ""
            try:
                card = page.evaluate(
                    """(u) => {
                      const a = [...document.querySelectorAll('a')]
                        .find(x => (x.href||'').startsWith(u));
                      const box = a && a.closest('div[class*=card], div.individual_internship, .internship_meta_box');
                      return box ? box.innerText.slice(0, 200) : '';
                    }""", u)
                if card:
                    lines = [l.strip() for l in card.splitlines() if l.strip()]
                    if lines:
                        title = lines[0][:120]
                        company = lines[1][:120] if len(lines) > 1 else ""
            except Exception:
                pass
            rows.append({"url": u, "title": title, "company": company,
                         "origin": (origin_url or "")[:120]})
    except Exception:
        return rows
    if rows:
        seen = set()
        if SUGGESTIONS.exists():
            seen = {json.loads(l).get("url")
                    for l in SUGGESTIONS.read_text(encoding="utf-8-sig")
                    .splitlines() if l.strip()}
        new = [r for r in rows if r["url"] not in seen]
        if new:
            with SUGGESTIONS.open("a", encoding="utf-8") as f:
                for r in new:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return rows


def drain_push(verbose=print):
    """run_round hook: push collected-but-unpushed suggestions into the DB.

    Uses the mcp_source `add_job` tool (source="suggestion") so the scraper DB
    can distinguish where the job came from; pushed URLs are tracked in
    _suggestions_pushed.jsonl so nothing is added twice across rounds.
    Non-blocking on failure - suggestions are opportunistic.
    """
    if not SUGGESTIONS.exists():
        return 0
    done = set()
    if PUSHED.exists():
        done = {l.strip() for l in PUSHED.read_text(encoding="utf-8-sig")
                .splitlines() if l.strip()}
    pushed = 0
    for line in SUGGESTIONS.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        u = r.get("url")
        if not u or u in done:
            continue
        try:
            from integrations import mcp_source
            import time as _t
            mcp_source.call_tool("add_job", {
                "title": r.get("title") or "Suggested internship",
                "url": u,
                "company": r.get("company") or None,
                "description": "",
                "source": "suggestion",
            })
            PUSHED.open("a", encoding="utf-8").write(u + "\n")
            pushed += 1
            verbose(f"[suggestions] pushed to DB: {u[:80]}")
        except Exception as e:
            verbose(f"[suggestions] add_job failed for {u[:60]}: {e}")
            # keep in unpushed; next drain retries
    return pushed
