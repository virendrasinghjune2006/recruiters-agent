"""
playbook.py - the deterministic brain (Tier 1) of the apply agent.

Contract is identical to the LLM/instructor decide functions:
    decide_fn(profile, url, history, state) -> (action_name, args)

Design (docs/form_playbook.md):
  - Two rule tiers, first match wins:
      * TEXT rules: gate on page text (closed/expired, confirmation, walls)
      * ELEMENT rules: inspect the tagged elements (submit button, file
        upload, required fields, flow buttons like Apply/Continue)
  - Honesty: answers come only from profile facts and the user-confirmed
    ANSWER_TABLE; salary/purchases/passwords/DOB escalate, never invent.
  - Failure = state upgrade: rule-misses and stuck loops append to
    brains/patterns.jsonl, then walk the fallback ladder:
        wait (noop) x2 -> reload x2 -> done(needs_human)
    so the round continues with the next job instead of stalling.
  - Stuck detection: identical page fingerprint on successive decide calls
    means nothing moved; the ladder only fires then (a fresh render never
    triggers escalation).

Engine requirements: apply_agent.run_application supports "noop"/"reload"
(they are plain wait/reload there), ask_human / human_pause may return None
on non-interactive runners (engine turns that into needs_human).
"""

import hashlib
import json
import re
import time
from pathlib import Path

HERE = Path(__file__).parent
PATTERNS = HERE / "patterns.jsonl"

# ------------------------------------------------------------- known answers
# User-confirmed candidate facts - honest, never invented.
ANSWER_TABLE = [
    (r"night ?shift", "yes"),
    (r"willing to relocate|open to relocat", "yes"),
    (r"can you join|notice period|available from|joining date|start immediately|available to start", "immediate"),
    (r"(laptop.{0,15}internet|own.{0,10}(laptop|computer)|internet connection)", "yes"),
    (r"work from office|on ?site work|work from home", "yes"),
    (r"available for (the )?(full|complete|whole)|for (a )?6 ?month|duration of the internship", "yes"),
    (r"(proficien|level|rating|scale).{0,20}english|english.*(proficien|level)", "4"),
    (r"azure|aws|any cloud", "no - conceptual knowledge only, no hands-on cloud experience so far"),
    (r"power ?bi|tableau", "no - no hands-on Power BI/Tableau yet"),
    (r"case study|demo|presentation.*(made|given)", "yes - made project demo presentations during college coursework"),
    # learned 2026-11-03 (fresher-form add-ons, see patterns.jsonl):
    # willingness/comfort defaults + a fresher-derivable experience fact.
    # "0" months of BD experience is honest given years_experience = 0.
    (r"months of (experience|sales)|how many months|how many years of experience", "0"),
    (r"confirm your availability|your availability|are you available", "immediate"),
    (r"(cold ?calls?|sales ?calls?|calling)", "yes"),      # comfort w/ calls
    (r"6 ?days a week|six ?days a week|comfortable working (long|6|six)", "yes"),
]

# Questions that must NEVER be auto-answered: escalate instead of inventing.
ASK_TABLE = [
    r"expected (salary|stipend|ctc|pay|compensation)",
    r"current (salary|stipend|ctc)",
    r"\bgender\b",
    r"\bdob\b|date of birth",
    r"password|otp|\bpin\b",
    r"driving licen[cs]e|vehicle",
    r"already applied to .*on ?- ?campus",
    r"paid (course|tool|certificate)|purchase|payment|deposit",
    r"aadhaar|pan ?card|voter ?id",
    r"reference (name|contact)",
    r"\bpromo( )?code\b|coupon",
]

PROFILE_ALIASES = (
    (r"your (full )?name|applicant name|candidate name|student name", "full_name"),
    (r"\be-?mail\b", "email"),
    (r"\bphone\b|mobile|whatsapp", "phone"),
    (r"linkedin", "linkedin"),
    (r"github", "github"),
    (r"portfolio|website|blog", "portfolio"),
    (r"cover letter|why should .{0,12}(be )?hired|hiring you|why should we|"
     r"why do you want|tell us about yourself|"
     r"about yourself|career goal|anything else|additional (information|details)|"
     r"describe your|what do you know|expectation from|what are your", "summary"),
    (r"city|location|based (in|out of)|address", "location"),
    (r"work authorization|eligible to work|sponsor|visa", "work_authorization"),
)


