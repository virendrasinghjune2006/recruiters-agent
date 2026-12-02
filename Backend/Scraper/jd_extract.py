"""
jd_extract.py - ONE file for every platform's JD-page extraction.

Deliverable (plan Phase 1): given a landing / first JD page (by URL,
optionally with already-fetched HTML), return normalized parsed data the
Agent classifier (Backend/job_intelligence) can filter on:

    {
      "url", "source", "external_job_id",
      "title", "company", "location", "experience", "salary",
      "employment_type", "work_mode", "posted_at",
      "description_text", "description_html",
      "skills", "apply_type",           # internal | external | email
      "contacts": {"emails": [], "phones": [], "links": []},
      "fetched": bool, "fetch_error": str | None,
    }

- No DB access. No LLM. Deterministic (JSON-LD / embedded state / vetted
  CSS selectors only), so the same page parses identically every time.
- Platform specifics live in PLATFORMS below; anything unknown falls
  back to the generic extractor (JSON-LD -> __NEXT_DATA__ -> meta/og ->
  heuristic body). Hirist/Indeed selectors are filled in Phase 3 from
  the DOM survey (survey/SELECTORS.md).

CLI (the standalone "parse one JD page" script):
    python -m Scraper.jd_extract <url> [saved_page.html]

    # fresh fetch (respects Scraper.parser retry logic)
    python -m Scraper.jd_extract https://internshala.com/...

    # offline re-parse of a saved page (no network)
    python -m Scraper.jd_extract <url> survey/internshala/detail.html
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from urllib.parse import urlparse

from bs4 import BeautifulSoup

try:                                    # run as part of the package
    from Scraper.parser import fetch_page_with_retry
except ImportError:                     # run as a script from Backend/
    try:
        from parser import fetch_page_with_retry
    except ImportError:
        def fetch_page_with_retry(url):     # graceful offline fallback
            raise RuntimeError("Scraper.parser unavailable; pass saved HTML")

# ---------------------------------------------------------------------------
# platform registry
# ---------------------------------------------------------------------------

# Vetted CSS selectors per platform (filled/extended from the DOM survey).
# Every entry is optional; missing fields fall back to JSON-LD/meta.
# Priority chain (applied in extract_jd): JSON-LD → __NEXT_DATA__ → CSS selectors → meta/og → body text.
PLATFORMS = {
    "internshala.com": {
        "source": "internshala",
        "selectors": {
            "title": ".detail_heading, h1",
            "company": ".company_name, .job_company_name",
            "location": ".other_detail_item:contains('Location'), "
                        "#location_container span",
            "salary": ".other_detail_item:contains('Salary') span",
        },
    },
    "linkedin.com": {
        "source": "linkedin",
        "selectors": {
            "title": "h1.top-card-layout__title, h1.topcard__title",
            "company": "a.topcard__org-name-link, .job-details-jobs-unified-top-card__company-name",
            "location": "span.topcard__flavor--bullet, .job-details-jobs-unified-top-card__primary-description__work-details",
            "salary": "span.topcard__flavor--salary, .job-details-jobs-unified-top-card__salary",
        },
        "jsonld": True,                 # public job pages carry JobPosting
    },
    # Hirist job page (MUI, client-hydrated; verified against rendered DOM):
    #   h1 = "<Company> - <Title>"; meta row after h1 holds company /
    #   experience / location; JD body lives in div.details-container.
    "hirist.tech": {
        "source": "hirist",
        "selectors": {
            "title": "h1",
            "company": "h1 ~ div > span:first-of-type",
            "experience": "h1 ~ div > span:nth-of-type(2)",
            "location": "h1 ~ div > a > span, "
                        "h1 ~ div span[class*='version_hirist']",
            "description_text": "div.details-container",
        },
    },
    "hirist.com": {
        "source": "hirist",
        "selectors": {
            "title": "h1",
            "company": "h1 ~ div > span:first-of-type",
            "experience": "h1 ~ div > span:nth-of-type(2)",
            "location": "h1 ~ div > a > span, "
                        "h1 ~ div span[class*='version_hirist']",
            "description_text": "div.details-container",
        },
    },
    # Indeed search results (individual job pages blocked by Cloudflare)
    "indeed.com": {"source": "indeed", "selectors": {}},    # Phase 3 survey
    # Naukri currently blocked (403); selectors pending access
    "naukri.com": {"source": "naukri", "selectors": {}},
}

FIELD_NAMES = ("title", "company", "location", "experience", "salary",
               "employment_type", "posted_at", "description_text")

APPLY_HINT_RX = re.compile(
    r"apply|easy apply|send (your )?(application|resume|cv)|"
    r"mail (your resume|me)|whatsapp|share (your )?(resume|cv) (at|on|to)",
    re.I)

# contacts are common on post-style and external-apply pages
EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+", re.I)
PHONE_RX = re.compile(
    r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b")   # Indian mobile formats
LINK_RX = re.compile(
    r"https?://[^\s\"')<>,]+", re.I)
EXTRACT_LINK_RX = re.compile(
    r"(?i)https?://[^\s\"')<>,]*(?:forms\.gle|docs\.google\.com/forms|"
    r"wa\.me|api\.whatsapp\.com|t\.me|bit\.ly|tinyurl)")


# ---------------------------------------------------------------------------
# generic extractors (mirror job_intelligence parsers, kept self-contained)
# ---------------------------------------------------------------------------

def _strip_html(value) -> str | None:
    """JSON-LD descriptions are often HTML; give callers clean text."""
    if not isinstance(value, str):
        return _plain(value)
    if "<" in value and ">" in value:
        try:
            return " ".join(
                BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
                .split())
        except Exception:
            return value
    return value


def _salary_str(sal) -> str | None:
    if isinstance(sal, dict):
        if "value" in sal and isinstance(sal["value"], dict):
            sal = sal["value"]
        parts = [sal.get("minValue"), sal.get("maxValue")]
        unit = sal.get("unitText") or ""
        if isinstance(parts[0], (int, float)) and \
                isinstance(parts[1], (int, float)):
            return f"{parts[0]}-{parts[1]} {unit}".strip()
        return _plain(sal)
    return _plain(sal)


def _job_posting_records(data):
    if isinstance(data, list):
        for item in data:
            yield from _job_posting_records(item)
    elif isinstance(data, dict):
        kind = data.get("@type", [])
        if isinstance(kind, str):
            kind = [kind]
        if "JobPosting" in kind:
            yield data
        for key, value in data.items():
            if key in ("@graph", "itemListElement") or \
                    isinstance(value, (dict, list)):
                yield from _job_posting_records(value)


def _plain(value):
    if isinstance(value, dict):
        return value.get("name") or value.get("value")
    if isinstance(value, list):
        return ", ".join(str(_plain(v)) for v in value if _plain(v)) or None
    return value if isinstance(value, (str, int, float)) else \
        (str(value) if value else None)


def _jsonld_fields(soup: BeautifulSoup) -> dict:
    """schema.org JobPosting extracted from any ld+json script."""
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or script.get_text())
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        record = next(_job_posting_records(data), None)
        if not record:
            continue
        org = record.get("hiringOrganization") or {}
        locs = record.get("jobLocation")
        if isinstance(locs, list):
            locs = locs[0] if locs else None
        loc = None
        if isinstance(locs, dict):
            addr = locs.get("address") or locs
            if isinstance(addr, dict):
                loc = ", ".join(str(p) for p in (
                    addr.get("addressLocality"),
                    addr.get("addressRegion"),
                    _plain(addr.get("addressCountry")),
                ) if p) or None
        sal = record.get("baseSalary")
        if isinstance(sal, dict):
            val = sal.get("value") or sal
            sal = _salary_str(val) or _salary_str(sal)
        desc = record.get("description")
        return {
            "title": _plain(record.get("title")),
            "company": _plain(org),
            "location": loc,
            "salary": sal,
            "experience": _plain(record.get("experienceRequirements")),
            "employment_type": _plain(record.get("employmentType")),
            "posted_at": _plain(record.get("datePosted")),
            "description_text": _strip_html(_plain(desc)),
            "description_html": desc if isinstance(desc, str) else None,
        }
    return {}


def _next_data_fields(soup: BeautifulSoup) -> dict:
    """__NEXT_DATA__ embedded state (Naukri, some LinkedIn/Indeed views)."""
    for script in soup.find_all("script", id="__NEXT_DATA__"):
        try:
            state = json.loads(script.string or script.get_text())
        except (TypeError, ValueError):
            continue

        def walk(node):
            if isinstance(node, dict):
                keys = {k.lower() for k in node}
                if ("jobtitle" in keys or "job_title" in keys) or \
                        ("title" in keys and "company" in keys):
                    return node
                for v in node.values():
                    r = walk(v)
                    if r is not None:
                        return r
            elif isinstance(node, list):
                for v in node:
                    r = walk(v)
                    if r is not None:
                        return r
            return None

        rec = walk(state) or {}
        return {
            "title": _plain(rec.get("jobtitle") or rec.get("job_title") or
                            rec.get("title")),
            "company": _plain(rec.get("company") or rec.get("companyname") or
                              rec.get("company_name")),
            "location": _plain(rec.get("location") or rec.get("joblocation")),
            "salary": _plain(rec.get("salary") or rec.get("basesalary")),
            "experience": _plain(rec.get("experience") or
                                 rec.get("experiencerequirement")),
            "description_text": _plain(rec.get("description") or
                                       rec.get("jobdescription")),
        }
    return {}


def _meta_fields(soup: BeautifulSoup) -> dict:
    return {
        "title": (soup.find("meta", property="og:title") or {}).get("content"),
        "description_text": (soup.find(
            "meta", property="og:description") or {}).get("content"),
    }


def _selector_fields(soup: BeautifulSoup, selectors: dict) -> dict:
    fields = {}
    for field in ("title", "company", "location", "salary", "experience",
                  "employment_type"):
        sel = selectors.get(field)
        if not sel:
            continue
        try:
            el = soup.select_one(sel)
        except Exception:
            continue
        if el:
            fields[field] = el.get("content") or \
                el.get_text(" ", strip=True)
    return fields


# ---------------------------------------------------------------------------
# platform models
# ---------------------------------------------------------------------------

def _body_text(soup: BeautifulSoup, limit: int = 12000) -> str:
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return (soup.get_text(" ", strip=True) or "")[:limit]


def _parse_posted(value) -> str | None:
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.utcfromtimestamp(value).isoformat()
    except Exception:
        pass
    return str(value)


def _parse_datetime_iso(value) -> str | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")) \
            .isoformat()
    except Exception:
        return _parse_posted(value)


def extract_contacts(*texts: str | None) -> dict:
    """Deterministic contact extraction (plan Phase 5 uses this too)."""
    blob = " ".join(t for t in texts if t)
    emails = sorted(set(EMAIL_RX.findall(blob)))[:10]
    phones = sorted(set(PHONE_RX.findall(blob)))[:10]
    links = sorted(set(LINK_RX.findall(blob)))[:20]
    extract_links = sorted(set(EXTRACT_LINK_RX.findall(blob)))[:10]
    return {"emails": emails, "phones": phones, "links": links,
            "extract_links": extract_links}


def _detect(url: str) -> dict:
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    for domain, cfg in PLATFORMS.items():
        if host == domain or host.endswith(f".{domain}"):
            return {"domain": domain, **cfg}
    return {"domain": host, "source": host.split(".")[0] or "generic",
            "selectors": {}}


def extract_jd(url: str, html: str | None = None,
               fetch: bool = True) -> dict:
    """Parse one JD/landing page into the normalized record. No DB, no LLM."""
    cfg = _detect(url)
    source = cfg.get("source", "generic")
    fetched = False
    fetch_error = None
    if html is None:
        if not fetch:
            fetched, fetch_error = False, "no html provided (fetch disabled)"
        else:
            try:
                html = fetch_page_with_retry(url)
                fetched = True
            except Exception as exc:
                html = None
                fetch_error = str(exc)[:200]

    out = {
        "url": url, "source": source,
        "external_job_id": _external_id(url, source),
        "title": None, "company": None, "location": None,
        "experience": None, "salary": None,
        "employment_type": None, "work_mode": None,
        "posted_at": None,
        "description_text": None, "description_html": None,
        "skills": [], "apply_type": None,
        "contacts": {"emails": [], "phones": [], "links": [],
                     "extract_links": []},
        "fetched": fetched if html else False,
        "fetch_error": fetch_error,
    }
    if not html:
        return out

    soup = BeautifulSoup(html, "html.parser")
    fields = {}
    for layer in (_jsonld_fields, _next_data_fields):
        for k, v in layer(soup).items():
            fields[k] = v or fields.get(k)
    for key, val in _selector_fields(soup, cfg.get("selectors") or {}).items():
        fields[key] = fields.get(key) or val

    # Some sites (e.g. Hirist) render the title as "<Company> - <Title>";
    # drop the redundant prefix when the company field is also present.
    title = fields.get("title")
    company = fields.get("company")
    if title and company and " - " in title:
        head, _, rest = title.strip().partition(" - ")
        if head and company.strip().lower().startswith(head.strip().lower()):
            fields["title"] = rest.strip() or title.strip()
    for key in ("title", "company"):
        if isinstance(fields.get(key), str):
            fields[key] = fields[key].strip()

    meta_title = (soup.find("meta", property="og:title") or {}).get("content")
    meta_desc = (soup.find("meta", property="og:description") or
                 {}).get("content")

    body = _body_text(soup)
    out.update({
        "title": (fields.get("title") or meta_title or
                  (soup.h1.get_text(" ", strip=True) if soup.h1 else None)),
        "company": fields.get("company") or None,
        "location": fields.get("location") or None,
        "experience": fields.get("experience") or None,
        "salary": fields.get("salary") or None,
        "employment_type": fields.get("employment_type") or None,
        "posted_at": _parse_datetime_iso(fields.get("posted_at")),
        "description_text": fields.get("description_text") or
                            (body if body else None),
        "description_html": fields.get("description_html") or None,
        "work_mode": _work_mode(body or fields.get("title") or ""),
        "apply_type": _apply_type(url, body or ""),
        "contacts": extract_contacts(body, fields.get("description_text"),
                                     meta_desc),
    })
    out["skills"] = _skills(body or fields.get("description_text")
                            or "") or []
    # trim any stray None-strings
    for k in ("title", "company", "location", "salary", "experience",
              "employment_type"):
        if isinstance(out[k], str):
            out[k] = " ".join(out[k].split())[:300] or None
    return out


# ---------------------------------------------------------------------------
# small heuristics
# ---------------------------------------------------------------------------

def _external_id(url: str, source: str) -> str | None:
    # numeric/known-id forms first (most platforms carry a long stable id);
    # fall back to the trailing slug segment only when no id run exists
    for rx in (r"/jobs/view/(\d+)", r"viewjob\?jk=([\w-]+)",
               r"(\d{7,})(?:[/?]|$)"):
        m = re.search(rx, url)
        if m:
            return next((g for g in m.groups() if g), None)
    m = re.search(r"job/detail/([^/?]+)", url)
    return m.group(1) if m else None


def _work_mode(text: str) -> str | None:
    t = text.lower()
    if "work from home" in t or re.search(r"\bwfh\b|remote", t):
        return "remote"
    if "hybrid" in t:
        return "hybrid"
    if re.search(r"work from office|\bwfo\b|on-?site", t):
        return "office"
    return None


def _apply_type(url: str, body: str) -> str | None:
    host = (urlparse(url).hostname or "").lower()
    if not APPLY_HINT_RX.search(body[:4000]) and "details" not in host:
        return None
    if "mail" in body.lower()[:2000]:
        return "email"
    return "internal" if _detect(url).get("source") in (
        "internshala", "linkedin", "hirist", "indeed", "naukri") else None


SKILL_RX = re.compile(
    r"\b(python|java(?:script)?|c\+\+|c#|sql|react|node(?:\.js)?|django|"
    r"flask|fastapi|aws|azure|gcp|docker|kubernetes|mongodb|mysql|"
    r"postgresql|power ?bi|tableau|excel|figma|photoshop|illustrator|"
    r"linux|git|github|spring(?: boot)?|rest ?api|machine learning|"
    r"deep learning|nlp|langchain|typescript|next\.?js|html5?|css3?)\b",
    re.I)


def _skills(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in SKILL_RX.finditer(text)})


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    url, html = argv[0], None
    if len(argv) > 1:
        html = open(argv[1], encoding="utf-8", errors="replace").read()
    rec = extract_jd(url, html=html)
    json.dump(rec, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
