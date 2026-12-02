#!/usr/bin/env python3
"""reload_apply.py - reload a tab by index, click Apply, report modal state."""
import sys

from playwright.sync_api import sync_playwright

idx = int(sys.argv[1])
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    pg = ctx.pages[idx]
    print("tab:", idx, pg.url[:80])
    pg.reload(wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(6000)
    n = pg.locator("#top_easy_apply_button").count()
    print("apply btn count:", n)
    if n:
        pg.locator("#top_easy_apply_button").first.click(timeout=8000)
        pg.wait_for_timeout(7000)
    print("url now:", pg.url[:80])
    r = pg.evaluate(
        """() => {
          const m = document.querySelector('#easy_apply_modal');
          if (!m) return {modal: 'NO'};
          const radios = [...m.querySelectorAll('input[type=radio]')];
          const checked = radios.find(x => x.checked);
          return {modal: m.className,
                  radios: radios.length,
                  checked: checked ? checked.value : null,
                  submit: [...m.querySelectorAll('input[type=submit], button[type=submit]')]
                    .filter(e => e.getBoundingClientRect().width > 0).length};
        }""")
    print("modal:", r)
