#!/usr/bin/env python3
"""frames_probe.py - enumerate frames of a tab and where the modal lives."""
import sys

from playwright.sync_api import sync_playwright

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 4
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = b.contexts[0].pages[idx]
    for i, fr in enumerate(pg.frames):
        info = {}
        try:
            info["url"] = fr.url[:70]
            info["inputs"] = fr.evaluate(
                "() => document.querySelectorAll('input,button,a[href]').length")
            info["modal"] = fr.evaluate(
                """() => {
                  const m = document.querySelector('#easy_apply_modal');
                  return m ? (m.innerText || '').slice(0, 60) : 'no-modal-here';
                }""")
        except Exception as e:
            info["error"] = str(e)[:80]
        print(i, info)
