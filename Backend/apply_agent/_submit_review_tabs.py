#!/usr/bin/env python3
"""Complete the 4 Indeed applications sitting on the 'Review your application'
step (forms already filled by the round agent): click 'Submit your application'
and verify the post-apply confirmation."""
import json
import time
from playwright.sync_api import sync_playwright

submitted, not_done = [], []

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in list(b.contexts[0].pages):
        if pg.is_closed():
            continue
        title = pg.title() or ""
        if "Review the contents" not in title and "review-module" not in (pg.url or ""):
            continue
        job_head = ""
        try:
            text = text = pg.evaluate("() => document.body && document.body.innerText || ''") or ""
            flat = " ".join(text[:800].split())
            # job title shows right after 'Start of main content'
            tail = flat.split("Start of main content", 1)[-1]
            job_head = tail[:80]
        except Exception:
            continue
        print("-" * 60)
        print("JOB:", job_head)
        try:
            ok = pg.evaluate(
                """() => { const el = document.querySelector("button[name='submit-application']");
                    if (!el) return false; el.click(); return true; }"""
            )
            if not ok:
                raise RuntimeError("submit button not present")
        except Exception as e:
            print("  click failed:", str(e)[:120])
            not_done.append(job_head)
            continue
        time.sleep(4)
        try:
            after = " ".join((pg.evaluate("() => document.body && document.body.innerText || ''") or "")[:600].split())
        except Exception:
            after = ""
        confirmed = ("submitted" in after.lower() or "application has been" in after.lower()
                     or "review the contents" not in after.lower() and "post-apply" in (pg.url or ""))
        print("  after-click head:", after[:180])
        if "submitted" in after.lower():
            submitted.append(job_head)
        else:
            not_done.append(job_head + " -> " + after[:80])
    b.close()

print()
print("SUBMITTED:", len(submitted))
for s in submitted:
    print("  *", s)
print("NOT DONE:", len(not_done))
for s in not_done:
    print("  !", s)
