#!/usr/bin/env python3
"""Check the state of the 4 review-step tabs (and any post-apply tabs) after
the user solved the reCAPTCHAs and submitted."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    seen = 0
    for pg in list(b.contexts[0].pages):
        if pg.is_closed():
            continue
        url = pg.url or ""
        title = (pg.title() or "")[:60]
        if "smartapply" not in url and "indeed.com" not in url:
            continue
        seen += 1
        try:
            text = " ".join((pg.evaluate("() => document.body && document.body.innerText || ''") or "")[:900].split())
        except Exception as e:
            print("ERR", title, str(e)[:80])
            continue
        tl = text.lower()
        if "your application has been submitted" in tl or "you applied" in tl or "post-apply" in url:
            state = "SUBMITTED ✓"
        elif "review the contents" in title.lower() or "review-module" in url:
            # still on review? check whether the submit button is enabled now
            btn = pg.evaluate(
                """() => { const b = document.querySelector("button[name='submit-application']");
                    return b ? b.disabled : null; }""")
            state = f"STILL ON REVIEW (submit disabled={btn})"
        else:
            state = "other page"
        print(f"[{state}] {title}")
        print("   ", text[:160])
        print("   ", url[:90])
    print("indeed tabs seen:", seen)
    b.close()
