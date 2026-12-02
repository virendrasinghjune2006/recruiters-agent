#!/usr/bin/env python3
"""smart_apply.py - drive an Indeed smartapply flow in the open Chrome tab.

Usage:
  python smart_apply.py show                     # dump current step text
  python smart_apply.py continue                 # click Continue / Next / Continue button
  python smart_apply.py submit                   # click "Submit your application"
"""
import sys

from playwright.sync_api import sync_playwright

cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
CONTINUE_SEL = 'button:has-text("Continue"), button:has-text("Next"), button:has-text("Review your application")'

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = next((x for x in b.contexts[0].pages
               if "smartapply" in x.url or "indeedapply" in x.url), None)
    if pg is None:
        print("NO SMARTAPPLY TAB")
        sys.exit(1)

    if cmd == "radio":
        # smart_apply.py radio "located=navi mumbai" "relocate=relocate"
        # sets radios by question text, then auto-clicks Continue.
        pairs = [a.split("=", 1) for a in sys.argv[2:] if "=" in a]
        log = pg.evaluate(
            """(pairs) => {
              const low = s => (s || '').toLowerCase();
              const results = [];
              for (const [q, opt] of pairs) {
                const ql = low(q), ol = low(opt);
                const radios = [...document.querySelectorAll('input[type=radio]')];
                let done = false;
                for (const r of radios) {
                  const cont = r.closest('fieldset, div[role=group], li, div[dir=ltr]') || r.parentElement;
                  const qtext = low(cont.innerText || '');
                  if (qtext.includes(ql)) {
                    const opts = [...cont.querySelectorAll('input[type=radio]')];
                    const tgt = opts.find(o => {
                      const lab = o.closest('label');
                      return low((lab && lab.innerText) || '').includes(ol);
                    });
                    if (tgt) { tgt.click(); results.push('OK ' + q + '=' + opt); }
                    else results.push('NO OPT ' + opt + ' for ' + q);
                    done = true; break;
                  }
                }
                if (!done) results.push('NO Q ' + q);
              }
              return results.join(' || ');
            }""", [[q, o] for q, o in pairs])
        print(log)
        pg.wait_for_timeout(1500)
        out = pg.evaluate(
            """() => {
              const btns = [...document.querySelectorAll('button')];
              const vis = btns.filter(e => {
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 &&
                  /continue|next|review your application/i.test(e.textContent || '');
              });
              if (!vis.length) return 'NO VISIBLE CONTINUE';
              vis[0].click();
              return 'CLICKED: ' + vis[0].textContent.trim().slice(0, 40);
            }""")
        print(out)
        pg.wait_for_timeout(9000)
    elif cmd == "continue":
        out = pg.evaluate(
            """() => {
              const btns = [...document.querySelectorAll('button')];
              const vis = btns.filter(e => {
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 &&
                  /continue|next|review your application/i.test(e.textContent || '');
              });
              if (!vis.length) return 'NO VISIBLE CONTINUE';
              vis[0].click();
              return 'CLICKED: ' + vis[0].textContent.trim().slice(0, 40);
            }""")
        print(out)
        pg.wait_for_timeout(9000)
    elif cmd == "reason":
        # reason <text> : fill "Reason for applying" textarea + click Continue applying
        text = sys.argv[2]
        out = pg.evaluate(
            """(t) => {
              const ta = document.querySelector('textarea');
              if (!ta) return 'NO TEXTAREA';
              ta.value = t;
              ta.dispatchEvent(new Event('input', {bubbles: true}));
              const btns = [...document.querySelectorAll('button')].filter(e => {
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
              });
              const go = btns.find(e => /continue applying/i.test(e.textContent || ''));
              if (!go) return 'FILLED, NO BUTTON';
              go.click();
              return 'FILLED + CLICKED continue applying';
            }""", text)
        print(out)
        pg.wait_for_timeout(9000)
    elif cmd == "submit":
        loc = pg.locator('button:has-text("Submit your application")').first
        loc.click(timeout=10000)
        pg.wait_for_timeout(8000)

    txt = pg.evaluate("() => document.body.innerText.slice(0, 900)")
    print("URL:", pg.url[:90])
    print(txt[:900].replace("\n", " | "))
    low = txt.lower()
    print("---")
    print("submitted?", ("has been submitted" in low))
    print("review?", ("review your application" in low))
