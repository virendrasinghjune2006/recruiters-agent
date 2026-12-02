#!/usr/bin/env python3
"""submit_modal.py - submit the already-open easy-apply modal on a tab.

Usage: python submit_modal.py <url-keyword>
"""
import sys

from playwright.sync_api import sync_playwright

key = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = next(x for x in b.contexts[0].pages if key in x.url)
    state = pg.evaluate(
        """() => {
          const m = document.querySelector('#easy_apply_modal');
          if (!m) return 'NO MODAL';
          if (m.offsetParent === null) return 'MODAL HIDDEN';
          const yes = [...m.querySelectorAll('input[type=radio][value=yes], input[type=radio][value=Yes]')]
            .find(r => r.name === 'confirm_availability' || /confirm/i.test(r.name||''));
          if (yes && !yes.checked) yes.click();
          const s = [...m.querySelectorAll('input[type=submit], button[type=submit], button')]
            .filter(e => e.getBoundingClientRect().width > 0)
            .find(e => /^(submit)$/i.test((e.textContent || e.value || '').trim()));
          if (!s) return 'NO SUBMIT BUTTON';
          s.click();
          return 'SUBMITTED';
        }""")
    print("result:", state)
    pg.wait_for_timeout(6000)
    after = pg.evaluate(
        """() => { const m = document.querySelector('#easy_apply_modal');
             return m ? (m.innerText || '').slice(0, 220).replace(/\\n/g, ' ') : 'modal gone'; }""")
    print("after:", after)
