#!/usr/bin/env python3
"""
contact_share.py - the contact forwarder (Bot 2's core, Telegram-free for now).

Some postings hide a real recruiter contact (email / phone) inside the
description. When found, the apply agent applies AND forwards the contact:

  - emails are delivered as an SMTP mail (reply-ready application note)
  - phone numbers go out as a Telegram message (Bot 2, later) so the user can
    call/WhatsApp immediately
  - with no Telegram creds configured yet, everything still lands in
    contacts.jsonl so nothing is lost, and the Telegram send is a no-op stub

Extraction rules:
  - Indian mobile formats: +91XXXXXXXXXX, 91XXXXXXXXXX, 0XXXXXXXXXX,
    bare 10-digit starting 6-9 (guarded so IDs/years don't match)
  - emails stripped out of common obfuscations: "name (at) domain (dot) com",
    "name[at]domain[dot]com"
  - contact words must appear NEAR the contact (recruiter/jobs lead/coordinator
    kind of words) so a random "support@zomato.com" in boilerplate isn't shared
  - the user's own email/phone and platform no-reply domains never pass
"""
import json
import os
import re
import smtplib
import sys
import time
from datetime import datetime, timezone
from email.mime.text import MIMEText
from pathlib import Path

HERE = Path(__file__).parent.resolve()
RUNTIME = HERE.parent / "runtime"
CONTACTS_LOG = RUNTIME / "contacts.jsonl"

# the candidate - never forward his own details back to him
SELF_EMAILS = {e.lower().strip() for e in os.environ.get(
    "AGENT_SELF_EMAILS", "veersingh16400@gmail.com").split(",") if e.strip()}
SELF_PHONES = {re.sub(r"\D", "", p) for p in os.environ.get(
    "AGENT_SELF_PHONES", "+916398749375,6398749375").split(",") if p.strip()}

# platform/no-reply domains that are never a recruiter's inbox
IGNORED_DOMAINS = {
    "indeed.com", "internshala.com", "linkedin.com", "naukri.com",
    "shine.com", "timesjobs.com", "googlemail.com", "example.com",
    "sentry.io", "wixpress.com",
}
IGNORED_EMAIL_LOCAL = {"noreply", "no-reply", "donotreply", "do-not-reply",
                       "postmaster", "abuse", "privacy", "support",
                       "unsubscribe", "notification", "notifications"}

# words that justify a contact being interesting (within +/- one line)
CONTACT_CONTEXT = re.compile(
    r"recruiter|recruitment|hr|h\.r\.|hiring|talent|coordinator|team|"
    r"organizer|organiser|coordinator|convener|convenor|point of contact|"
    r"call|whatsapp|directly|queries|query|application|apply|resume|cv|"
    r"mobile|phone|contact|reach",
    re.I)

EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+\-]+\s*(?:@|\(\s*at\s*\)|\[\s*at\s*\])\s*"
    r"[A-Za-z0-9.\-]+\s*(?:\.|\(\s*dot\s*\)|\[\s*dot\s*\])\s*"
    r"[A-Za-z]{2,10}")

# Indian phone shapes; bare 10-digit must start 6-9 and not look like a year/range
PHONE_RE = re.compile(
    r"(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}"
    r"|0\d{2,4}[\s\-]?\d{6,8}"
    r"|\+?\d{1,3}[\s\-.]?\d{3}[\s\-.]?\d{4}")


def _clean_email(raw):
    e = re.sub(r"\s*\(at\)\s*|\s*\[at\]\s*", "@", raw, flags=re.I)
    e = re.sub(r"\s*\(dot\)\s*|\s*\[dot\]\s*", ".", e, flags=re.I)
    e = re.sub(r"\s+", "", e).strip(".@").lower()
    if e.count("@") != 1:
        return None
    local, _, domain = e.partition("@")
    if not local or "." not in domain or len(local) > 64:
        return None
    return local + "@" + domain


def _clean_phone(raw):
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    # keep Indian mobiles and believable landlines; drop years/IDs/ranges
    if not (len(digits) == 10 and digits[0] in "23456789"):
        if len(digits) not in (10, 11):
            return None
    if re.fullmatch(r"(19|20)\d{2}", digits[:4]):
        return None
    if digits in SELF_PHONES:
        return None
    return digits


def extract_contacts(text):
    """{'emails': [...], 'phones': [...]} from a JD/post text. Ordered, deduped."""
    if not text:
        return {"emails": [], "phones": []}
    if isinstance(text, (dict, list)):
        text = json.dumps(text, ensure_ascii=False)
    lines = text.splitlines()

    emails, phones, seen_e, seen_p = [], [], set(), set()
    for m in EMAIL_RE.finditer(text):
        e = _clean_email(m.group(0))
        if not e or e in seen_e:
            continue
        local, _, domain = e.partition("@")
        if domain in IGNORED_DOMAINS or domain.endswith(
                tuple("." + d for d in IGNORED_DOMAINS)):
            continue
        if local in IGNORED_EMAIL_LOCAL or local in SELF_EMAILS or e in SELF_EMAILS:
            continue
        seen_e.add(e)
        emails.append(e)
    for m in PHONE_RE.finditer(text):
        p = _clean_phone(m.group(0))
        if not p or p in seen_p:
            continue
        seen_p.add(p)
        phones.append(p)

    return {"emails": emails, "phones": phones}


