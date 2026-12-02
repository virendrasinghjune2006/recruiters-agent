#!/usr/bin/env python3
"""tabs.py - list Chrome tabs with modal visibility for internshala details."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for i, pg in enumerate(b.contexts[0].pages):
        print(i, pg.url[:105])
        if "internshala.com" in pg.url:
            m = pg.evaluate(
                """() => {
                  const e = document.querySelector('#easy_apply_modal');
                  if (!e) return 'NO MODAL';
                  const vis = e.offsetParent !== null;
                  const head = (e.innerText || '').slice(0, 80).replace(/\\n/g, ' ');
                  return [vis, head].join(' | ');
                }""")
            print("   modal:", m)
