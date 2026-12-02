#!/usr/bin/env python3
"""Dump title + full body of tabs titled 'Review the contents'."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    n = 0
    for pg in b.contexts[0].pages:
        if pg.is_closed():
            continue
        title = pg.title() or ""
        if "Review the contents" not in title:
            continue
        n += 1
        url = pg.url or ""
        text = pg.evaluate("() => document.body && document.body.innerText || ''") or ""
        print("=" * 70)
        print("URL:", url[:110])
        print("BODY:", " ".join(text[:2600].split()))
        if n >= 2:
            break
    print("matched:", n)
    b.close()
