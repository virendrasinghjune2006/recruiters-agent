#!/usr/bin/env python3
"""rearm_modal.py - re-click Apply on a detail tab so the modal is visible."""
import sys

from playwright.sync_api import sync_playwright

key = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = next(x for x in b.contexts[0].pages if key in x.url)
    btn = pg.locator("#top_easy_apply_button").first
    btn.click(timeout=8000)
    pg.wait_for_timeout(6000)
    m = pg.evaluate(
        """() => {
          const e = document.querySelector('#easy_apply_modal');
          if (!e) return 'NO MODAL';
          return [e.offsetParent !== null,
                  (e.innerText || '').slice(0, 120).replace(/\\n/g, ' ')];
        }""")
    print("modal now:", m)