def _record(event, url, detail):
    """Append one observed state / escalation to the learned-patterns log."""
    row = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "event": event,
           "url": url, "detail": detail}
    try:
        with open(PATTERNS, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ------------------------------------------------------------------ helpers

def _els(state):
    return state.get("elements") or []


def _blob(state):
    t = []
    for el in _els(state):
        for k in ("text", "label", "option"):
            if el.get(k):
                t.append(el[k])
    return "\n".join(t) + "\n" + (state.get("main_text") or "") + \
        "\n" + (state.get("page_text") or "")


def _find_el(regex, tag=None, type_=None, exclude=None):
    """Match elements by their text/label/option."""
    rx = re.compile(regex, re.I)
    for el in ELS:
        if tag and el.get("tag") != tag:
            continue
        if type_ is not None and (el.get("type") or "") != type_:
            continue
        hay = " ".join(str(el.get(k) or "") for k in ("text", "label", "option", "value"))
        hay = " ".join(hay.split())          # normalize all whitespace
        if rx.search(hay):
            if exclude and re.search(exclude, hay, re.I):
                continue
            return el
    return None


ELS = []          # set by decide_fn for the current snapshot


def _answer(profile, text):
    """Deterministic, honest answer for a question label."""
    q = (text or "").lower().strip()
    for pattern, val in ANSWER_TABLE:
        if re.search(pattern, q):
            return val
    for pattern in ASK_TABLE:
        if re.search(pattern, q):
            return None                      # never invent - escalate
    for pattern, key in PROFILE_ALIASES:
        if re.search(pattern, q):
            val = profile.get(key or "")
            if val:
                return val
    # custom answers captured during past rounds (profile.answers)
    ans = profile.get("answers") or {}
    for k, v in ans.items():
        if v and len(k) > 6 and re.search(r"\b" + re.escape(k.lower()[:40]), q):
            return v
    return None


def _select_best(el, wanted):
    """Match a wanted value to a <select> option label."""
    opts = [o for o in (el.get("options") or [])]
    if not opts:
        return None
    w = (wanted or "").lower().strip()
    yes_re = re.compile(r"^\s*(yes|y|true|ok)\b")
    no_re = re.compile(r"^\s*no\b")
    if yes_re.match(w):
        for o in opts:
            if yes_re.match(o.lower()):
                return o
        for o in opts:                       # "Yes, listed above" style
            if re.match(r"^\s*yes", o.lower()):
                return o
        return None
    if no_re.match(w):
        for o in opts:
            if no_re.match(o.lower()):
                return o
        return None
    m = re.match(r"^(\d+)(\.\d+)?$", w)      # scales: english 4/5 etc.
    if m:
        n = m.group(1)
        for o in opts:
            os_ = o.lower().strip()
            if os_ == n or os_.startswith(n + "/") or os_.startswith(n + " ") \
               or re.match(r"^" + re.escape(n) + r"\b", os_):
                return o
        return None
    for o in opts:
        if w and w in o.lower():
            return o
    return None


def _pick_radio(el, wanted):
    """True when THIS radio element is the one to (pre)check."""
    if el.get("checked"):
        return False
    w = (wanted or "").lower().strip()
    o = (el.get("option") or "").lower().strip()
    if not o:
        return False
    yes_re = re.compile(r"^\s*(yes|y|true|ok|immediate|4)\b")  # 4 = english lvl
    no_re = re.compile(r"^\s*no\b")
    m = re.match(r"^(\d+)(\.\d+)?$", w)
    if m:
        return o == m.group(1) or o.startswith(m.group(1) + "/") or \
            o.startswith(m.group(1) + " ")
    if yes_re.match(w):
        return yes_re.match(o) is not None
    if no_re.match(w):
        return no_re.match(o) is not None
    return w and w in o


def _fingerprint(state):
    seed = json.dumps(
        [(e.get("id"), e.get("text") or e.get("label"),
          e.get("value") or e.get("checked"), e.get("invalid")) for e in _els(state)],
        sort_keys=True) + "|" + (state.get("title") or "")
    return hashlib.md5(seed.encode()).hexdigest()


# --------------------------------------------------------- element actions

def _required_pending():
    """Unfilled required fields, in DOM order.

    HTML5 radio semantics: one member checked answers the whole group
    (same `name`), so sibling radios of a satisfied group are not pending.
    """
    satisfied = {el.get("gname") for el in ELS
                 if el.get("type") == "radio" and el.get("checked")
                 and el.get("gname")}
    pending = []
    for el in ELS:
        if not el.get("required"):
            continue
        tag = el.get("tag")
        if tag == "input" and el.get("type") in (None, "", "text", "email", "tel", "number"):
            if not (el.get("value") or "").strip():
                pending.append(el)
        elif tag == "textarea":
            if not (el.get("value") or "").strip():
                pending.append(el)
        elif tag == "select" and not (el.get("value") or "").strip():
            pending.append(el)
        elif el.get("type") in ("radio", "checkbox"):
            if el.get("type") == "radio" and el.get("gname") in satisfied:
                continue
            if not el.get("checked"):
                pending.append(el)
        elif el.get("type") == "file":
            pending.append(el)
    return pending


def _real_submit():
    """The FINAL submit button (input[type=submit] or bold submit label)."""
    for el in ELS:
        if el.get("tag") == "input" and el.get("type") == "submit":
            return el
    for el in ELS:
        if el.get("tag") == "button" and not el.get("disabled") and re.match(
                r"^(submit|send application|submit (your )?application)$",
                (el.get("text") or "").strip(), re.I):
            return el
    # a disabled submit = engine wedge (Indeed failed-recaptcha case):
    # surface it so the ladder reloads instead of clicking a dead button
    for el in ELS:
        if el.get("tag") == "button" and el.get("disabled") and re.match(
                r"^(submit|submit application)$",
                (el.get("text") or "").strip(), re.I):
            return {"__disabled__": True, "id": el["id"]}
    return None


def _flow_button():
    """Buttons/links that advance a flow - never the FINAL submit.

    'view details' is deliberately NOT a flow button: it matched the
    "View details" cards inside the post-submit "Recommended" slate,
    walking the agent onto UNRELATED slate jobs (recorded leaks: Skipto
    AI, Codeatrix, Agile Vortex, Hope Behind Tails, Queens Cyber).
    Internshala flows advance via Apply now."""
    el = _find_el(
        r"^(apply( now)?|easy apply|continue|next|start|proceed|press to apply|check status)$")
    if el:
        return el
    # links like "apply" as bare anchors
    return None


# --------------------------------------------------------------- brain flow
_LADDER = {}      # url -> stuck count
_FP = {}          # url -> last fingerprint
_FP_HIST = {}     # url -> recent fingerprints (alternating toggle detection)
_RULE_MEM = {}    # url -> (fingerprint, rule, repeat count)


def _check_stuck(url, state):
    fp = _fingerprint(state)
    prev = _FP.get(url)
    _FP[url] = fp
    return prev == fp


def _escalate(profile, url, kind, detail=""):
    n = _LADDER[url] = _LADDER.get(url, 0) + 1
    _record("fallback", url, f"esc#{n} kind={kind} {detail}"[:180])
    kind_wait = kind in ("loading", "review-wait")
    if kind_wait and n <= 3:
        return ("noop", {"msg": f"playbook: wait {kind} ({n}/3)"})
    if n <= 5:
        return ("reload", {"msg": f"playbook: reload attempt {n}"})
    _record("needs_human", url, f"playbook ladder exhausted (kind={kind}) {detail}"[:160])
    return ("done", {"status": "needs_human",
                     "summary": f"playbook: needs human ({kind}) {detail}"[:160]})


def _unmatch(profile, url, label):
    """Escalation for a required field the playbook cannot answer honestly.

    User policy 2026-11-03: applications that REQUIRE a portfolio/work link
    or LinkedIn/Instagram/social profile are HARD-SKIPPED (we will not
    fabricate links, and the candidate maintains none). They end as an
    honest 'skipped' status instead of a retry-able needs_human.
    """
    _record("cannot_answer", url, f"field: {label}"[:160])
    return ("done", {"status": "needs_human",
                     "summary": f"playbook cannot answer honestly: {label}"[:160]})


# User-confirmed 2026-11-03: hard-skip any form demanding portfolio /
# social-profile links. Empty profile values for these remain honest.
PORTFOLIO_ASK_RX = re.compile(r"portfolio|linkedin|instagram|behance|"
                              r"dribbble|social media profile|"
                              r"twitter|github link", re.I)


# ------------------------------------------------------------ TEXT rules
# (name, regex, fn(profile, url, state, m) -> res | None)

TEXT_RULES = [
    ("closed_expired",
     re.compile(r"applications are closed|no longer accepting|"
                r"position has been (filled|closed)|job has expired|"
                r"internship is closed|not accepting applications", re.I),
     lambda profile, url, state, m:
         ("done", {"status": "closed", "summary": "closed/expired on page"})),
    ("already_applied",
     re.compile(r"you have already applied|already applied for this "
                r"internship|already applied to this job", re.I),
     lambda profile, url, state, m:
         ("done", {"status": "already_applied", "summary": "site says already applied"})),
    ("confirm_submitted",
     re.compile(r"application (has been|was) (submitted|sent)|"
                r"thanks(:)? for applying|your response has been recorded|"
                r"recommended (jobs|internships)( for you)?\b", re.I),
     lambda profile, url, state, m:
         ("done", {"status": "submitted",
                   "summary": "confirmation text: " + m.group(0)[:60]})),
    ("wall",
     re.compile(r"additional verification required|attention required|"
                r"access denied|checking your browser", re.I),
     lambda profile, url, state, m:
         _escalate(profile, url, "wall", m.group(0)[:50])),
]

# ---------------------------------------------------------- ELEMENT rules
# (name, fn(profile, url, state) -> res | None) - first match wins


LOAD_WAIT = {}    # url -> noop waits spent while actionable elements exist


def _toast_visible(state):
    return bool(re.search(
        r"loading,? please wait|please wait|preparing (your|the) review|"
        r"submitting your application",
        (state.get("main_text") or "") + "\n" + (state.get("page_text") or ""),
        re.I))


def _r_loading(profile, url, state):
    """Internshala's 'Loading, please wait...' toast is NON-BLOCKING
    (recorded edge case). Wait generously while actionable elements exist;
    only treat loading as blocking when the page is blank (no elements)."""
    if not _toast_visible(state):
        LOAD_WAIT.pop(url, None)
        return None
    actionable = bool(_required_pending() or _real_submit() or
                      _flow_button() or
                      any(el.get("type") == "file" for el in ELS))
    if not actionable:
        return _escalate(profile, url, "loading", (state.get("title") or "")[:60])
    n = LOAD_WAIT[url] = LOAD_WAIT.get(url, 0) + 1
    if n <= 2:
        return ("noop", {"msg": f"playbook: toast non-blocking, wait {n}/2"})
    return None                              # fall through; rules act on it


def _r_submit(profile, url, state):
    el = _real_submit()
    if el:
        if el.get("__disabled__"):
            return _escalate(profile, url, "disabled-submit",
                             f"submit disabled: {el['id']}")
        # Learned #395/#443: firing submit with unanswered required radios
        # bounces (client validation) and burns a tab - the honest move is
        # to refuse BEFORE clicking; ladder gives a reload second-chance,
        # then escalates without any submit side-effect.
        unanswered = [x for x in _required_pending()
                      if x.get("type") in ("radio", "checkbox")
                      and not x.get("checked")]
        if unanswered:
            rec = "; ".join((x.get("option") or "?")[:12]
                            for x in unanswered[:3])
            return _escalate(profile, url, "unanswered-required-radios",
                             f"submit blocked ({rec})"[:100])
        # Settle gate (learned #395/#393): questions load late inside the
        # freshers form; a fingerprint that differs from the previous
        # decide means the form may still be revealing fields. Hold one
        # decide so the next snapshot tags them before we fire.
        if _fingerprint(state) != _FP_PREV.get(url):
            return ("noop", {"msg": "playbook: holding submit - form still "
                                    "settling"})
        SUBMIT_SENTINEL[url] = 0            # arm the post-submit guard
        return ("submit_application", {"id": el["id"]})
    return None


_UPLOADED = {}    # url -> {file el id: attempts} for upload-loop protection


def _has_question(label):
    """True when a label carries question text (not just an option word)."""
    return bool(label) and not re.fullmatch(
        r"(?i)\s*(yes|no|y|n|true|false|ok|na|n/a|none|male|female|other|"
        r"\d+|immediate|agree|accept)\s*", (label or "").strip())


def _r_upload(profile, url, state):
    """Upload only with form context (a real application form is open).

    Learned (recorded): Internshala fresher-job detail pages carry a HIDDEN
    file input plus "Apply now"; uploading blind targets the hidden control
    and wedges the flow. So:
      - form context (required fields / select / submit) -> upload the LAST
        file input (modal form controls come after detail-page content)
      - otherwise, when a flow button (Apply now) is visible -> skip; open
        the form first
      - bare upload page -> first visible file input
    """
    files = [el for el in ELS if el.get("type") == "file"]
    if not files:
        _UPLOADED.pop(url, None)
        return None
    done = _UPLOADED.setdefault(url, {})
    fresh = [el for el in files if el["id"] not in done]
    if not fresh:
        return None                        # uploaded already; let it flow
    form_ctx = bool(_required_pending()) or \
        any(el.get("tag") == "select" for el in ELS) or \
        _real_submit() is not None
    if form_ctx:
        order = {id(el): i for i, el in enumerate(ELS)}
        best = max(fresh, key=lambda el: order[id(el)])
        done[best["id"]] = done.get(best["id"], 0) + 1
        if done[best["id"]] > 2:
            return _escalate(profile, url, "upload-loop",
                             f"file {best['id']} not advancing")
        return ("upload_resume", {"id": best["id"]})
    if _flow_button():
        return None                        # open the form first
    done[files[0]["id"]] = done.get(files[0]["id"], 0) + 1
    return ("upload_resume", {"id": files[0]["id"]})


def _question_candidates(el):
    """Labels to try, best first. Learned #395: the visible question text
    may live outside the <label> - the tagger now exports it in `q`."""
    out, seen = [], set()
    for t in (el.get("label"), el.get("q"), el.get("text")):
        t = (t or "").strip()
        if t and len(t) > 2 and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _pick_radio_group(el, wanted):
    """True when THIS control matches `wanted` by option value OR by the
    visible option text of its own position in the group (availability
    radios carry the real wording, e.g. 'Yes, I am available to join
    immediately'). Only the control's OWN slot is matched, so checking
    picks the right member of the group."""
    if _pick_radio(el, wanted):
        return True
    if el.get("checked"):
        return False
    w = (wanted or "").lower().strip()
    opts = el.get("group_options") or []
    gi = el.get("group_index")
    if isinstance(gi, int) and 0 <= gi < len(opts):
        low = opts[gi].lower()
        if re.match(r"^(\d+)(\.\d+)?$", w):
            return low == w or low.startswith(w + "/") or low.startswith(w + " ")
        return bool(w) and w in low
    # no index known - fall back to scanning (ambiguous groups only)
    for txt in opts:
        low = txt.lower()
        if re.match(r"^(\d+)(\.\d+)?$", w):
            if low == w or low.startswith(w + "/") or low.startswith(w + " "):
                return True
        elif w and w in low:
            return True
    return False


def _r_fill(profile, url, state):
    for el in _required_pending():
        tags = _question_candidates(el)
        label = tags[0] if tags else ""
        tag = el.get("tag")
        if el.get("type") == "file":
            continue                          # upload rule handles it
        if el.get("type") in ("radio", "checkbox"):
            # find the QUESTION for the group: label, then tagger-exported
            # context `q`. Answering bare options blind = guessing - skip.
            question = next((t for t in tags if _has_question(t)), "")
            if question:
                want = _answer(profile, question)
                if want and _pick_radio_group(el, want):
                    return ("check", {"id": el["id"]})
                # honest unknown -> keep going (submit rule will refuse)
                continue
            want = None
            for t in tags:                    # no question: try option text
                want = _answer(profile, t)
                if want:
                    break
            if want and _pick_radio_group(el, want):
                return ("check", {"id": el["id"]})
            _record("no_question_label", url,
                    f"option-only control: {label}"[:120])
            continue
        want = None
        for t in tags:
            want = _answer(profile, t)
            if want:
                break
        if want is None:
            lc = " ".join(tags)[:90]
            if PORTFOLIO_ASK_RX.search(lc):
                _record("portfolio_skip", url,
                        f"user policy hard-skip (field: {lc[:60]})")
                return ("done", {"status": "skipped",
                                 "summary": "form requires a portfolio/"
                                            "social-profile link - skipped "
                                            "per user policy"})
            return _unmatch(profile, url, lc)
        if tag == "select":
            opt = _select_best(el, want)
            if opt:
                return ("select", {"id": el["id"], "option": opt})
            continue                          # try next required field
        return ("fill", {"id": el["id"], "value": want})
    # required set complete? advance via continue/next/apply button
    return None


def _r_flow(profile, url, state):
    el = _flow_button()
    if el:
        # Internshala "Apply now" on detail pages should open the modal;
        # engine blocks accidental submit-labeled clicks
        return ("click", {"id": el["id"]})
    return None


def _r_stuck(profile, url, state):
    fp = _fingerprint(state)
    prev = _FP.get(url)
    _FP[url] = fp
    hist = _FP_HIST.setdefault(url, [])
    alternating = fp in hist                 # seen before (A-B-A toggle)
    hist.append(fp)
    del hist[:-3]
    if prev != fp and not alternating:
        _LADDER[url] = 0
        return None
    kind = "stuck" if prev == fp else "alternating-modal"
    return _escalate(profile, url, kind, (state.get("title") or "")[:60])


_ALRU = re.compile(r"^already applied\b", re.I)


def _r_already_applied(profile, url, state):
    """Bare 'Already applied' apply-control state (button disabled out).

    Learned (traced #450 Cornixe, #448/#449/#451): Internshala detail pages
    render the Apply control as 'Already applied' (usually disabled) when
    THIS account is registered. Page-TEXT matching alone is wrong here:
    detail pages also carry marketing lines like '150+ candidates have
    already applied'. So match the CONTROL's own text. The site-side
    registration makes re-applying pointless and dedupe-blocked anyway."""
    for el in ELS:
        if el.get("tag") not in ("button", "a", "input"):
            continue
        t = (el.get("text") or el.get("label") or el.get("value") or "").strip()
        if _ALRU.match(t):
            _record("already_applied_control", url,
                    f"apply control reads '{t[:40]}'"
                    f"{' (disabled)' if el.get('disabled') else ''}")
            return ("done", {"status": "already_applied",
                             "summary": "apply button reads 'Already applied' "
                                        "- registered previously "
                                        "(verify Applications page)"})
    return None


ELEMENT_RULES = [
    ("already_applied_control", _r_already_applied),
    ("fill_required", _r_fill),
    ("upload", _r_upload),
    ("submit_btn", _r_submit),
    ("flow_button", _r_flow),
    ("loading", _r_loading),
    ("stuck_out", _r_stuck),
]


# ------------------------------------------------------------ the decider

SUBMIT_SENTINEL = {}   # url -> decide-calls since our submit (no confirm yet)
_CONFIRM_RX = re.compile(r"application (has been|was) (submitted|sent)|"
                         r"thanks(:)? for applying|your response has been "
                         r"recorded|recommended (jobs|internships)"
                         r"( for you)?\b|\bis submitted\b", re.I)
_VALIDATION_RX = re.compile(r"this field is required|\bplease (fill|enter|"
                            r"complete|select|answer)\b", re.I)
_FP_PREV = {}          # url -> fingerprint as of the PREVIOUS decide call


def _post_submit_guard(profile, url, state, adapter):
    """After WE clicked submit: one farewell wait, then verify-or-stop.

    Learned (recorded, #226): a submit click that yields no confirmation
    page (validation error or silent success) must NOT be followed by more
    flow clicks - the old engine loop re-opened the form 36 times. Honest
    outcome: mark needs_human 'verify manually' (never assume success).

    Learned (recorded, #395/#393): Internshala fresher forms render
    "This field is required" errors ONLY after the submit click (questions
    load late, so the pre-submit snapshot misses them). That is a
    validation block, not a silent success: disarm the guard and fall
    through to the fill rules, which can now see (and answer) the flagged
    fields. Total escalation budget still applies via the repeating rule
    and the round step cap.
    """
    blob = _blob(state)
    confirmed = adapter.get("confirm_submitted") or _CONFIRM_RX.search(blob)
    if confirmed:
        SUBMIT_SENTINEL.pop(url, None)
        _LADDER.pop(url, None)
        return ("done", {"status": "submitted",
                         "summary": "confirmation after submit"})
    if _VALIDATION_RX.search(blob):
        SUBMIT_SENTINEL.pop(url, None)
        _LADDER.pop(url, None)
        _RULE_MEM.pop(url, None)
        _record("validation_block_recovered", url,
                "submit bounced: required-field errors now visible - "
                "falling back to fill rules")
        return None
    n = SUBMIT_SENTINEL[url] = SUBMIT_SENTINEL.get(url, 0) + 1
    if n == 1:
        return ("noop", {"msg": "playbook: post-submit settle wait"})
    SUBMIT_SENTINEL.pop(url, None)
    _record("post_submit_unconfirmed", url,
            f"no confirmation after submit (page: {(state.get('title') or '')[:60]})")
    return ("done", {"status": "needs_human",
                     "summary": "submit was clicked but no confirmation - "
                                "verify manually (do NOT re-apply blindly)"})


def _decide(profile, url, history, state):
    adapter = state.get("adapter") or {}
    if url in SUBMIT_SENTINEL:
        res = _post_submit_guard(profile, url, state, adapter)
        if res:
            _record("rule_hit", url, f"rule=post_submit_guard -> {res[0]} "
                                     f"{json.dumps(res[1])[:110]}")
        return res
    if adapter.get("confirm_submitted"):
        return ("done", {"status": "submitted", "summary": "adapter confirm pattern"})
    for name, rx, fn in TEXT_RULES:
        m = rx.search(_blob(state))
        if not m:
            continue
        res = fn(profile, url, state, m)
        if res:
            _record("rule_hit", url, f"rule={name} -> {res[0]} "
                                     f"{json.dumps(res[1])[:110]}")
            return res
    for name, fn in ELEMENT_RULES:
        try:
            res = fn(profile, url, state)
        except Exception as e:
            _record("rule_error", url, f"rule {name}: {str(e)[:120]}")
            res = None
        if res:
            # repeating-action escalation: same rule + same page fingerprint
            # 3 decides in a row = the action is not registering (dead
            # button, wedged modal). Ladder, don't hammer.
            fp = _fingerprint(state)
            mem = _RULE_MEM.get(url)
            if mem and mem[0] == fp and mem[1] == name:
                mem = (fp, name, mem[2] + 1)
            else:
                mem = (fp, name, 1)
            _RULE_MEM[url] = mem
            if mem[2] >= 3 and name in ("flow_button", "upload", "fill_required"):
                return _escalate(profile, url, "repeating-action",
                                 f"rule={name} x{mem[2]}")
            _record("rule_hit", url, f"rule={name} -> {res[0]} "
                                     f"{json.dumps(res[1])[:110]}")
            return res
    # nothing matched and page is moving (stuck_out reset the ladder) ->
    # wait briefly rather than hammering rules every 1.2s
    return ("noop", {"msg": "playbook: no rule matched, observing"})


def decide_fn(profile, url, history, state):
    """Wrapper: remembers the previous snapshot's fingerprint so the
    pre-submit settle gate (_r_submit) can tell whether the form has
    finished rendering (late-loading questions) before firing."""
    global ELS
    ELS = _els(state)
    res = _decide(profile, url, history, state)
    try:
        _FP_PREV[url] = _fingerprint(state)
    except Exception:
        pass
    return res
