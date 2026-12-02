#!/usr/bin/env python3
"""
linkedin_monitor.py - sweep the LinkedIn feed for recruiter posts hiring
interns/freshers, pull out recruiter contacts, and feed the apply agent's
queue (in the hosted scraper DB via mcp_source.add_job, source=linkedin_post).

Runs inside the user's real Chrome (CDP port 9222, chrome_profile session -
LinkedIn cookie is already logged in there). If LinkedIn shows the login
wall, the run stops and asks the user to log in in that same Chrome window.

CLI:
    python integrations/linkedin_monitor.py --once           # one sweep, exit
    python integrations/linkedin_monitor.py --interval-hours 6   # keep sweeping (default once)

What counts as a hit (any of):
  - keyword post: intern|freshers|graduate|entry level|2024/2025/2026 batch|hiring
    with at least one skill/role keyword (python, web dev, react, ml, ...)
  - post contains a direct apply target: docs.google.com/forms, docs.google,
    airtable, forms.gle, mailto: or careers@ style email
Then for kept posts:
  - extract contacts (contact_share.extract_with_context)
  - register the link in the scraper DB as a queued job (telegram-equivalent
    priority is reserved for the user, so linkedin_post comes after telegram)
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent.resolve()
ROOT = HERE.parent
RUNTIME = ROOT / "runtime"
sys.path.insert(0, str(ROOT.resolve()))

from apply_agent import ensure_chrome                  # noqa: E402
from integrations.contact_share import extract_with_context  # noqa: E402
from integrations import mcp_source                    # noqa: E402

SEEN_FILE = RUNTIME / "linkedin_seen.json"
LOG = RUNTIME / "linkedin_monitor.jsonl"

# limit: how far we scroll per sweep, and how long we allow the whole sweep
MAX_SCROLLS = 12
SCROLL_PAUSE_MS = 1500
SWEEP_DEADLINE_S = 180

HIT_KEYWORDS = re.compile(
    r"\b(intern|internship|fresher|freshers|graduate|graduates|entry[\s\-]level|"
    r"entry[\s\-]level|"
    r"(?:batch|passout)\s*(?:of)?\s*20(2[4-9])\b|20(2[4-9])\s*batch|"
    r"hiring|we.{0,12}are hiring|immediate joiner|open role|open position|"
    r"looking for)\b", re.I)

ROLE_KEYWORDS = re.compile(
    r"\b(python|web\s*dev|frontend|backend|full[\s\-]stack|react|node|java|"
    r"javascript|android|flutter|data|analyst|ml|machine learning|ai|"
    r"developer|development|design|marketing|content|hr|finance|"
    r"operations|sales|qa|testing|php|django|sql)\b", re.I)

DIRECT_APPLY = re.compile(
    r"(docs\.google\.com/forms|docs\.google\.com|forms\.gle/|airtable\.com|"
    r"mailto:[\w.\-+]+@|[\w.\-+]+@[\w\-]+(?:\.[\w\-]+)+)", re.I)

LOGIN_WALL_TEXT = "sign in"


def load_seen():
    if SEEN_FILE.exists():
        try:
            return json.loads(SEEN_FILE.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {"post_ids": {}, "urls": {}}


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(seen, indent=1), encoding="utf-8")


def dbg(msg):
    print(f"[li] {msg}")


def find_feed_page(ctx):
    """The LinkedIn tab inside the user's Chromium, or None (caller opens one)."""
    for pg in ctx.pages:
        if pg.is_closed():
            continue
        try:
            if "linkedin.com" in pg.url:
                return pg
        except Exception:
            continue
    return None


