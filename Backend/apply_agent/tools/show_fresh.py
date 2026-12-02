#!/usr/bin/env python3
"""show_fresh.py - print the fresh (not-yet-attempted) ranked candidates,
split by platform."""
import importlib.util
import pickle
from collections import Counter
from pathlib import Path

BASE = Path(__file__).parent.resolve()
spec = importlib.util.spec_from_file_location("rr", str(BASE / "rank_resume.py"))
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)
kept = pickle.load(open(BASE.parent / "runtime" / "_ranked.pkl", "rb"))

ALREADY = {325, 182, 181, 180, 179, 178, 266, 188, 40, 3, 7, 203, 39,
           262, 187, 190, 211, 210, 183}
by_src = {"internshala": [], "indeed": []}
for j in kept:
    if j["id"] in ALREADY:
        continue
    by_src.setdefault((j.get("source") or "?").lower(), []).append(j)
print(Counter(k for k, v in by_src.items() for _ in v))
for src, rows in by_src.items():
    print(f"\n--- {src} ({len(rows)} fresh relevant) ---")
    for j in rows[:22]:
        b = rr.blob(j)
        wfh = ("work from home" in b) or (" wfh" in b)
        print(f"{rr.score(j):5.1f} #{j['id']:4} wfh={str(wfh)[:1]} | "
              f"{(j['title'] or '?')[:48]:48} @ {(j['company'] or '?')[:26]}")
