#!/usr/bin/env python3
"""tag_probe.py - run the engine's exact TAG_JS on a tab and count."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))
import apply_agent as ag
from playwright.sync_api import sync_playwright

idx = int(sys.argv[1]) if len(sys.argv) > 1 else 4
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = b.contexts[0].pages[idx]
    res = pg.frames[0].evaluate(ag.TAG_JS, "x-")
    els = res["elements"]
    print("tagged:", len(els))
    for e in els:
        if e["tag"] in ("input", "textarea", "select"):
            print(" ", e["tag"], e.get("type"), e.get("checked"), e.get("id"))
    print("text head:", res["text"][:200].replace("\n", " | "))
