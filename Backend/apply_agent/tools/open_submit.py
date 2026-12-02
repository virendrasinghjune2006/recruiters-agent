#!/usr/bin/env python3
"""open_submit.py - open the easy-apply modal on tab <index> then submit it.

Usage: python open_submit.py 4
"""
import sys

from playwright.sync_api import sync_playwright

idx = int(sys.argv[1])
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    pg = ctx.pages[idx]
    print("using tab:", i if False else idx, pg.url[:90])
    st = pg.evaluate(
        """() => {
          const m = document.querySelector('#easy_apply_modal');
          const open = m && m.offsetParent !== null;
          if (!open) {
            const btn = document.querySelector('#top_easy_apply_button');
            if (btn) btn.click();
            return 'CLICKED APPLY';
          }
          return 'ALREADY OPEN';
        }""")
    print("open:", st)
    pg.wait_for_timeout(5000)
    res = pg.evaluate(
        """() => {
          const m = document.querySelector('#easy_apply_modal');
          if (!m || m.offsetParent === null) return 'NO OPEN MODAL';
          const yes = [...m.querySelectorAll('input[type=radio]')]
            .find(r => (r.value || '').toLowerCase() === 'yes'
                       && /confirm/.test(r.name || ''));
          if (yes && !yes.checked) yes.click();
          const s = [...m.querySelectorAll('input[type=submit], button[type=submit], button')]
            .filter(e => e.getBoundingClientRect().width > 0)
            .find(e => /^(submit)$/i.test((e.textContent || e.value || '').trim()));
          if (!s) return 'NO SUBMIT';
          s.click();
          return 'SUBMITTED';
        }""")
    print("submit:", res)
    pg.wait_for_timeout(6000)
    after = pg.evaluate(
        """() => { const m = document.querySelector('#easy_apply_modal');
             return m && m.offsetParent !== null
               ? (m.innerText || '').slice(0, 200).replace(/\\n/g, ' ')
               : 'modal closed/gone'; }""")
    print("after:", after)
