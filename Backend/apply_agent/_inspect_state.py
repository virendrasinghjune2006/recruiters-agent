#!/usr/bin/env python3
"""Detailed look at one review tab after clicking submit: warnings, errors,
iframe s (recaptcha/apply), and the exact DOM around the submit button."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in list(b.contexts[0].pages):
        if pg.is_closed():
            continue
        if "review-module" not in (pg.url or ""):
            continue
        print("URL:", (pg.url or "")[:90])
        # frames
        for f in pg.frames:
            print("frame:", f.name or "(main)", "|", (f.url or "")[:90])
        info = pg.evaluate(
            """() => {
                const out = {alerts: [], btnState: null, iframes: []};
                out.alerts = Array.from(document.querySelectorAll('[role=alert], [data-testid*=error]'))
                    .map(e => (e.innerText||'').replace(/\\s+/g,' ')).filter(Boolean);
                const btn = document.querySelector("button[name='submit-application']");
                if (btn) {
                    const r = btn.getBoundingClientRect();
                    out.btnState = {disabled: btn.disabled, w: r.width, h: r.height,
                        visible: !!(r.width && r.height), txt: (btn.innerText||'').slice(0,40)};
                }
                out.iframes = Array.from(document.querySelectorAll('iframe')).map(f => (f.src||'').slice(0,80));
                return out;
            }"""
        )
        import json
        print(json.dumps(info, ensure_ascii=False, indent=1)[:1200])
        break
    b.close()
