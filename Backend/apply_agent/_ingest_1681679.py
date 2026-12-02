#!/usr/bin/env python3
"""Ingest the hirist 1681679 posting (user applied in Chrome by hand) into
the DB as applied. Page facts come from the open tab itself."""
import json
import re
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

RUNTIME = Path(__file__).parent / "runtime"
TARGET_KEY = "1681679"

# --- read facts from the open hirist tab ---
title = company = exp = salary = loc = desc = ""
with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in browser.contexts[0].pages:
        if pg.is_closed() or TARGET_KEY not in (pg.url or ""):
            continue
        title = (pg.title() or "").split(" - H")[0].strip()
        text = pg.evaluate("() => document.body && document.body.innerText || ''") or ""
        head = " ".join(text.split("\n")[:14])
        m = re.search(r"HiringBlaze\s*([\d—\-– ]+Years)", head)
        exp = m.group(1).strip() if m else ""
        m = re.search(r"([\d\-–\.]+ ?LPA)", head)
        salary = m.group(1) if m else ""
        m = re.search(r"(Gurgaon[^\n]*|Delhi|Bangalore|Mumbai)", head)
        loc = m.group(1) if m else ""
        d = re.search(r"Job Description\s*(.{500,4000})?", text, re.S)
        desc = (d.group(0) or "")[:4000]
        company = "HiringBlaze"
        break
    browser.close()

if not title:
    raise SystemExit("hirist tab no longer open - cannot extract facts")

payload = {
    "title": title,
    "company": company,
    "location": loc,
    "experience": exp,
    "salary": salary,
    "description": desc,
    "url": "https://www.hirist.tech/j/ai-engineer-llmrag-supply-chain-intelligence-1681679",
    "source": "hirist",
    "external_job_id": "hirist-1681679",
    "is_applied": True,   # user applied manually in Chrome (confirmed 2026-11-07)
}

secrets = json.loads((RUNTIME / "_secrets.json").read_text(encoding="utf-8"))
body = json.dumps({"email": secrets["email"], "password": secrets["password"]}).encode()
req = urllib.request.Request(
    "http://127.0.0.1:8000/api/auth/login", method="POST",
    headers={"Content-Type": "application/json"}, data=body,
)
tok = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())["access_token"]
(RUNTIME / "_jwt.txt").write_text(tok, encoding="utf-8")

req = urllib.request.Request(
    "http://127.0.0.1:8000/jobs", method="POST",
    headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok},
    data=json.dumps(payload).encode(),
)
res = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
job = res.get("job", {})
print("created:", res.get("created"), "| db id:", job.get("id"), "| applied:", job.get("is_applied"))
print("title:", job.get("title"))
print("exp:", job.get("experience"), "| salary:", job.get("salary"), "| loc:", job.get("location"))
