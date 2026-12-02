#!/usr/bin/env python3
"""check_applied.py - open a job URL and report false / already-applied / no apply button."""
import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1]

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = b.contexts[0].new_page()
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=45000)
        pg.wait_for_timeout(4000)
        txt = pg.evaluate("() => document.body.innerText.slice(0, 4000)")
        applied = "you have already applied" in txt.lower()
        closed = "applications are closed" in txt.lower()
        has_btn = pg.locator("button:has-text('Apply now')").count() > 0
        print(f"already_applied={applied} closed={closed} apply_btn={has_btn}")
        i = txt.lower().find("already applied")
        if i >= 0:
            print("CONTEXT:", txt[max(0, i-80):i+80].replace("\n", " | "))
    finally:
        pg.close()
