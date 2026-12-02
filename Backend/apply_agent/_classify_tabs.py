#!/usr/bin/env python3
"""Classify the open Chrome tabs after the Indeed-50 round."""
import json
import urllib.request
from playwright.sync_api import sync_playwright

tabs = json.loads(urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5).read().decode())
urls = [t.get("url") or "" for t in tabs if t.get("type") == "page"]

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    buckets = {"login_wall": [], "captcha": [], "stuck": [], "other": []}
    for pg in ctx.pages:
        if pg.is_closed():
            continue
        url = pg.url or ""
        try:
            text = " ".join((pg.evaluate("() => document.body && document.body.innerText || ''") or "")[:1500].split())
        except Exception:
            text = ""
        tl = text.lower()
        title = (pg.title() or "")[:65]
        if "sign in" in tl or "login" in tl[:200]:
            buckets["login_wall"].append((title, text[:120]))
        elif "captcha" in tl or "security verification" in tl or "are you a human" in tl:
            buckets["captcha"].append((title, text[:120]))
        elif "not found" in tl or "page has expired" in tl or "no longer accepting" in tl:
            buckets["stuck"].append((title, "404/expired: " + text[:100]))
        else:
            buckets["other"].append((title, text[:120]))
    b.close()

for k, rows in buckets.items():
    print(f"== {k}: {len(rows)}")
    for title, t in rows:
        print(f"   {title} | {t}")
