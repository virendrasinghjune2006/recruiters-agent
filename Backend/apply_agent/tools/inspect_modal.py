#!/usr/bin/env python3
"""inspect_modal.py - dump the current #easy_apply_modal contents (live tab)."""
import sys

from playwright.sync_api import sync_playwright

SEL = sys.argv[1] if len(sys.argv) > 1 else "#easy_apply_modal"
URLKEY = sys.argv[2] if len(sys.argv) > 2 else ""

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pages = b.contexts[0].pages
    pg = next((x for x in pages if URLKEY in x.url), None) or pages[0]
    print("PAGE:", pg.url[:100])
    txt = pg.evaluate(
        """(sel) => {
             const e = document.querySelector(sel);
             return e ? e.innerText.slice(0, 1200) : 'NOT FOUND: ' + sel;
        }""", SEL)
    print(txt)
