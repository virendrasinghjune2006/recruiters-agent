#!/usr/bin/env python3
"""Verify both custom textareas are filled on the #757 modal before submit."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in b.contexts[0].pages:
        if pg.is_closed():
            continue
        if "gurgaon-at-peopleis" not in (pg.url or ""):
            continue
        vals = pg.evaluate(
            """() => Array.from(document.querySelectorAll('textarea[name^=custom_question_text]'))
                .map(ta => ({name: ta.name, len: (ta.value||'').length,
                             tail: (ta.value||'').slice(-60)}))"""
        )
        for v in vals:
            print(v)
        # also list visible file inputs and submit button state
        info = pg.evaluate(
            """() => ({
                fileInputs: Array.from(document.querySelectorAll('input[type=file]'))
                    .map(f => ({name: f.name, files: f.files.length, id: f.id})),
                resumeText: document.body.innerText.includes('resume')
                    ? (document.body.innerText.match(/.{60}resume.{60}/i)||[''])[0] : ''
            })"""
        )
        print("fileInputs:", info["fileInputs"])
        print("resume context:", info["resumeText"])
        break
    b.close()
