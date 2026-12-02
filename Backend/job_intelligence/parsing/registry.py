import json
import re
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup

FIELD_NAMES = ("title", "company", "description", "location", "salary", "experience")
DOMAIN_PATTERN = re.compile(r"^[a-z0-9.-]+$")
SELECTOR_PATTERN = re.compile(r"""^[\w\s#.,>+*~:\[\]="'-]+$""")
BUILTIN_SITE_SELECTORS = {
    "internshala.com": {
        "title": "h1.heading_title",
        "company": "p.company-name",
        "description": "#job-ai_summary-container",
    },
    "indeed.com": {
        "title": "[data-testid*='title']",
        "company": "[data-testid*='company' i]",
        "description": ".react-native-html-content.simple-job-description-html",
    },
    # Hirist job page (MUI, client-hydrated; verified against rendered DOM):
    #   h1 = "<Company> - <Title>"; meta row after h1 holds company /
    #   experience / location; JD body lives in div.details-container.
    "hirist.tech": {
        "title": "h1",
        "company": "h1 ~ div > span:first-of-type",
        "experience": "h1 ~ div > span:nth-of-type(2)",
        "location": (
            "h1 ~ div > a > span, h1 ~ div span[class*='version_hirist']"
        ),
        "description": "div.details-container",
    },
    "hirist.com": {
        "title": "h1",
        "company": "h1 ~ div > span:first-of-type",
        "experience": "h1 ~ div > span:nth-of-type(2)",
        "location": (
            "h1 ~ div > a > span, h1 ~ div span[class*='version_hirist']"
        ),
        "description": "div.details-container",
    },
    # LinkedIn public job pages (guest view first, authed view second).
    "linkedin.com": {
        "title": (
            "h1.top-card-layout__title, h1.topcard__title, "
            "h1.job-details-jobs-unified-top-card__job-title"
        ),
        "company": (
            "a.topcard__org-name-link, "
            ".job-details-jobs-unified-top-card__company-name"
        ),
        "location": (
            "span.topcard__flavor--bullet, "
            ".job-details-jobs-unified-top-card__primary-description__work-details"
        ),
        "description": (
            ".show-more-less-html__markup, .jobs-description__content"
        ),
    },
}