def sweep(ctx):
    """One pass over the LinkedIn feed. Returns list of hit dicts."""
    page = find_feed_page(ctx)
    created_tab = False
    if page is None:
        page = ctx.new_page()
        created_tab = True
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded",
                  timeout=60000)
    else:
        # bring the existing feed up to the top so we don't just see old posts
        try:
            page.evaluate("window.scrollTo(0, 0)")
        except Exception:
            pass

    page.wait_for_timeout(4000)
    try:
        main_text = page.evaluate("document.body ? document.body.innerText : ''") or ""
    except Exception:
        main_text = ""
    if LOGIN_WALL_TEXT in main_text.lower() and "feed" not in page.url:
        dbg("LOGIN WALL - log in to LinkedIn in the open Chrome window "
            "(chrome_profile session) and rerun this script")
        if created_tab:
            try:
                page.close()
            except Exception:
                pass
        return None

    hits, seen_ids = [], set()
    start = time.time()
    for s in range(MAX_SCROLLS):
        posts = page.evaluate(
            """() => Array.from(document.querySelectorAll('div.feed-shared-update-v2'))
                 .map(card => {
                   const a = card.querySelector('a[href*="/posts/"], a[href*="activity:"], a[href*="/feed/update/"]');
                   const link = a ? a.href : '';
                   const more = card.querySelector('button[aria-label*="see more"], .see-more, button.feed-shared-inline-show-more-text__button');
                   const txt = (card.querySelector('.update-components-text') || card).innerText || '';
                   return { id: link || (txt||'').slice(0,60), text: txt, url: link,
                            author: (card.querySelector('.feed-shared-actor__name')||{}).innerText || '' };
                 })""") or []
        for p in posts:
            pid = p.get("id") or ""
            if not pid or pid in seen_ids:
                continue
            seen_ids.add(pid)
            text = p.get("text") or ""
            if not text.strip():
                continue
            if not (HIT_KEYWORDS.search(text) and
                    (ROLE_KEYWORDS.search(text) or DIRECT_APPLY.search(text))):
                continue
            hits.append({
                "id": pid[:160],
                "url": p.get("url") or "",
                "author": (p.get("author") or "").strip()[:80],
                "text": text[:4000],
            })
        if time.time() - start > SWEEP_DEADLINE_S:
            dbg("sweep time budget reached")
            break
        page.evaluate("window.scrollBy(0, window.innerHeight * 1.4)")
        page.wait_for_timeout(SCROLL_PAUSE_MS)
    if created_tab:
        try:
            page.close()
        except Exception:
            pass
    return hits


def post_job_url(hit):
    """URL to register for the queue. Prefer a direct form/email target in text,
    else the post URL itself (so run_round opens the post and applies from it)."""
    m = re.search(r"(https?://\S*(?:docs\.google\.com|forms\.gle|airtable)\S*)",
                  hit["text"], re.I)
    if m:
        u = m.group(1).rstrip(").,\"'")
        return u
    m = re.search(r"https?://\S+apply\S*", hit["text"], re.I)
    if m:
        return m.group(0).rstrip(").,\"'")
    return hit.get("url") or ""


def enqueue(hits, seen):
    """Register hits as_queued jobs; returns (added, skipped, contacts_found)."""
    added = skipped = contacts_n = 0
    for hit in hits:
        pid = hit["id"]
        if seen["post_ids"].get(pid):
            skipped += 1
            continue
        contacts = extract_with_context(hit["text"], judgement=True)
        if contacts["emails"] or contacts["phones"]:
            contacts_n += 1
        title = f"[LinkedIn] {hit['author'] or 'recruiter post'}"
        url = post_job_url(hit)
        if seen["urls"].get(url):
            if seen["urls"][url] != pid:
                skipped += 1   # different post but already queued link
                continue
        res = mcp_source.add_job(
            title=title,
            url=url,
            company=hit["author"] or None,
            description=hit["text"][:6000],
            source="linkedin_post",
            external_job_id=pid,
        )
        if res.get("success"):
            added += 1
            seen["post_ids"][pid] = True
            if url:
                seen["urls"][url] = pid
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "post_id": pid, "url": url,
                    "author": hit["author"], "job_id": res.get("job_id"),
                    "contacts": contacts,
                }, ensure_ascii=False) + "\n")
            dbg(f"+ queued post by {hit['author'][:40]} -> job_id={res.get('job_id')}"
                f"{' (contacts found)' if contacts_n and contacts else ''}")
        else:
            dbg(f"x scraper rejected the post (dup?)")
            skipped += 1
    save_seen(seen)
    return added, skipped, contacts_n


def run(once=True, interval_hours=None):
    seen = load_seen()
    while True:
        with ensure_chrome() as ctx:
            dbg("LinkedIn sweep starting...")
            hits = sweep(ctx)
            if hits is None:                      # login wall
                return 2
            dbg(f"{len(hits)} candidate posts matched keywords")
            added, skipped, contacts_n = enqueue(hits, seen)
            dbg(f"sweep done: {added} added, {skipped} skipped, "
                f"{contacts_n} had contacts")
        if once:
            return 0
        time.sleep(max(1, interval_hours) * 3600)


def main():
    ap = argparse.ArgumentParser(description="LinkedIn feed -> agent queue")
    ap.add_argument("--once", action="store_true", default=True)
    ap.add_argument("--interval-hours", type=float, default=None,
                    help="keep sweeping forever at this cadence")
    args = ap.parse_args()
    once = args.interval_hours is None
    sys.exit(run(once=once, interval_hours=args.interval_hours))


if __name__ == "__main__":
    main()
