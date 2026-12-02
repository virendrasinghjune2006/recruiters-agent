#!/usr/bin/env python3
"""Quick pipeline check for the local JobLens API (uses agent JWT)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent.resolve()
sys.path.insert(0, str(HERE))
RUNTIME = HERE / "apply_agent" / "runtime"

jwt = (RUNTIME / "_jwt.txt").read_text(encoding="utf-8").strip()

import urllib.request


def get(path):
    req = urllib.request.Request(
        "http://127.0.0.1:8000" + path,
        headers={"Authorization": "Bearer " + jwt},
    )
    return json.loads(urllib.request.urlopen(req, timeout=25).read().decode())


stats = get("/jobs/stats")
print("STATS:", json.dumps(stats, indent=1))

d = get("/jobs?activity=active&page_size=100")
items = d.get("items", [])
print("\nACTIVE jobs total:", d.get("total"))
unapplied = [j for j in items if not j.get("is_applied") and not j.get("is_not_interested")]
print("UNAPPLIED (page 1):", len(unapplied))
for j in unapplied[:15]:
    print(
        f"  #{j['id']:>4} [{(j['source'] or '?'):<12}] "
        f"{(j['company'] or '?')[:26]:<26} {(j['title'] or '')[:42]:<42} "
        f"analysis={j.get('analysis_status')}"
    )

# Today's ledger state
today = None
res = RUNTIME / "results.jsonl"
if res.exists():
    from datetime import date

    today = date.today().isoformat()
    attempted = applied = 0
    for line in res.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if (r.get("ts") or "")[:10] == today:
            attempted += 1
            if r.get("status") in ("submitted", "already_applied", "duplicate"):
                applied += 1
    print(f"\nTODAY ({today}): attempted={attempted} applied={applied} (daily cap 15)")