class JobDescriptionParser(ABC):
    @abstractmethod
    def can_handle(self, url: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def parse(self, html: str) -> dict[str, Any]:
        raise NotImplementedError


def _domain(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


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
            if key in ("@graph", "itemListElement") or isinstance(value, (dict, list)):
                yield from _job_posting_records(value)


def _plain(value):
    if isinstance(value, dict):
        return value.get("name") or value.get("value")
    if isinstance(value, list):
        parts = [_plain(item) for item in value]
        return ", ".join(str(part) for part in parts if part)
    return value if isinstance(value, (str, int, float)) else None


def _jsonld_fields(record: dict) -> dict:
    organization = record.get("hiringOrganization") or {}
    locations = record.get("jobLocation") or record.get("jobLocationType")
    location = None
    if isinstance(locations, list):
        locations = locations[0] if locations else None
    if isinstance(locations, dict):
        address = locations.get("address") or {}
        if isinstance(address, dict):
            location = ", ".join(
                str(part)
                for part in (
                    address.get("addressLocality"),
                    address.get("addressRegion"),
                    _plain(address.get("addressCountry")),
                )
                if part
            ) or None

    salary = record.get("baseSalary")
    if isinstance(salary, dict):
        salary = salary.get("value") or salary

    description = _plain(record.get("description"))
    if isinstance(description, str) and ("<" in description or "&" in description):
        description = BeautifulSoup(description, "html.parser").get_text(" ", strip=True)

    return {
        "title": _plain(record.get("title")),
        "company": _plain(organization),
        "description": description,
        "location": location,
        "salary": _plain(salary),
        "experience": _plain(record.get("experienceRequirements")),
    }


def _normalize_fields(fields: dict) -> dict:
    """Cross-field cleanup shared by every parse path."""
    title = fields.get("title")
    company = fields.get("company")
    if title and company and " - " in title:
        # Some sites (e.g. Hirist) render the h1/JSON-LD title as
        # "<Company> - <Title>"; drop the redundant prefix.
        head, _, rest = title.strip().partition(" - ")
        if head and company.strip().lower().startswith(head.strip().lower()):
            fields["title"] = rest.strip() or title.strip()
    for key in ("title", "company"):
        value = fields.get(key)
        if isinstance(value, str):
            fields[key] = value.strip()
    return fields


def _nested_records(value):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from _nested_records(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _nested_records(nested)


def _embedded_state_fields(soup: BeautifulSoup) -> dict:
    best: dict = {}
    best_score = -1
    for script in soup.find_all("script", id="__NEXT_DATA__"):
        try:
            state = json.loads(script.string or script.get_text())
        except (TypeError, ValueError):
            continue
        for record in _nested_records(state):
            normalized = {
                "title": record.get("title") or record.get("jobTitle"),
                "company": record.get("company") or record.get("companyName"),
                "description": record.get("description") or record.get("jobDescription"),
                "location": record.get("location") or record.get("jobLocation"),
                "salary": record.get("salary") or record.get("baseSalary"),
                "experience": record.get("experience") or record.get("experienceRequirements"),
            }
            normalized = {key: _plain(value) for key, value in normalized.items()}
            title = normalized.get("title")
            description = normalized.get("description")
            if not title and not description:
                continue
            # Embedded state (e.g. Hirist/Naukri Next.js pages) carries
            # marketing records ("Get real-time updates...", plan upsells)
            # whose short `description` strings must not hijack the JD.
            # A real JD body is long; score candidates and keep the best.
            if description and len(description) < 200 and not title:
                continue
            score = (
                (2 if title else 0)
                + (2 if description and len(description) >= 200 else 0)
                + (1 if normalized.get("company") else 0)
            )
            if score > best_score:
                best, best_score = normalized, score
    return best


def _selector_fields(soup: BeautifulSoup, selectors: dict[str, str]) -> dict:
    fields = {}
    for field in FIELD_NAMES:
        selector = selectors.get(field)
        if not selector:
            continue
        try:
            element = soup.select_one(selector)
        except (ValueError, KeyError):
            continue
        if element:
            value = element.get("content") or ""
            if not value and field == "company":
                for child_selector in (
                    "[itemprop='name']",
                    "[data-testid*='companyName' i]",
                    "a",
                    "span",
                ):
                    child = element.select_one(child_selector)
                    if child and child.get_text(" ", strip=True):
                        value = child.get_text(" ", strip=True)
                        break
            fields[field] = value or element.get_text(" ", strip=True)
    return fields


class ConfiguredJobParser(JobDescriptionParser):
    """JSON-LD, embedded state, and vetted CSS selectors; no executable parser code."""

    def __init__(
        self,
        domain: str,
        selectors: dict[str, str] | None = None,
        version: str = "builtin-1",
    ):
        self.domain = domain
        self.selectors = selectors or {}
        self.version = version

    def can_handle(self, url: str) -> bool:
        domain = _domain(url)
        return domain == self.domain or domain.endswith(f".{self.domain}")

    def parse(self, html: str) -> dict:
        soup = BeautifulSoup(html or "", "html.parser")
        fields = {}

        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or script.get_text())
            except (TypeError, ValueError):
                continue
            record = next(_job_posting_records(data), None)
            if record:
                fields = _jsonld_fields(record)
                if fields.get("title") or fields.get("description"):
                    break

        if not (fields.get("title") and fields.get("description")):
            state_fields = _embedded_state_fields(soup)
            fields = {key: value or state_fields.get(key) for key, value in fields.items()}
            for key, value in state_fields.items():
                fields.setdefault(key, value)

        selector_fields = _selector_fields(soup, self.selectors)
        for key, value in selector_fields.items():
            if not fields.get(key):
                fields[key] = value

        return {key: _normalize_fields(fields).get(key) for key in FIELD_NAMES}


class ParserRegistry:
    def __init__(self, config_dir: str | Path | None = None):
        self._parsers: dict[str, ConfiguredJobParser] = {}
        self.config_dir = (
            Path(config_dir)
            if config_dir
            else Path(__file__).resolve().parents[1] / "parser_configs"
        )
        for domain, selectors in BUILTIN_SITE_SELECTORS.items():
            self.register(ConfiguredJobParser(domain, selectors, "builtin-2"))
        if self.config_dir.exists():
            for path in sorted(self.config_dir.rglob("*.json")):
                self._load_config(path)

    def register(self, parser: ConfiguredJobParser) -> None:
        self._parsers[parser.domain] = parser

    def resolve(self, url: str) -> ConfiguredJobParser:
        domain = _domain(url)
        matches = [
            parser
            for registered, parser in self._parsers.items()
            if domain == registered or domain.endswith(f".{registered}")
        ]
        if matches:
            return max(matches, key=lambda parser: len(parser.domain))
        return ConfiguredJobParser(domain)

    def save_config(self, domain: str, selectors: dict[str, str]) -> Path:
        domain = domain.lower().removeprefix("www.")
        if not DOMAIN_PATTERN.fullmatch(domain):
            raise ValueError("Invalid parser domain.")
        validated = self._validate_selectors(selectors)
        version = f"llm-selector-{datetime.now().astimezone():%Y%m%d%H%M%S%f}"
        version_dir = self.config_dir / domain
        version_dir.mkdir(parents=True, exist_ok=True)
        path = version_dir / f"{version}.json"
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(
                {"domain": domain, "version": version, "selectors": validated},
                indent=2,
            ),
            encoding="utf-8",
        )
        temporary.replace(path)
        self.register(ConfiguredJobParser(domain, validated, version))
        return path

    def _load_config(self, path: Path) -> None:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            domain = str(payload["domain"]).lower()
            if not DOMAIN_PATTERN.fullmatch(domain):
                return
            selectors = self._validate_selectors(payload.get("selectors", {}))
            version = str(payload.get("version") or "builtin-1")
        except (OSError, ValueError, KeyError, TypeError):
            return
        self.register(ConfiguredJobParser(domain, selectors, version))

    @staticmethod
    def _validate_selectors(selectors: dict) -> dict[str, str]:
        if not isinstance(selectors, dict):
            raise ValueError("Parser selectors must be an object.")
        validated = {}
        for field, selector in selectors.items():
            if field not in FIELD_NAMES or not isinstance(selector, str):
                raise ValueError("Unsupported parser selector entry.")
            selector = selector.strip()
            if (
                not selector
                or len(selector) > 300
                or not SELECTOR_PATTERN.fullmatch(selector)
            ):
                raise ValueError(f"Invalid CSS selector for {field}.")
            validated[field] = selector
        return validated
