#!/usr/bin/env python3
"""pick_fresh.py - rerank unapplied jobs, drop anything already in the attempt
ledger (results.jsonl) or read from it; print top rows per platform."""
import importlib.util
import json
import pickle
import sys
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).parent.resolve()

spec = importlib.util.spec_from_file_location("rr", str(BASE / "rank_resume.py"))
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)

# refresh the ranked pickle from live DB
rr.main() if hasattr(rr, "main") else None

try:
    kept = pickle.load(open(BASE.parent / "runtime" / "_ranked.pkl", "rb"))
except FileNotFoundError:
    sys.exit("run rank_resume.py first")

ledger = set()
lp = BASE.parent / "runtime" / "results.jsonl"
if lp.exists():
    for line in lp.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            u = urlsplit(row.get("url", ""))
            ledger.add((u.netloc.lower(), u.path))
        except Exception:
            pass

seen = set()
src_filter = sys.argv[1] if len(sys.argv) > 1 else None
n = 0
for j in kept:
    u = urlsplit(j.get("url") or "")
    key = (u.netloc.lower(), u.path)
    src = (j.get("source") or "?").lower()
    if key in ledger and src in ("internshala",):
        seen.add(j["id"])
        continue
    if src_filter and src != src_filter:
        continue
    b = rr.blob(j)
    wfh = ("work from home" in b) or (" wfh" in b)
    print(f"{rr.score(j):5.1f} #{j['id']:4} {src[:11]:11} wfh={str(wfh)[:1]} | "
          f"{(j['title'] or '?')[:50]:50} @ {(j.get('company') or '?')[:26]}")
    n += 1
    if n >= 30:
        break
print("\nalready-attempted (ledger):", sorted(seen))
