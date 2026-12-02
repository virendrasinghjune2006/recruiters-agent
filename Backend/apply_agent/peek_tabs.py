#!/usr/bin/env python3
"""Read the visible text of the currently open Chrome tabs (CDP)."""
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = browser.contexts[0]
    for pg in ctx.pages:
        if pg.is_closed():
            continue
        url = pg.url or ""
        title = (pg.title() or "")[:60]
        print("=" * 70)
        print("TAB:", title, "|", url[:90])
        try:
            text = pg.evaluate("() => document.body && document.body.innerText || ''") or ""
        except Exception as e:
            print("  (cannot read:", str(e)[:80], ")")
            continue
        print("  text[:600]:", " ".join(text[:600].split()))
    browser.close()
