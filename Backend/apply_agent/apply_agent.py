#!/usr/bin/env python3
"""
apply_agent.py - single-file browser agent that opens a job link and completes the application.

Setup:
    pip install playwright anthropic
    python -m playwright install chromium
    export ANTHROPIC_API_KEY=sk-ant-...

Usage:
    python apply_agent.py init                       # creates profile.json template
    python apply_agent.py chrome                     # starts YOUR real Chrome (separate profile) with debug port;
                                                     # log in to Google/Indeed there ONCE, leave it open
    python apply_agent.py apply "<job url>"          # DRY RUN: fills everything, stops before submit
    python apply_agent.py apply "<job url>" --submit # really submits
    python apply_agent.py batch urls.txt [--submit]  # one URL per line

Browser: the agent attaches to your real Chrome over CDP (http://127.0.0.1:9222), so Google login works.
Use --bundled to fall back to Playwright's own test Chromium (Google login will usually be blocked there).

Safety:
  * Default is dry-run. The agent can only press the final submit button via the
    `submit_application` tool, and that tool is a no-op unless --submit is passed.
  * Questions the agent cannot answer from profile.json are asked in your terminal,
    and your answer is saved to profile.json -> "answers" for next time.
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

from adapters import adapter_for, form_hosts

BASE = Path(__file__).parent.resolve()
RUNTIME = BASE / "runtime"
PROFILE_PATH = RUNTIME / "profile.json"
BROWSER_DIR = RUNTIME / "browser_profile"  # only used with --bundled
CHROME_DIR = RUNTIME / "chrome_profile"    # your real Chrome's dedicated profile (login lives here)
CDP_URL = os.environ.get("CHROME_CDP", "http://127.0.0.1:9222")
SHOTS_DIR = RUNTIME / "screenshots"
RESULTS = RUNTIME / "results.jsonl"
MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-5")
MAX_STEPS = int(os.environ.get("AGENT_MAX_STEPS", "40"))

PROFILE_TEMPLATE = {
    "full_name": "Your Name",
    "email": "you@example.com",
    "phone": "+91-0000000000",
    "location": "Bengaluru, India",
    "linkedin": "",
    "github": "",
    "portfolio": "",
    "resume_path": "/absolute/path/to/resume.pdf",
    "current_company": "",
    "years_experience": "0",
    "notice_period": "Immediate",
    "expected_salary": "",
    "work_authorization": "Authorized to work in India",
    "willing_to_relocate": "Yes",
    "summary": "Final-year engineering student; Python, FastAPI, LangChain, agentic AI.",
    "answers": {},  # learned answers: {"question text": "answer"}
}

# ---------------------------------------------------------------- page snapshot

TAG_JS = """
(prefix) => {
  const sel = 'input, select, textarea, button, a[href], [role=button], [role=checkbox], [role=radio], [role=combobox]';
  document.querySelectorAll('[data-ag-id]').forEach(x => x.removeAttribute('data-ag-id'));
  const out = [];
  let n = 0;
  const vis = (e) => {
    const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return (r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none') || e.type === 'file';
  };
  const labelOf = (e) => {
    let t = '';
    if (e.id) { const l = document.querySelector('label[for="' + CSS.escape(e.id) + '"]'); if (l) t = l.innerText; }
    if (!t && e.closest('label')) t = e.closest('label').innerText;
    if (!t) t = e.getAttribute('aria-label') || '';
    if (!t && e.getAttribute('aria-labelledby')) {
      t = e.getAttribute('aria-labelledby').split(' ').map(i => (document.getElementById(i) || {}).innerText || '').join(' ');
    }
    if (!t) t = e.placeholder || e.name || '';
    if (!t && (e.type === 'radio' || e.type === 'checkbox')) { const p = e.closest('fieldset'); if (p) t = (p.querySelector('legend') || {}).innerText || ''; }
    return (t || '').replace(/\\s+/g, ' ').trim().slice(0, 200);
  };
  // question text: climb ancestors and scan preceding siblings for the
  // nearest heading-like text (learned #395: Internshala keeps question
  // text outside the <label>, in a sibling block above the control)
  const qOf = (e) => {
    let node = e.parentElement;
    for (let up = 0; up < 5 && node; up++) {
      let sib = node.previousElementSibling;
      for (let back = 0; back < 4 && sib; back++) {
        const t = (sib.innerText || '').trim();
        if (t.length > 3) return t.slice(0, 200);
        sib = sib.previousElementSibling;
      }
      node = node.parentElement;
    }
    return '';
  };
  document.querySelectorAll(sel).forEach((e) => {
    if (!vis(e) || e.disabled && e.tagName !== 'BUTTON') return;
    n += 1;
    const id = prefix + n;
    e.setAttribute('data-ag-id', id);
    const tag = e.tagName.toLowerCase();
    const item = { id, tag, type: e.type || e.getAttribute('role') || '' };
    if (e.disabled) item.disabled = true;
    if (tag === 'button' || tag === 'a' || item.type === 'button') {
      item.text = (e.innerText || e.value || e.getAttribute('aria-label') || '').replace(/\\s+/g, ' ').trim().slice(0, 100);
    } else {
      item.label = labelOf(e);
      item.q = qOf(e);
      if (tag === 'select') item.options = Array.from(e.options).map(o => o.text.trim()).slice(0, 60);
      if (e.type === 'radio' || e.type === 'checkbox') {
        item.checked = e.checked; item.option = (e.value || '').slice(0, 80);
        if (e.name) {
          item.gname = e.name;
          // visible text of every sibling control in the same group
          try {
            const list = Array.from(
              document.querySelectorAll('input[type=radio][name="' + CSS.escape(e.name) + '"], input[type=checkbox][name="' + CSS.escape(e.name) + '"]')
            );
            item.group_options = list.map(r => ((r.parentElement || r).innerText || r.value || '').replace(/\\s+/g, ' ').trim().slice(0, 100)).filter(Boolean);
            item.group_index = list.indexOf(e);
          } catch (err) {}
        }
      } else if (e.type !== 'file') item.value = (e.value || '').slice(0, 120);
      if (e.required || e.getAttribute('aria-required') === 'true') item.required = true;
    }
    if (e.getAttribute('aria-invalid') === 'true') item.invalid = true;
    out.push(item);
  });
  return { elements: out, text: (document.body ? document.body.innerText : '').replace(/\\n{3,}/g, '\\n\\n').slice(0, 3500) };
}
"""


def snapshot(page):
    """Tag interactive elements in every frame; return (state, {id: frame})."""
    elements, texts, frame_of = [], [], {}
    main_text = ""
    for i, fr in enumerate(page.frames):
        try:
            res = fr.evaluate(TAG_JS, f"f{i}-")
        except Exception:
            continue
        for el in res["elements"]:
            frame_of[el["id"]] = fr
        elements += res["elements"]
        if res["text"].strip():
            if i == 0:  # frames[0] is the main document (iframes carry
                main_text = res["text"]  # hidden challenge/captcha plumbing)
            texts.append(res["text"])
    state = {"url": page.url, "title": page.title(), "page_text": "\n---\n".join(texts)[:5000],
             "main_text": main_text[:5000], "elements": elements}
    return state, frame_of


def locate(frame_of, el_id):
    fr = frame_of.get(el_id)
    if fr is None:
        raise ValueError(f"unknown element id {el_id}")
    return fr.locator(f'[data-ag-id="{el_id}"]').first


def apply_adapter(ad, state):
    """Attach adapter patterns/detections to the page state so the LLM or the
    instructor sees per-site facts (review step, confirmation, walls)."""
    blob = "\n".join([state.get("main_text") or "", state.get("page_text") or "",
                      state.get("title") or ""])
    state["adapter"] = {
        "name": getattr(ad, "NAME", "generic"),
        "apply_hint": getattr(ad, "APPLY_PATTERN", None),
        "on_review_step": bool(re.search(getattr(ad, "REVIEW_PATTERN", r"(?!)"), blob, re.I)),
        "confirm_submitted": bool(re.search(getattr(ad, "CONFIRM_PATTERN", r"(?!)"), blob, re.I)),
        "wall_detected": any(re.search(p, blob, re.I)
                             for p in getattr(ad, "BLOCK_PATTERNS", ())),
    }
    return state


# ---------------------------------------------------------------- LLM decision

TOOLS = [
    {"name": "fill", "description": "Type text into a text/email/tel/number/textarea element (replaces existing value).",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}, "value": {"type": "string"}}, "required": ["id", "value"]}},
    {"name": "select", "description": "Choose an option in a <select> by its visible text.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}, "option": {"type": "string"}}, "required": ["id", "option"]}},
    {"name": "check", "description": "Check a checkbox or choose a radio button.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "click", "description": "Click a button/link (Apply, Continue, Next, Review, etc). NOT for the final submit.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "upload_resume", "description": "Upload the resume file into an input[type=file].",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "ask_human", "description": "Ask the human a question when the answer is not in the profile (custom questions, passwords, OTP, captcha).",
     "input_schema": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}},
    {"name": "submit_application", "description": "Press the FINAL submit button of the application, only when every required field is filled and the form is on its last/review step.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "done", "description": "Finish. status: submitted | dry_run_ready | already_applied | failed | needs_human.",
     "input_schema": {"type": "object", "properties": {"status": {"type": "string"}, "summary": {"type": "string"}}, "required": ["status", "summary"]}},
]

SYSTEM = """You operate a web browser to complete a job application for the candidate described in PROFILE.
Each turn you get the current page (URL, visible text, and interactive elements with ids) and your recent actions.
Call exactly ONE tool per turn.

Rules:
- Answer only from PROFILE (including profile.answers). Never invent facts about the candidate. If a required answer is
  missing, call ask_human. Honest answers only; for yes/no eligibility questions use the profile.
- Fill required fields first, then click Continue/Next/Review. If a field has aria 'invalid', fix it.
- Upload the resume when a file input is present and no resume is attached yet.
- Uncheck nothing that is a legal consent unless asked; marketing/newsletter checkboxes: leave unchecked.
- If you see a login wall, captcha, OTP, or "verify you are human", call ask_human so the person can handle it.
- If the page says the job is closed/expired or you already applied, call done with that status.
- On the final review step, call submit_application with the submit button id. After submission is confirmed
  (thank-you / 'application submitted' text), call done(status='submitted').
- If stuck after several attempts, call done(status='failed')."""


def decide(client, profile, goal_url, history, state):
    user = (
        f"GOAL: apply to the job at {goal_url}\n\nPROFILE:\n{json.dumps(profile, indent=2)}\n\n"
        f"RECENT ACTIONS:\n{json.dumps(history[-12:], indent=1)}\n\nCURRENT PAGE:\n{json.dumps(state, indent=1)}"
    )
    resp = client.messages.create(
        model=MODEL, max_tokens=700, system=SYSTEM, tools=TOOLS,
        tool_choice={"type": "any"}, messages=[{"role": "user", "content": user}],
    )
    for block in resp.content:
        if block.type == "tool_use":
            return block.name, block.input
    return "done", {"status": "failed", "summary": "model returned no tool call"}


# ---------------------------------------------------------------- agent loop

def human_pause(msg):
    print(f"\n[HUMAN NEEDED] {msg}")
    try:
        return input("   answer / press Enter when done > ").strip()
    except (EOFError, OSError):              # non-interactive run (scripted)
        print("[human_pause] no interactive stdin - cannot wait for a human")
        return None


def latest_page(ctx, current):
    pages = [p for p in ctx.pages if not p.is_closed()]
    return pages[-1] if pages and pages[-1] != current else current


# ---------------------------------------------------------------- tab identity
# One tab per job application. A run reuses an existing tab for the same job
# (resume mid-form), follows only pages belonging to the same application, and
# closes the tab when the application reached a terminal success.

def url_key(url):
    """Stable identity of the job a tab belongs to."""
    from urllib.parse import urlparse, parse_qs
    try:
        q = parse_qs(urlparse(url).query)
        if "jk" in q:                      # indeed viewjob
            return "indeed-jk-" + q["jk"][0]
        pb = (q.get("pingbackUrl") or [""])[0]   # smartapply carries the jk
        pq = parse_qs(urlparse(pb).query)
        if "jk" in pq:
            return "indeed-jk-" + pq["jk"][0]
        p = urlparse(url)
        return p.netloc.lower() + p.path.strip("/")
    except Exception:
        return url


def find_reusable_page(ctx, url):
    """An open tab already working on this exact job (resume, don't restart)."""
    key = url_key(url)
    for pg in ctx.pages:
        if pg.is_closed():
            continue
        try:
            if url_key(pg.url) == key:
                return pg
        except Exception:
            continue
    return None


def sticky_page(holder, ctx):
    """Adopt any tab that legitimately belongs to this application; otherwise
    stay on the current page. Never jump to an unrelated 'newest' tab."""
    cur = holder["page"]
    urls = [pg for pg in ctx.pages if not pg.is_closed()]

    if not cur.is_closed():
        cur_host = urlparse(cur.url).netloc.lower() if cur.url else ""
        if cur_host not in form_hosts():
            # an opened-in-new-tab application form for the SAME job takes over
            same_job = [p for p in urls if p is not cur
                        and url_key(p.url) == holder["key"]
                        and urlparse(p.url).netloc.lower() in form_hosts()]
            if len(same_job) == 1:
                holder["page"] = same_job[0]
                return holder["page"]
        return cur

    # current tab died: prefer a tab of the same job, else the newest page
    for pg in urls:
        if url_key(pg.url) == holder["key"]:
            holder["page"] = pg
            return pg
    if urls:
        holder["page"] = urls[-1]
    return holder["page"]


CLOSE_ON_DONE = ("submitted", "already_applied", "duplicate", "closed")


def _slate_residue(page):
    """True when the tab is showing a POST-SUBMIT slate instead of the job
    page. Learned (recorded, #443): a needs_human-done tab keeps the
    post-submit 'Recommended jobs for you' page; resuming it makes the
    agent interact with recommendations (a View details click) and
    submit an UNRELATED job. The slate header can sit beyond the 3500-char
    main_text slice, so probe innerText generously."""
    try:
        t = (page.evaluate(
            "() => (document.body && document.body.innerText) || ''") or "")
        t = t[:20000].lower()
    except Exception:
        return False
    return bool(re.search(
        r"recommended (jobs|internships)( for you)?|application "
        r"(has been|was) (submitted|sent)|thanks(:)? for applying",
        t, re.I))


# Tab policy (user rule 2026-11-07): a run that needs a human (login wall,
# captcha, missing answer) LEAVES ITS TAB OPEN for the human to work in; it
# is protected from being hijacked by the next job. Terminal-success runs
# close ONLY their own tab (tab-per-job success rule). The browser never
# holds more than MAX_OPEN_TABS tabs - trimming (when over the cap) spares
# protected human tabs.
MAX_OPEN_TABS = int(os.environ.get("AGENT_MAX_TABS", "12"))
_HUMAN_TABS = {}      # url_key -> url noted while the tab waits for a human


def _mark_human_tab(url, page):
    _HUMAN_TABS[url_key(url)] = page.url


def _benign_pages(ctx, cur=None):
    """Open tabs that are NOT protected human tabs (and not `cur`)."""
    out = []
    for pg in ctx.pages:
        if pg.is_closed():
            continue
        if cur is not None and pg is cur:
            continue
        try:
            if url_key(pg.url) in _HUMAN_TABS:
                continue
        except Exception:
            pass
        out.append(pg)
    return out


def _close_tab(ctx, page):
    """Close this job's tab only; keep Chrome alive with a blank tab if it
    happened to be the last one."""
    rest = [p for p in ctx.pages if not p.is_closed() and p is not page]
    try:
        page.close()
    except Exception:
        return
    if not rest:
        try:
            ctx.new_page()
        except Exception:
            pass


def consolidate_tabs(ctx, keep=None):
    """Tab cap enforcement: NEVER more than MAX_OPEN_TABS tabs open.

    Deliberate change of the Phase 0.5 single-tab sweep: protected human
    tabs (login/captcha waits) and every other open window survive; over
    the cap only benign leftovers close, oldest first.
    """
    pages = [pg for pg in ctx.pages if not pg.is_closed()]
    over = len(pages) - MAX_OPEN_TABS
    if over <= 0:
        return pages[0] if pages else None
    for pg in _benign_pages(ctx):
        if over <= 0:
            break
        try:
            pg.close()
            over -= 1
        except Exception:
            pass
    pages = [pg for pg in ctx.pages if not pg.is_closed()]
    return pages[0] if pages else None


def run_application(ctx, client, profile, url, submit, decide_fn=None, source=None):
    decide_fn = decide_fn or (lambda *a: decide(client, *a))
    ad = adapter_for(url, source)
    holder = {"key": url_key(url)}
    page = find_reusable_page(ctx, url)
    resumed = page is not None
    if resumed:
        print(f"[tab] resuming existing tab: {page.url[:90]}")
        if _slate_residue(page):
            print("[tab] post-submit slate residue detected - reloading job page")
            resumed = False               # force fresh navigation below
        else:
            try:
                page.bring_to_front()
            except Exception:
                pass
    else:
        # tab-per-job with a cap (user rule 2026-11-07): one fresh tab per
        # job; protected human tabs (login/captcha waits) are never
        # hijacked; the browser never exceeds MAX_OPEN_TABS tabs.
        while True:
            open_pages = [pg for pg in ctx.pages if not pg.is_closed()]
            if len(open_pages) < MAX_OPEN_TABS:
                break
            benign = _benign_pages(ctx)
            if not benign:
                break               # only protected tabs left - respect them
            try:
                benign[0].close()
            except Exception:
                break
        try:
            page = ctx.new_page()
        except Exception:
            alive = _benign_pages(ctx)
            if not alive:
                raise
            page = alive[0]
    holder["page"] = page
    history, status, summary = [], "failed", "max steps reached"
    SHOTS_DIR.mkdir(exist_ok=True)
    if not resumed:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            _close_tab(ctx, page)
            return "failed", f"could not open url: {e}"

    for step in range(1, MAX_STEPS + 1):
        page.wait_for_timeout(1200)
        page = sticky_page(holder, ctx)
        try:
            page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass
        state, frame_of = snapshot(page)
        state = apply_adapter(ad, state)

        # captcha checks look only at the main document (hidden iframes on
        # Indeed/ATS sites contain "captcha" strings without a visible wall)
        check_text = state.get("main_text") or state["page_text"]
        check_text = check_text.replace(
            "This site is protected by reCAPTCHA and the Google Privacy Policy and Terms of Service apply.", "")
        # smartapply renders this error line on every review page even when
        # the flow works fine - not a real wall (verified across rounds)
        check_text = check_text.replace(
            "Could not connect to the reCAPTCHA service", "").replace(
            "please check your internet connection and reload to get a reCAPTCHA challenge", "")
        if re.search(r"captcha|verify you are (a )?human|unusual traffic", check_text, re.I):
            ans = human_pause("Captcha / bot check detected. Solve it in the browser window.")
            if ans is None:
                _mark_human_tab(url, page)   # left open for the human
                return "needs_human", "captcha/bot-check needs a human solve (window: " + page.url[:80] + ")"
            continue

        name, args = decide_fn(profile, url, history, state)
        print(f"[{step:02d}] {name} {json.dumps(args)[:160]}")
        note = ""
        try:
            if name == "fill":
                locate(frame_of, args["id"]).fill(args["value"], timeout=5000)
            elif name == "select":
                locate(frame_of, args["id"]).select_option(label=args["option"], timeout=5000)
            elif name == "check":
                loc = locate(frame_of, args["id"])
                loc.check(timeout=5000)
                # custom-styled radios/checkboxes sometimes ignore check()
                # (recorded #395): fall back to clicking the control, then
                # its parent label; report an honest note if it never took
                try:
                    if not loc.is_checked(timeout=2000):
                        loc.click(timeout=5000, force=True)
                    if not loc.is_checked(timeout=2000):
                        loc.evaluate(
                            "el => { const l = el.closest('label');"
                            " if (l) l.click(); else el.click(); }")
                    if not loc.is_checked(timeout=2000):
                        note = "check did not take (custom-styled control)"
                except Exception:
                    pass
            elif name == "click":
                el = locate(frame_of, args["id"])
                txt = (el.inner_text(timeout=3000) or el.get_attribute("value") or "").strip()
                if re.search(r"^(submit|send application|submit (your )?application)", txt, re.I):
                    note = "BLOCKED: use submit_application for the final submit button."
                else:
                    el.click(timeout=6000)
            elif name == "upload_resume":
                path = profile.get("resume_path", "")
                if not Path(path).exists():
                    note = f"resume not found at {path}"
                else:
                    locate(frame_of, args["id"]).set_input_files(path, timeout=8000)
            elif name == "ask_human":
                ans = human_pause(args["question"])
                if ans is None:
                    _mark_human_tab(url, page)   # left open for the human
                    return "needs_human", f"question needs a human: {str(args['question'])[:120]}"
                profile.setdefault("answers", {})[args["question"]] = ans
                PROFILE_PATH.write_text(json.dumps(profile, indent=2))
                note = f"human answered: {ans}"
            elif name == "submit_application":
                if not submit:
                    page.screenshot(path=str(SHOTS_DIR / f"{int(time.time())}_ready.png"), full_page=True)
                    return "dry_run_ready", "Form complete; stopped before submit (dry run)."
                locate(frame_of, args["id"]).click(timeout=6000)
                page.wait_for_timeout(3000)
            elif name == "reload":
                try:
                    page.reload(wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(2500)
                    note = "reloaded page"
                except Exception as e:
                    note = f"reload failed: {str(e)[:150]}"
            elif name == "noop":
                page.wait_for_timeout(2500)
                note = "wait: playbook noop (render/AJAX settle)"
            elif name == "done":
                status, summary = args["status"], args["summary"]
                try:
                    # screenshot must NEVER block the run: slow font/CDN
                    # loads can stall full_page shots (seen on Internshala)
                    page.screenshot(path=str(SHOTS_DIR / f"{int(time.time())}_{status}.png"), full_page=True, timeout=8000)
                except Exception:
                    try:
                        page.screenshot(path=str(SHOTS_DIR / f"{int(time.time())}_{status}.png"), timeout=8000)
                    except Exception:
                        pass
                # tab hygiene (Phase 0.5): harvest suggestions from whatever
                # the finished page exposes, then keep exactly ONE tab.
                # needs_human tabs used to linger on slates and mislead the
                # next round - they are consolidated immediately now (the
                # slate-residue probe stays as defence in depth).
                try:
                    # internshala "Recommended internships" intake
                    # (docs/internshala_suggestions.md) - DB-free here
                    from integrations import suggestions as _sug
                    _sug.collect_suggestions(page, url)
                except Exception:
                    pass
                if status in CLOSE_ON_DONE:
                    _close_tab(ctx, page)      # tab-per-job success rule: close ONLY this tab
                else:
                    # needs_human / failed: tab stays OPEN for the human
                    # (login wall / captcha / mid-form state) - protected.
                    _mark_human_tab(url, page)
                    consolidate_tabs(ctx)      # cap enforcement only
                return status, summary
        except Exception as e:
            note = f"ERROR: {str(e)[:200]}"
        history.append({"step": step, "action": name, "args": args, "note": note})
    _mark_human_tab(url, page)               # failed run: tab left OPEN for the human
    consolidate_tabs(ctx)                    # cap enforcement only
    return status, summary


def log_result(url, status, summary):
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "url": url, "status": status, "summary": summary}
    with RESULTS.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"\n=> {status}: {summary}")


def find_chrome():
    cands = []
    sysname = platform.system()
    if sysname == "Windows":
        for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
            if base:
                cands.append(Path(base) / "Google/Chrome/Application/chrome.exe")
    elif sysname == "Darwin":
        cands.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        w = shutil.which(name)
        if w:
            cands.append(Path(w))
    env = os.environ.get("CHROME_PATH")
    if env:
        cands.insert(0, Path(env))
    for c in cands:
        if c.exists():
            return str(c)
    sys.exit("Chrome not found. Set CHROME_PATH to your chrome executable.")


def start_chrome(url="https://accounts.google.com"):
    """Start the user's real Chrome with a debug port and a DEDICATED profile dir.
    (Chrome refuses remote debugging on the default profile, so we use ./chrome_profile.)"""
    port = CDP_URL.rsplit(":", 1)[-1].strip("/")
    CHROME_DIR.mkdir(exist_ok=True)
    subprocess.Popen([find_chrome(), f"--remote-debugging-port={port}", f"--user-data-dir={CHROME_DIR}",
                      "--no-first-run", "--no-default-browser-check", url])
    print(f"Chrome started (debug port {port}, profile {CHROME_DIR}).\n"
          "Log in to Google / Indeed in that window now. Leave it open, then run `apply`.")


def launch(p, headless=False, bundled=False):
    """Return (context, owns_browser). Default: attach to the real Chrome over CDP."""
    if bundled:
        BROWSER_DIR.mkdir(exist_ok=True)
        ctx = p.chromium.launch_persistent_context(
            str(BROWSER_DIR), headless=headless, viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        return ctx, True
    try:
        browser = p.chromium.connect_over_cdp(CDP_URL)
    except Exception:
        sys.exit(f"Cannot reach Chrome at {CDP_URL}. Run `python apply_agent.py chrome` first "
                 "(and close other Chrome windows that use the same chrome_profile).")
    return browser.contexts[0], False


def load_profile():
    if not PROFILE_PATH.exists():
        sys.exit("profile.json missing. Run: python apply_agent.py init")
    return json.loads(PROFILE_PATH.read_text())


from contextlib import contextmanager


@contextmanager
def ensure_chrome():
    """Context manager yielding the user's real-Chrome context over CDP.
    Starts Chrome first if the debug port is not answerable (headful, dedicated
    chrome_profile) so helper scripts (linkedin_monitor, run_round) don't care
    whether Chrome was already running."""
    port = CDP_URL.rsplit(":", 1)[-1].strip("/")
    up = False
    try:
        from urllib.request import urlopen
        with urlopen(f"{CDP_URL}/json/version", timeout=2):
            up = True
    except Exception:
        pass
    launched = False
    if not up:
        start_chrome("about:blank")
        launched = True
        for _ in range(20):                     # up to ~10 s for CDP to listen
            try:
                from urllib.request import urlopen
                with urlopen(f"{CDP_URL}/json/version", timeout=2):
                    break
            except Exception:
                time.sleep(0.5)
        else:
            sys.exit(f"Chrome did not come up on {CDP_URL}.")
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(CDP_URL)
        except Exception as e:
            sys.exit(f"Cannot reach Chrome at {CDP_URL}: {e}")
        yield browser.contexts[0]
        if launched:
            try:
                browser.close()                 # only close what we started
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    ch = sub.add_parser("chrome"); ch.add_argument("url", nargs="?", default="https://accounts.google.com")
    a = sub.add_parser("apply"); a.add_argument("url"); a.add_argument("--submit", action="store_true"); a.add_argument("--bundled", action="store_true")
    b = sub.add_parser("batch"); b.add_argument("file"); b.add_argument("--submit", action="store_true"); b.add_argument("--bundled", action="store_true")
    args = ap.parse_args()

    if args.cmd == "init":
        if PROFILE_PATH.exists():
            sys.exit("profile.json already exists")
        PROFILE_PATH.write_text(json.dumps(PROFILE_TEMPLATE, indent=2))
        print("Created profile.json - edit it, then run `python apply_agent.py chrome` and log in once.")
        return

    if args.cmd == "chrome":
        start_chrome(args.url)
        return

    with sync_playwright() as p:
        import anthropic
        client = anthropic.Anthropic()
        profile = load_profile()
        urls = [args.url] if args.cmd == "apply" else [u.strip() for u in Path(args.file).read_text().splitlines() if u.strip()]
        ctx, owns = launch(p, bundled=args.bundled)
        for u in urls:
            status, summary = run_application(ctx, client, profile, u, args.submit)
            log_result(u, status, summary)
        if owns:
            ctx.close()  # real Chrome is left open so you can review the filled form


if __name__ == "__main__":
    main()
