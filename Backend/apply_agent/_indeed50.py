#!/usr/bin/env python3
"""Select the ~50 latest Indeed jobs matching the user's target IT roles with
0-1 year experience: software dev / AI engineer / backend dev / agentic AI /
GenAI / forward-deployed engineer. Output: runtime/_indeed50.json (ids, urls,
titles) + stdout listing."""
import json
import re
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent.resolve()
RUNTIME = HERE / "runtime"

ROLE_RX = re.compile(
    r"(software.{0,12}(engineer|developer)|ai.{0,5}engineer|artificial intelligence|"
    r"backend (developer|engineer)|agentic|gen ?ai|generative ai|llm|forward[- ]deployed|"
    r"python (developer|engineer)|node\.?js developer|full ?stack (developer|engineer)|"
    r"ml (engineer|intern)|machine learning|data scien)",
    re.I,
)
EXP_OUT_RX = re.compile(r"[2-9] ?\W ?\d+|1\W ?[3-9]", re.I)
OK_RX = re.compile(r"(intern(ship)?|fresher|trainee|entry[- ]level|junior|graduate|"
                   r"0 ?\W ?1 ?(year|yrs|yr)?|work from home|part ?time)", re.I)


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
    if OK_RX.search(t):
        return True
    return OK_RX.search(exp or "") is not None


def attempted_urls():
    seen = set()
    fp = RUNTIME / "results.jsonl"
    if fp.exists():
        for line in fp.read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                try:
                    seen.add(json.loads(line).get("url", "").strip().rstrip("/"))
                except Exception:
                    pass
    return seen


secrets = json.loads((RUNTIME / "_secrets.json").read_text(encoding="utf-8"))
body = json.dumps({"email": secrets["email"], "password": secrets["password"]}).encode()
req = urllib.request.Request(
    "http://127.0.0.1:8000/api/auth/login", method="POST",
    headers={"Content-Type": "application/json"}, data=body)
tok = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())["access_token"]
(RUNTIME / "_jwt.txt").write_text(tok, encoding="utf-8")

def get(path):
    r = urllib.request.Request(
        "http://127.0.0.1:8000" + path, headers={"Authorization": "Bearer " + tok})
    return json.loads(urllib.request.urlopen(r, timeout=60).read().decode())


items, page = [], 1
while True:
    d = get(f"/jobs?page={page}&page_size=100")
    batch = d.get("items", d) if isinstance(d, dict) else d
    items.extend(batch)
    if len(batch) < 100:
        break
    page += 1
print("total in DB:", len(items), "| pages:", page)

done = attempted_urls()
picked = []
for j in items:
    if (j.get("source") or "").lower() != "indeed":
        continue
    if j.get("is_applied"):
        continue
    t = j.get("title") or ""
    if not ROLE_RX.search(t):
        continue
    if not ok_exp(j):
        continue
    if (j.get("url") or "").strip().rstrip("/") in done:
        continue
    picked.append(j)


def posted_key(j):
    return j.get("posted_at") or j.get("created_at") or ""

picked.sort(key=posted_key, reverse=True)   # latest first
picked = picked[:50]

out = [
    {"id": j["id"], "url": j["url"], "title": j.get("title"), "company": j.get("company"),
     "score": None} for j in picked
]
(RUNTIME / "_indeed50.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print("indeed 0-1yr target-matched, unattempted:", len(out))
with open(1, "w", encoding="utf-8", closefd=False) as f:
    for j in picked:
        f.write("{:>3} #{:<4} {} @ {} |{}\n".format(
            "", j["id"], (j.get("title") or "")[:55], (j.get("company") or "?")[:22],
            (posted_key(j) or "")[:10]))
