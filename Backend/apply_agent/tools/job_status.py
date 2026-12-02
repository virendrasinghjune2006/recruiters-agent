#!/usr/bin/env python3
"""job_status.py - report closed / already-applied / apply-button for a URL keyword."""
import sys

from playwright.sync_api import sync_playwright

key = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = next(x for x in b.contexts[0].pages if key in x.url)
    txt = pg.evaluate("() => document.body.innerText")
    low = txt.lower()
    print("url:", pg.url[:100])
    print("closed:", ("applications are closed" in low))
    print("already:", ("you have already applied" in low))
    print("apply_btn:", pg.locator("#top_easy_apply_button").count())
    i = low.find("machine learning")
    print(txt[max(0, i - 50):i + 300].replace("\n", " | "))