def _near_contact_word(text, span_start, span_end):
    """Does the contact sit in/near one of CONTACT_CONTEXT's words?"""
    w = max(120, span_end - span_start)
    lo = max(0, span_start - w)
    hi = min(len(text), span_end + w)
    blob = text[lo:hi].replace("\n", " · ")
    hit = CONTACT_CONTEXT.search(blob)
    # a bare signature (name + mobile / email on adjacent lines) also counts
    if hit:
        return True
    frag = " ".join(text[max(0, span_start - 60):span_end + 60].split())
    return bool(re.search(r"[\w.']+\s*[-:_]\s*$", frag.split("@")[0] or "")) \
        and "@" in frag


def is_recruiter_contact(text, email=None, phone=None, judgement=True):
    """Filter out boilerplate/support contacts when `judgement` is on."""
    if not judgement:
        return True
    if email and email.split("@")[0] in CONTACT_CONTEXT.pattern:
        return True
    if email or phone:
        hits = [m for m in (EMAIL_RE, PHONE_RE)
                for mm in ([re.search(re.escape(email or phone), text)]
                           if (email or phone) else [])
                if mm]
        if hits:
            m = hits[0][0]
            return _near_contact_word(text, m.start(), m.end())
    return False


def extract_with_context(text, judgement=True):
    """extract_contacts() with the recruitment-context filter applied."""
    if not text:
        return {"emails": [], "phones": []}
    if isinstance(text, (dict, list)):
        text = json.dumps(text, ensure_ascii=False)
    found = extract_contacts(text)
    if not judgement:
        return found

    keep = {"emails": [], "phones": []}
    for e in found["emails"]:
        m = re.search(re.escape(e.replace(".", r"\.")), text) or \
            re.search(re.escape(e), text, re.I)
        if m and _near_contact_word(text, m.start(), m.end()):
            keep["emails"].append(e)
    for p in found["phones"]:
        m = re.search(re.escape(p), text)
        if m and _near_contact_word(text, m.start(), m.end()):
            keep["phones"].append(p)
    # any email in a mailto: link is a deliberate contact - keep it
    for m in re.finditer(r"mailto:([\w.\-+]+@[\w.\-]+\.\w+)", text):
        if m.group(1).lower() not in keep["emails"]:
            keep["emails"].append(m.group(1).lower())
    return keep


# ------------------------------------------------------------------ delivery

def log_contact(job, contacts, delivered):
    rec = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "job_id": job.get("id"),
        "title": job.get("title"),
        "company": job.get("company"),
        "url": job.get("url"),
        **contacts,
        "delivered": delivered,
    }
    with open(CONTACTS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def send_email(contacts, job, note=None):
    """SMTP path. Returns True on success, None when unconfigured."""
    cfg = {
        "host": os.environ.get("SMTP_HOST"),
        "port": int(os.environ.get("SMTP_PORT", "587")),
        "user": os.environ.get("SMTP_USER"),
        "pass": os.environ.get("SMTP_PASS"),
        "to": os.environ.get("FORWARD_EMAIL"),
    }
    if not (cfg["host"] and cfg["user"] and cfg["pass"] and cfg["to"]):
        return None
    emails = contacts.get("emails") or []
    body = (
        f"Contact found in: {job.get('title') or '?'} @ {job.get('company') or '?'}\n"
        f"Link: {job.get('url') or '-'}\n\n"
        f"Emails: {', '.join(emails) or '-'}\n"
        f"Phones: {', '.join(contacts.get('phones') or []) or '-'}\n"
        f"\n{note or ''}\n")
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = f"[Agent] Recruiter contact: {job.get('company') or job.get('title') or 'job'}"
    msg["From"] = cfg["user"]
    msg["To"] = cfg["to"]
    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=30) as srv:
            srv.starttls()
            srv.login(cfg["user"], cfg["pass"])
            srv.send_message(msg)
        return True
    except Exception as e:
        print(f"[contact] SMTP send failed: {e}", file=sys.stderr)
        return None


def send_telegram(text):
    """Bot 2 path. No-op stub while TELEGRAM_* is unconfigured (Phase 10+)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat_id):
        return None
    try:
        from urllib.parse import urlencode
        from urllib.request import Request, urlopen
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        data = urlencode({
            "chat_id": chat_id, "text": text[:3500],
            "disable_web_page_preview": "true"}).encode()
        req = Request(url, data=data)
        with urlopen(req, timeout=30) as r:
            return r.status == 200
    except Exception as e:
        print(f"[contact] Telegram send failed: {e}", file=sys.stderr)
        return False


def forward(job, text, judgement=True):
    """Full pipeline for one job: extract -> deliver -> log. Returns contacts."""
    contacts = extract_with_context(text, judgement=judgement)
    if not (contacts["emails"] or contacts["phones"]):
        return None
    delivered = []
    if contacts["emails"]:
        r = send_email(contacts, job)
        if r is None:
            delivered.append("logged")
        elif r:
            delivered.append("email")
    if contacts["phones"]:
        r = send_telegram(
            f"📞 Recruiter phone: {', '.join(contacts['phones'])}\n"
            f"{job.get('title') or ''} @ {job.get('company') or ''}\n"
            f"{job.get('url') or ''}")
        if r is None:
            delivered.append("logged")
        elif r:
            delivered.append("telegram")
    log_contact(job, contacts, delivered)
    return contacts


if __name__ == "__main__":
    # self-test at 02:37 IST on a sample JD with all three contact shapes
    sample = """Hiring: Android Developer Intern (立即 join)
Stipend 15k. Interested candidates may directly apply via the portal.
You can also send your resume on careers@blurocklabs.com or call
HR Mr. Sharma at +91 98110-22334 / 09811022334 (Mon-Fri 10am-6pm).
Sent from my iPhone
Training email: noreply@indeed.com | support@indeed.com
My old number was 6398749375.
"""
    print(json.dumps(extract_with_context(sample), indent=2))
