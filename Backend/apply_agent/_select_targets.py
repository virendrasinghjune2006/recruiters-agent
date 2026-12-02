#!/usr/bin/env python3
"""Filter resume-ranked jobs to the user's target set (2026-11-07):
IT roles - software developer / AI engineer / backend developer /
agentic AI / GenAI / forward-deployed engineer - with 0-1 year
experience. Ordered by resume-fit score; drops already-attempted links.
"""
import json
import pickle
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent.resolve()

ROLE_RX = re.compile(
    r"(software.{0,12}(engineer|developer)|ai.{0,5}engineer|artificial intelligence|"
    r"backend (developer|engineer)|agentic|gen ?ai|generative ai|llm|forward[- ]deployed|"
    r"python (developer|engineer)|node\.?js developer|full ?stack (developer|engineer)|"
    r"ml (engineer|intern)|machine learning)",
    re.I,
)
# 0-1 year signals: internships/fresher/trainee/junior/graduate, explicit
# 0-1 ranges, WFH/part-time fresher boards.
EXP_RX = re.compile(
    r"(intern(ship)?|fresher|trainee|entry[- ]level|junior|graduate|"
    r"0 ?\W ?1 ?(year|yrs|yr)?|work from home|part ?time)",
    re.I,
)
# Explicit ranges that clearly exceed 1 year (e.g. "1 - 3", "2 - 5").
EXP_OUT_RX = re.compile(r"[2-9] ?\W ?\d+|1\W ?[3-9]", re.I)


def ok_exp(job):
    exp = (job.get("experience") or "").lower()
    miny = job.get("experience_min_years")
    if miny is not None:
        return miny <= 1
    if EXP_OUT_RX.search(exp):
        return False
    t = (job.get("title") or "").lower()
    if "intern" in t:
        return True
    if EXP_RX.search(t):
        return True
    return EXP_RX.search(exp or "") is not None


def attempted_urls():
    fp = HERE / "runtime" / "results.jsonl"
    seen = set()
    if fp.exists():
        for line in fp.read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                try:
                    seen.add(json.loads(line).get("url", "").strip())
                except Exception:
                    pass
    return seen


def main():
    pool = pickle.load(open(HERE / "_ranked.pkl", "rb"))
    done = attempted_urls()
    picked = []
    for j in pool:
        t = j.get("title") or ""
        if not ROLE_RX.search(t):
            continue
        if not ok_exp(j):
            continue
        if (j.get("url") or "").strip().rstrip("/") in done:
            continue
        picked.append(j)

    out = HERE / "runtime" / "_targets.json"
    out.write_text(json.dumps(picked, ensure_ascii=False), encoding="utf-8")
    sys.path.insert(0, str(HERE / "tools"))
    try:
        import rank_resume as rr

        score = rr.score
    except Exception:
        def score(j):
            return 0.0
    with open(sys.stdout.fileno(), "w", encoding="utf-8", closefd=False) as f:
        for j in picked[:30]:
            f.write(
                "{:>5} #{:>4} [{:<10}] exp={:<9} {:<52} @ {}\n".format(
                    round(score(j), 1),
                    j["id"],
                    (j.get("source") or "?")[:10],
                    (j.get("experience") or "-")[:9],
                    (j.get("title") or "")[:52],
                    (j.get("company") or "?")[:20],
                )
            )
        f.write(f"TOTAL: {len(picked)}  (saved to {out.name})\n")


if __name__ == "__main__":
    main()
