#!/usr/bin/env python3
"""apply_via_modal.py - drive the Internshala easy-apply modal directly for one job.

Usage:
  python apply_via_modal.py <detail_URL>                    # open + show modal form
  python apply_via_modal.py <detail_URL> --answers K=V...   # fill radios/selects, submit
"""
import re
import sys
import time

from playwright.sync_api import sync_playwright

url = sys.argv[1]
answers = {}
submit = "--submit" in sys.argv
for a in sys.argv[2:]:
    if "=" in a and not a.startswith("--"):
        k, _, v = a.partition("=")
        answers[k] = v

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    pg = next((x for x in ctx.pages if "internshala.com/internship/detail" in x.url), None)
    if pg is None:
        pg = ctx.new_page()
    pg.goto(url, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(5000)
    low = pg.evaluate("() => document.body.innerText").lower()
    if "you have already applied" in low:
        print("ALREADY APPLIED")
        sys.exit(0)
    if "applications are closed" in low:
        print("CLOSED")
        sys.exit(0)
    btn = pg.locator("#top_easy_apply_button").first
    btn.click(timeout=8000)
    pg.wait_for_timeout(6000)

    if not submit:
        pane = pg.evaluate("() => { const m=document.querySelector('#easy_apply_modal'); return m ? m.innerText.slice(0,1500) : 'NO MODAL' }")
        print(pane)
        sys.exit(0)

    # radios: explicit answers {"value": "yes|no"} keyed by question text gets
    # handled generically: fill by question text match on the label text.
    for qtext, val in answers.items():
        radio = pg.evaluate(
            """[qr] => {
              const labels = [...document.querySelectorAll('#easy_apply_modal label, #easy_apply_modal .custom-question-answer')];
              const lab = labels.find(e => (e.innerText||'').toLowerCase().includes(qr[0]));
              if (!lab) return 'Q NOT FOUND: ' + qr[0];
              const inputs = [...lab.parentElement.querySelectorAll('input[type=radio]')]
                 .filter(r => (r.value||'').toLowerCase() === qr[1]);
              if (!inputs.length) return 'NO OPTION ' + qr[1] + ' near ' + qr[0];
              inputs[0].click();
              return 'OK ' + qr[0] + ' = ' + qr[1];
            }""", [qtext.lower(), val.lower()])
        print(radio)
        time.sleep(0.5)

    txt = pg.evaluate(
        """() => { const m=document.querySelector('#easy_apply_modal');
             const s=[...m.querySelectorAll('input[type=submit],button[type=submit]')]
                .find(e=>(e.textContent||e.value||'').trim().toLowerCase()==='submit');
             if (!s) return 'NO SUBMIT';
             s.click(); return 'SUBMITTED'; }""")
    print(txt)
    pg.wait_for_timeout(5000)
    done_txt = pg.evaluate(
        """() => { const m=document.querySelector('#easy_apply_modal');
             return m ? m.innerText.slice(0,300).replace(/\\n/g,' | ') : 'modal gone (redirect)'; }""")
    print("AFTER:", done_txt)
