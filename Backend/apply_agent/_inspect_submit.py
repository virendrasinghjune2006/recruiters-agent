#!/usr/bin/env python3
"""Inspect clickable 'Submit' elements on the Indeed review tabs."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in list(b.contexts[0].pages):
        if pg.is_closed():
            continue
        if "review-module" not in (pg.url or ""):
            continue
        els = pg.evaluate(
            """() => Array.from(document.querySelectorAll('button, a, input[type=submit], [role=button]'))
                .map(el => ({tag: el.tagName, name: el.name||'', txt: (el.innerText||el.value||'')
                    .replace(/\\s+/g,' '), cls: (el.className||'').slice(0,50)}))
                .filter(e => e.txt.toLowerCase().includes('submit'))"""
        )
        print("URL:", (pg.url or "")[:80])
        for e in els:
            print("  ", e)
        break
    b.close()
