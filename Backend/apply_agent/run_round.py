#!/usr/bin/env python3
"""
run_round.py - one round of the apply agent.

Flow:
  0. preflight: scraper reachable (mcp_source), Chrome on CDP (auto-starts)
  1. pull the apply queue from the hosted scraper (user-submitted 'telegram'
     links first, then scraper-sourced jobs) - contact extraction happens here,
     before any browser driving
  2. skip links already in results.jsonl (the run history is the dedup ledger)
  3. respect DAILY_CAP (default 15) applied jobs + rounds per calendar day
  4. for each job, run run_application(...) tab-per-job (resume-if-open,
     close-on-success) with the chosen brain:
       --brain anthropic    LLM driver (needs ANTHROPIC_API_KEY)
       --brain instructor   offline file-protocol instructor (bridge_runs
                            state.json/action.json seq handshake; YOU or the
                            OpenCode session answers as the instructor)
  5. mark 'applied' in the scraper DB on submitted/duplicate/already_applied
  6. end-of-round summary (daily digest; per-job chatter stays in results.jsonl)

Usage:
    python run_round.py                          # dry run, instructor brain
    python run_round.py --submit                 # REAL submissions
    python run_round.py --brain anthropic        # LLM driver
    python run_round.py --source internshala     # only this platform this round
    python run_round.py --limit 3 --daily-cap 5  # small rounds
"""
import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent.resolve()
sys.path.insert(0, str(HERE.resolve()))

from apply_agent import (ensure_chrome, load_profile, log_result,  # noqa: E402
                         run_application)
import instructor_bridge as ib                                    # noqa: E402
from integrations import contact_share, mcp_source, suggestions    # noqa: E402

RESULTS = HERE / "runtime" / "results.jsonl"
DAILY_CAP_DEFAULT = int(os.environ.get("AGENT_DAILY_CAP", "15"))
MARK_APPLIED_STATUSES = ("submitted", "already_applied", "duplicate")
WORKERS = {  # worker-id -> platform it owns (docs/parallel_apply.md)
    "internshala": "internshala",
    "indeed": "indeed",
}


def dbg(msg):
    print(f"[round{';' + WORKER_TAG if WORKER_TAG else ''}] {msg}", flush=True)


WORKER_TAG = ""


# ------------------------------------------------------------------- preflight

def preflight():
    ok = True
    try:
        s = mcp_source.stats()
        dbg(f"scraper OK ({mcp_source.source_mode()}): {json.dumps(s)[:120]}")
    except Exception as e:
        dbg(f"SCRAPER UNREACHABLE: {e}")
        ok = False
    return ok


def already_done(url, force=False):
    """url present in results.jsonl = attempted before (the dedup ledger)."""
    if force:
        return False
    if not RESULTS.exists():
        return False
    try:
        u = (url or "").strip()
        with open(RESULTS, encoding="utf-8-sig") as f:
            for line in f:
                if line.strip() and json.loads(line).get("url", "").strip() == u:
                    return True
    except Exception:
        pass
    return False


def rounds_today():
    """(applied_today, attempted_today) from results.jsonl."""
    today = date.today().isoformat()
    applied = attempted = 0
    if RESULTS.exists():
        try:
            with open(RESULTS, encoding="utf-8-sig") as f:
                for line in f:
                    if not line.strip():
                        continue
                    r = json.loads(line)
                    if (r.get("ts") or "")[:10] == today:
                        attempted += 1
                        if r.get("status") in MARK_APPLIED_STATUSES:
                            applied += 1
        except Exception:
            pass
    return applied, attempted


# ------------------------------------------------------------------ the round

