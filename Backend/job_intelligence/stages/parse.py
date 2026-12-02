"""Page parsing and validation stage."""

from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ..parsing import ParserRegistry
from ..parsing.html_cleaner import clean_html_text


class PageAccessBlocked(ValueError):
    """The fetched document is a bot challenge, not a job page."""


def detect_access_challenge(html: str) -> bool:
    soup = BeautifulSoup(html or "", "html.parser")
    title = soup.title.get_text(" ", strip=True).lower() if soup.title else ""
    page_text = soup.get_text(" ", strip=True).lower()[:12000]
    if "additional verification required" in title:
        return True
    return (
        "cloudflare" in page_text
        and ("verify you are human" in page_text or "ray id" in page_text)
    )


def validate_parsed_fields(fields: dict, url: str) -> dict:
    parsed_url = urlparse(url or "")
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
        raise ValueError("Job URL must be a valid HTTP or HTTPS URL.")

    normalized = {
        key: str(fields.get(key) or "").strip()
        for key in ("title", "company", "description")
    }
    if not 3 <= len(normalized["title"]) <= 500:
        raise ValueError("Job title is missing or has an implausible length.")
    if not 2 <= len(normalized["company"]) <= 300:
        raise ValueError("Company is missing or has an implausible length.")
    normalized["description"] = clean_html_text(
        normalized["description"], max_tokens=100000
    )
    if not 40 <= len(normalized["description"]) <= 50000:
        raise ValueError("Job description is missing or has an implausible length.")
    for key in ("location", "salary", "experience"):
        value = fields.get(key)
        normalized[key] = str(value).strip() if value is not None else None
    return normalized


def parse_job_html(html: str, url: str, parser) -> dict:
    if detect_access_challenge(html):
        raise PageAccessBlocked("The job site returned an anti-bot verification page.")
    return validate_parsed_fields(parser.parse(html), url)
