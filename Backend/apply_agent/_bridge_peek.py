#!/usr/bin/env python3
"""Print the current bridge state.json (seq, elements, adapter flags)."""
import json
import sys
from pathlib import Path

STATE = Path(__file__).parent / "runtime" / "bridge_runs" / "state.json"
d = json.loads(STATE.read_bytes().decode("utf-8-sig"))
print("expect_seq:", d.get("expect_seq"), "| mode:", d.get("mode"))
if d.get("question"):
    print("QUESTION:", d["question"][:300])
cp = d.get("current_page") or {}
print("url:", (cp.get("url") or "")[:100])
ad = cp.get("adapter") or {}
print("adapter:", json.dumps(ad, ensure_ascii=False))
hist = d.get("history") or []
print("history tail:")
for h in hist[-6:]:
    print("   ", json.dumps(h, ensure_ascii=False)[:160])
els = cp.get("elements") or []
print("elements:", len(els))
for el in els:
    t = (el.get("text") or "").replace("\n", " ")[:100]
    print("{:<8} {:<9} {:<12} {}".format(el.get("id") or "", el.get("tag") or "", el.get("type") or "", t))