def run_round(brain="instructor", submit=False, source=None, limit=None,
              daily_cap=DAILY_CAP_DEFAULT, ids=None, worker_id=None,
              force=False):
    global WORKER_TAG
    if worker_id:
        WORKER_TAG = worker_id
        platform = WORKERS.get(worker_id.lower())
        if source is None and platform:
            source = platform            # each worker owns its platform
        ib.configure(worker_id, reset=True)   # bridge_runs/<worker-id>/
        dbg(f"worker up (platform={source or 'all platforms'}, "
            f"bridge=bridge_runs/{worker_id}/)")
    if not preflight():
        sys.exit("preflight failed - fix scraper connectivity first")

    profile = load_profile()
    queue = mcp_source.pull_queue(limit=2000)
    if ids:
        want = [int(x) for x in str(ids).replace(" ", "").split(",") if x]
        queue = [next(j for j in queue if j.get("id") == i)
                 for i in want if any(j.get("id") == i for j in queue)]
        dbg(f"explicit ids: {want}")
    if source:
        before = len(queue)
        queue = [j for j in queue
                 if (j.get("source") or "").lower() == source.lower()]
        dbg(f"source filter '{source}': {before} -> {len(queue)}")
    if not queue:
        dbg("queue is empty - nothing to do")
        return gather_summary([])

    cap_left = daily_cap - rounds_today()[1]
    if cap_left <= 0:
        dbg(f"daily cap {daily_cap} already reached today - stopping")
        return gather_summary([])
    # already-attempted links (results.jsonl) are dropped BEFORE the limit
    pending = [j for j in queue if force or not already_done(j.get("url") or "")]
    skipped_prior = len(queue) - len(pending)
    if skipped_prior:
        dbg(f"dropping {skipped_prior} previously-attempted link(s)")
    jobs = pending[:cap_left if limit is None else min(limit, cap_left)]

    dbg(f"queue: {len(queue)} | running {len(jobs)} this round "
        f"(cap_left={cap_left}, brain={brain}, submit={submit})")
    if not jobs:
        dbg("nothing new to run - everything already attempted/filtered")
        return gather_summary([])

    # decide_fn is built once; playbook=deterministic rules (default),
    # instructor=offline file protocol, anthropic=the LLM driver built
    # inside run_application's default path
    decide_fn = None
    if brain == "playbook":
        from brains.playbook import decide_fn as _pb
        decide_fn = lambda *a: _pb(*a)
    elif brain == "instructor":
        ib.install()
        decide_fn = lambda *a: ib.decide_fn(*a)
    results = []
    with ensure_chrome() as ctx:
        from apply_agent import consolidate_tabs
        consolidate_tabs(ctx)                # single-tab sweep (Phase 0.5)
        import anthropic
        client = anthropic.Anthropic() if brain == "anthropic" else None
        for job in jobs:
            url = (job.get("url") or "").strip()
            title = job.get("title") or "?"
            if not url:
                continue
            if already_done(url, force=force):
                dbg(f"skip (already in results.jsonl): {title[:50]}")
                continue
            # contact extraction + forwarding BEFORE any browser driving
            contacts = None
            jd_text = job.get("description") or ""
            if jd_text:
                contacts = contact_share.forward(job, jd_text, judgement=True)
                if contacts:
                    dbg(f"contacts extracted: {contacts}")
            dbg(f"--> job #{job.get('id')}: {title[:60]}")
            # per-job handshake reset: a job that timed out mid-bridge must
            # not leave a stale cursor/expect_seq that instant-needs_human's
            # the next job
            if brain == "instructor":
                ib.reset_job(worker_id=worker_id)
            t0 = time.time()
            try:
                status, summary = run_application(
                    ctx, client, profile, url, submit,
                    decide_fn=decide_fn, source=job.get("source"))
            except KeyboardInterrupt:
                raise
            except Exception as e:
                status, summary = "failed", f"exception: {str(e)[:200]}"
            log_result(url, status, summary)
            if status in MARK_APPLIED_STATUSES:
                try:
                    mcp_source.mark_applied(job["id"])
                except Exception as e:
                    dbg(f"mark_applied failed for #{job.get('id')}: {e}")
            # push any "recommended internships" the just-closed tab exposed
            try:
                suggestions.drain_push(verbose=dbg)
            except Exception as e:
                dbg(f"suggestion drain failed: {e}")
            results.append({
                "job_id": job.get("id"), "title": title[:80],
                "company": job.get("company"), "url": url,
                "status": status, "summary": str(summary)[:160],
                "source": job.get("source"),
                "contacts": contacts or {}, "secs": round(time.time() - t0, 1),
            })
    return gather_summary(results)


def gather_summary(results):
    applied = sum(1 for r in results if r["status"] in MARK_APPLIED_STATUSES)
    failed = sum(1 for r in results if r["status"] not in (  # problems needing eyes
        "submitted", "already_applied", "duplicate", "closed"))
    lines = ["", f"===== ROUND SUMMARY =====",
             f"attempted: {len(results)} | applied: {applied} | "
             f"needs-attention/failed: {failed}"]
    for r in results:
        emo = {"submitted": "*", "already_applied": "=", "duplicate": "=",
               "closed": "x"}.get(r["status"], "!")
        lines.append(f"  [{emo}] #{r['job_id']} {r['title'][:50]}"
                     f" -> {r['status']} : {r['summary'][:80]}")
        if r["contacts"]:
            lines.append(f"       contacts: {r['contacts']}")
    out = "\n".join(lines)
    print(out)
    # daily-digest hook (Phase 11 will telegram it)
    DIGEST = HERE / "runtime" / "last_round_digest.txt"
    DIGEST.write_text(out, encoding="utf-8")
    return results


def main():
    ap = argparse.ArgumentParser(description="one apply-agent round")
    ap.add_argument("--brain", choices=["playbook", "instructor", "anthropic"],
                    default="playbook")
    ap.add_argument("--submit", action="store_true",
                    help="REAL submissions (omit to fill and stop before submit)")
    ap.add_argument("--source", default=None, help="only this platform this round")
    ap.add_argument("--limit", type=int, default=None,
                    help="max jobs this round (still capped by --daily-cap)")
    ap.add_argument("--daily-cap", type=int, default=DAILY_CAP_DEFAULT)
    ap.add_argument("--ids", default=None,
                    help="comma-separated job ids to run in this order")
    ap.add_argument("--worker-id", default=None,
                    help="parallel worker name (e.g. internshala, indeed): "
                         "gets its own bridge_runs/<id>/ handshake dir and "
                         "defaults --source to its platform")
    ap.add_argument("--force", action="store_true",
                    help="attempt the given --ids even if present in the "
                         "results.jsonl dedup ledger (deliberate retries)")
    args = ap.parse_args()
    run_round(brain=args.brain, submit=args.submit, source=args.source,
              limit=args.limit, daily_cap=args.daily_cap, ids=args.ids,
              worker_id=args.worker_id, force=args.force)


if __name__ == "__main__":
    main()
