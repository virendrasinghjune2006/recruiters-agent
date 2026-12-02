#!/usr/bin/env python3
"""peek_modal.py - quick modal probe for a URL keyword."""
import sys

from playwright.sync_api import sync_playwright

key = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = next(x for x in b.contexts[0].pages if key in x.url)
    m = pg.evaluate(
        '() => { const x=document.querySelector("#easy_apply_modal");'
        ' return x ? x.innerText : "NO MODAL"; }')
    low = m.lower()
    print("custom q:", ("additional question" in low), ("custom" in low))
    radios = pg.evaluate(
        '() => [...document.querySelectorAll("#easy_apply_modal input[type=radio]")]'
        '.map(r=>[r.name, r.value, r.checked])')
    print("radios:", radios)
    i = low.find("confirm your availability")
    print(m[i:i + 280])
    if len(sys.argv) > 2:
        print("MODAL HEAD:", m[:400].replace("\n", " | "))
