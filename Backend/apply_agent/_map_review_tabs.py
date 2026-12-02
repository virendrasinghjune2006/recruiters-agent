#!/usr/bin/env python3
"""Map the open Indeed review tabs to their job titles."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in list(b.contexts[0].pages):
        if pg.is_closed() or "review-module" not in (pg.url or ""):
            continue
        text = pg.evaluate("() => document.body && document.body.innerText || ''") or ""
        flat = " ".join(text[:800].split())
        tail = flat.split("Start of main content", 1)[-1]
        btn_d = pg.evaluate(
            """() => { const b = document.querySelector("button[name='submit-application']");
                return b ? b.disabled : 'missing'; }""")
        print(f"submit disabled={btn_d} | {tail[:70]}")
    b.close()
