#!/usr/bin/env python3
"""status_tabs.py - print each tab's URL and first line of text."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222", timeout=30000)
    for i, pg in enumerate(b.contexts[0].pages):
        try:
            t = pg.evaluate("() => document.body.innerText.slice(0, 150)")
        except Exception as e:
            t = f"<eval error {e}>"
        print(i, pg.url[:75])
        print("   ", t.replace(chr(10), " | ")[:140])
