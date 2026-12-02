#!/usr/bin/env python3
"""Read the #650 Investcode application modal: questions + radio labels."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for pg in b.contexts[0].pages:
        if pg.is_closed():
            continue
        if "investcode" not in (pg.url or "") and "founding-engineer" not in (pg.url or ""):
            continue
        data = pg.evaluate(
            """() => {
                const modal = document.querySelector('.modal.show, .application_modal, [class*=modal]');
                const radios = Array.from(document.querySelectorAll('input[type=radio]')).map(r => {
                    const lab = (r.closest('label') ? r.closest('label').innerText : '').replace(/\\s+/g,' ').trim();
                    return {name: r.name, value: r.value, checked: r.checked, label: lab};
                });
                const ta = Array.from(document.querySelectorAll('textarea')).map(t => ({name: t.name, value: (t.value||'').slice(0,80), label: (t.closest('div') ? t.closest('div').innerText : '').replace(/\\s+/g,' ').slice(0,300)}));
                const fi = Array.from(document.querySelectorAll('input[type=file]')).map(f => ({name: f.name, files: f.files.length}));
                const head = (modal ? modal.innerText : document.body.innerText).replace(/\\s+/g,' ').slice(0, 700);
                return {radios, ta, fi, head};
            }"""
        )
        print("HEAD:", data["head"][:500])
        print()
        for r in data["radios"]:
            print("RADIO", r)
        for t in data["ta"]:
            print("TA", t)
        print("FILE", data["fi"])
        break
    b.close()
