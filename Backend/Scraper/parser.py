import html
import re
from abc import ABC, abstractmethod
from datetime import datetime
from urllib.parse import (
    parse_qsl,
    unquote,
    urlencode,
    urlparse,
    urlunparse,
)

import requests
from bs4 import BeautifulSoup

from shared.config import Config
from core.models import Job


# ---------------------------------------------------------------------------
# URL utilities
# ---------------------------------------------------------------------------

URL_PATTERN = re.compile(
    r"https?://[^\s<>\"]+",
    re.IGNORECASE,
)

IMAGE_EXTENSIONS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".ico",
    ".webp",
    ".bmp",
    ".tiff",
    ".css",
    ".js",
    ".woff",
    ".woff2",
    ".ttf",
)

TRACKING_PARAMETERS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "trk",
    "trackingid",
    "refid",
}

# Job-title keywords used to tell the title side of a card head from
# the company side (see split_title_company).
_TITLE_KW_RX = re.compile(
    r"(?i)\b(engineer|developer|analyst|manager|designer|scientist|"
    r"consultant|specialist|administrator|architect|intern|associate|"
    r"executive|programmer|technician|recruiter|accountant|consultant|"
    r"officer|lead|staff|researcher|devops|marketing|sales)\b"
)


def unwrap_redirect_url(url: str) -> str:
    """
    Unwrap common email-tracking redirects to the real target URL.

    Handles the two wrappers seen in live job-alert mails:
    - Hirist:  https://postoffice.hirist.tech/CL0/https%3A%2F%2Fwww.hirist.tech%2Fj%2F<slug>-<id>%3Fref=.../<seq>/<tracker>
    - LinkedIn: https://www.linkedin.com/e/v2?urlhash=...&url=https%3A%2F%2Fwww%2Elinkedin%2Ecom%2F...
    """
    try:
        parsed = urlparse(url)
    except ValueError:
        return url

    host = parsed.netloc.lower().removeprefix("www.")

    # Hirist postoffice wrapper: the real URL is percent-encoded in the
    # path segment after /CL0/ (or /CI0/ for images, which we ignore).
    if host in ("postoffice.hirist.tech", "postoffice.hirist.com"):
        target = unquote(parsed.path)
        match = re.search(
            r"https?://(?:www\.)?hirist\.(?:tech|com)/j/([a-z0-9\-]+)",
            target,
            re.IGNORECASE,
        )
        if match:
            return f"https://www.hirist.tech/j/{match.group(1)}"
        return url

    # LinkedIn click tracker: the real URL sits in the `url` query param
    # (host often dot-obfuscated as www%2Elinkedin%2Ecom).
    if host == "linkedin.com" and parsed.path.lower().startswith("/e/v2"):
        params = dict(parse_qsl(parsed.query, keep_blank_values=True))
        target = params.get("url") or ""
        if target:
            target = unquote(target)
            if target.startswith("http"):
                return target
    return url


def extract_urls(text: str) -> list[str]:
    """
    Extract HTTP/HTTPS URLs from arbitrary text or HTML.

    Deduplicates URLs while preserving order and filters out
    static image/asset files.
    """
    if not text:
        return []

    unescaped_text = html.unescape(text)
    urls = URL_PATTERN.findall(unescaped_text)

    seen = set()
    cleaned_urls = []

    for raw_url in urls:
        candidate = raw_url.rstrip(".,);]>\"'")
        candidate = unwrap_redirect_url(candidate)
        parsed = urlparse(candidate)
        path_lower = parsed.path.lower()

        if any(
            path_lower.endswith(ext)
            for ext in IMAGE_EXTENSIONS
        ):
            continue

        normalized = normalize_url(candidate)

        if normalized and normalized not in seen:
            seen.add(normalized)
            cleaned_urls.append(normalized)

    return cleaned_urls


def normalize_url(url: str) -> str:
    """
    Remove common tracking parameters and normalize the URL.
    """
    parsed = urlparse(url.strip())

    query = [
        (key, value)
        for key, value in parse_qsl(
            parsed.query,
            keep_blank_values=True,
        )
        if key.lower() not in TRACKING_PARAMETERS
    ]

    normalized = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        query=urlencode(query),
        fragment="",
    )

    return urlunparse(normalized)


def get_domain(url: str) -> str:
    """
    Return the hostname without www.
    """
    return (
        urlparse(url)
        .netloc
        .lower()
        .removeprefix("www.")
    )


# ---------------------------------------------------------------------------
# JD fetch errors
# ---------------------------------------------------------------------------


class JDFetchError(RuntimeError):
    """
    Raised when the JD could not be fetched from the job URL after
    exhausting all configured retries.
    """


# ---------------------------------------------------------------------------
# Parser contract
# ---------------------------------------------------------------------------


def fetch_page_with_retry(url: str) -> str:
    """
    Fetch a job page with configurable retries.

    Raises the last exception after exhausting all attempts so the
    caller can exclude the URL cleanly.
    """
    last_exc: Exception | None = None

    for attempt in range(max(Config.JD_FETCH_RETRIES, 1) + 1):
        if attempt:
            print(
                f"Retrying JD fetch (attempt "
                f"{attempt + 1}/{Config.JD_FETCH_RETRIES + 1}): {url}"
            )

        try:
            response = requests.get(
                url,
                timeout=Config.REQUEST_TIMEOUT,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 "
                        "(Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 "
                        "(KHTML, like Gecko) "
                        "Chrome/142.0 Safari/537.36"
                    )
                },
            )

            response.raise_for_status()

            return response.text

        except Exception as exc:  # noqa: BLE001 - retried deliberately
            last_exc = exc

    raise last_exc  # type: ignore[misc]


class PlatformParser(ABC):
    """
    Common contract that every job-platform parser must implement.
    """

    @classmethod
    @abstractmethod
    def can_handle(cls, url: str) -> bool:
        """
        Return True if this parser can process the URL.
        """
        raise NotImplementedError

    @abstractmethod
    def parse(
        self,
        url: str,
        content: str | None = None,
    ) -> Job:
        """
        Convert a job URL into our canonical Job model.

        Optionally accepts email/source content for platforms where
        job data is available in the email or where web scraping
        is blocked.
        """
        raise NotImplementedError

    @classmethod
    @abstractmethod
    def is_job_url(cls, url: str) -> bool:
        """
        Return True only if the URL represents a job posting.
        """
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Generic page extraction
# ---------------------------------------------------------------------------


class GenericJobPageParser(PlatformParser):
    """
    Base implementation for platforms whose public job page exposes
    standard HTML metadata or JSON-LD JobPosting data.
    """

    source = "unknown"
    domains: tuple[str, ...] = ()

    @classmethod
    def can_handle(cls, url: str) -> bool:
        domain = get_domain(url)

        return any(
            domain == supported_domain
            or domain.endswith(f".{supported_domain}")
            for supported_domain in cls.domains
        )

    def parse(
        self,
        url: str,
        content: str | None = None,
    ) -> Job:
        try:
            page = fetch_page_with_retry(
                url,
            )
        except Exception as exc:
            # URL is valid-format but unusable (blocked/unreachable).
            # Do not silently drop the reason; re-raise so the worker
            # excludes the job cleanly.
            raise JDFetchError(
                f"JD fetch failed for {url}: {exc}"
            ) from exc

        soup = BeautifulSoup(
            page,
            "html.parser",
        )

        job_data = self.extract_job_posting(soup)

        return Job(
            title=job_data.get("title"),
            company=job_data.get("company"),
            location=job_data.get("location"),
            experience=job_data.get("experience"),
            salary=job_data.get("salary"),
            description=job_data.get("description"),
            url=normalize_url(url),
            source=self.source,
            external_job_id=self.extract_external_job_id(url),
            posted_at=job_data.get("posted_at"),
            jd_fetch_status=(
                "fetched"
                if job_data.get("description")
                else "partial"
            ),
            jd_fetch_error=(
                None
                if job_data.get("description")
                else (
                    "No JD content could be extracted from "
                    "the job page; stored partial metadata only."
                )
            ),
        )

    @staticmethod
    def parse_datetime(
        value: str | None,
    ) -> datetime | None:
        """
        Convert an ISO-8601 date string into a datetime.

        Returns None when the value is missing or invalid.
        """
        if not value:
            return None

        try:
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            return None

    def extract_job_posting(
        self,
        soup: BeautifulSoup,
    ) -> dict:
        """
        Extract commonly available job information.

        Priority:
        1. JSON-LD JobPosting
        2. OpenGraph/meta tags
        3. Page title
        """
        result = {
            "title": None,
            "company": None,
            "location": None,
            "experience": None,
            "salary": None,
            "description": None,
            "posted_at": None,
        }

        # ---------------------------------------------------------------
        # JSON-LD
        # ---------------------------------------------------------------

        for script in soup.find_all(
            "script",
            type="application/ld+json",
        ):
            try:
                import json

                data = json.loads(
                    script.string or script.get_text()
                )

                records = (
                    data
                    if isinstance(data, list)
                    else [data]
                )

                for record in records:
                    if not isinstance(record, dict):
                        continue

                    if record.get("@type") != "JobPosting":
                        continue

                    result["title"] = record.get("title")
                    result["description"] = record.get(
                        "description"
                    )
                    result["posted_at"] = self.parse_datetime(
                        record.get("datePosted")
                    )

                    organization = record.get(
                        "hiringOrganization"
                    )

                    if isinstance(organization, dict):
                        result["company"] = organization.get(
                            "name"
                        )

                    location = record.get("jobLocation")

                    if isinstance(location, dict):
                        address = location.get(
                            "address",
                            {},
                        )

                        if isinstance(address, dict):
                            parts = [
                                address.get(
                                    "addressLocality"
                                ),
                                address.get(
                                    "addressRegion"
                                ),
                                address.get(
                                    "addressCountry"
                                ),
                            ]

                            result["location"] = ", ".join(
                                part
                                for part in parts
                                if part
                            )

                    salary = record.get("baseSalary")

                    if isinstance(salary, dict):
                        value = salary.get("value")

                        if isinstance(value, dict):
                            result["salary"] = value.get(
                                "value"
                            )
                        else:
                            result["salary"] = value

                    return result

            except (ValueError, TypeError):
                continue

        # ---------------------------------------------------------------
        # Meta tags fallback
        # ---------------------------------------------------------------

        result["title"] = (
            result["title"]
            or self.get_meta(soup, "og:title")
            or self.get_meta(soup, "twitter:title")
        )

        result["description"] = (
            result["description"]
            or self.get_meta(
                soup,
                "og:description",
            )
            or self.get_meta(
                soup,
                "description",
            )
        )

        if not result["title"] and soup.title:
            result["title"] = soup.title.get_text(
                strip=True
            )

        return result

    @classmethod
    def is_job_url(cls, url: str) -> bool:
        return cls.can_handle(url)

    @staticmethod
    def get_meta(
        soup: BeautifulSoup,
        name: str,
    ) -> str | None:
        tag = soup.find(
            "meta",
            attrs={
                "property": name,
            },
        )

        if not tag:
            tag = soup.find(
                "meta",
                attrs={
                    "name": name,
                },
            )

        if not tag:
            return None

        return tag.get("content")

    def extract_external_job_id(
        self,
        url: str,
    ) -> str | None:
        """
        Platform-specific parsers should override this when necessary.
        """
        return None


# ---------------------------------------------------------------------------
# Platform parsers
# ---------------------------------------------------------------------------


class LinkedInParser(GenericJobPageParser):
    source = "linkedin"
    domains = ("linkedin.com",)

    # Trailing badges on alert-email job cards, e.g.
    # "Agentic AI Engineer BayOne Solutions · India Actively recruiting Easy Apply"
    _CARD_BADGES_RX = re.compile(
        r"(?:\s*(?:Actively\s+recruiting|Easy\s+Apply|Promoted))+\s*$",
        re.IGNORECASE,
    )

    @classmethod
    def is_job_url(cls, url: str) -> bool:
        if not cls.can_handle(url):
            return False

        return (
            "/jobs/view/" in url
            or "/jobs/collections/" in url
        )

    def extract_external_job_id(
        self,
        url: str,
    ) -> str | None:
        match = re.search(
            r"/jobs/view/(\d+)",
            url,
        )

        return match.group(1) if match else None

    def _extract_from_email_html(
        self,
        content: str,
        url: str,
    ) -> Job | None:
        """
        Parse the job card embedded in LinkedIn alert emails.

        Cards carry two anchors for the same job: a short title-only one
        ("Agentic AI Engineer") and a full one ("Agentic AI Engineer
        BayOne Solutions · India Actively recruiting Easy Apply").
        """
        job_id = self.extract_external_job_id(url)
        if not job_id:
            return None

        soup = BeautifulSoup(content, "html.parser")
        texts: list[str] = []
        for anchor in soup.find_all("a", href=True):
            href = unwrap_redirect_url(anchor["href"])
            if not self.is_job_url(href):
                continue
            if self.extract_external_job_id(href) != job_id:
                continue
            text = " ".join(anchor.get_text(" ", strip=True).split())
            if text:
                texts.append(text)

        if not texts:
            return None

        title = min(texts, key=len)
        card = self._CARD_BADGES_RX.sub("", max(texts, key=len)).strip()

        company: str | None = None
        location: str | None = None
        if "·" in card:
            head, _, loc = card.rpartition("·")
            head = head.strip()
            location = loc.strip() or None
            if head.lower().startswith(title.lower()):
                company = head[len(title):].strip() or None
            else:
                company = head or None
            if company == title:
                company = None
        elif card and card.lower() != title.lower():
            title = card

        if not title:
            return None

        return Job(
            title=title,
            company=company,
            location=location,
            experience=None,
            salary=None,
            description=None,
            url=normalize_url(f"https://www.linkedin.com/jobs/view/{job_id}"),
            source=self.source,
            external_job_id=job_id,
            posted_at=None,
            jd_fetch_status="partial",
            jd_fetch_error=(
                "Extracted from email card only; "
                "JD body requires the JD pipeline (Chrome fetch)."
            ),
        )

    def parse(
        self,
        url: str,
        content: str | None = None,
    ) -> Job:
        # 1. LinkedIn alert mails embed full job cards — prefer them.
        if content:
            job_from_email = self._extract_from_email_html(content, url)
            if job_from_email:
                return job_from_email

        # 2. Fall back to the public job page. Guest pages either carry a
        #    JobPosting JSON-LD or hit the auth wall ("Sign in"); never
        #    store auth-wall junk as a job.
        if not content:
            try:
                page_text = fetch_page_with_retry(url)
                content = page_text
            except Exception as e:
                raise JDFetchError(
                    f"LinkedIn JD fetch failed for {url}: {e}"
                ) from e

        soup = BeautifulSoup(content, "html.parser")
        job_data = self.extract_job_posting(soup)

        page_title = (job_data.get("title") or "").strip().lower()
        if not job_data.get("description") or page_title in (
            "sign in",
            "signin",
            "login",
        ):
            raise JDFetchError(
                f"LinkedIn page for {url} is auth-walled or empty; "
                "no job data could be extracted."
            )

        return Job(
            title=job_data.get("title"),
            company=job_data.get("company"),
            location=job_data.get("location"),
            experience=job_data.get("experience"),
            salary=job_data.get("salary"),
            description=job_data.get("description"),
            url=normalize_url(url),
            source=self.source,
            external_job_id=self.extract_external_job_id(url)
            or uuid4().hex[:12],
            posted_at=job_data.get("posted_at"),
            jd_fetch_status=(
                "fetched" if job_data.get("description") else "partial"
            ),
            jd_fetch_error=(
                None
                if job_data.get("description")
                else (
                    "No JD content could be extracted from "
                    "the job page; stored partial metadata only."
                )
            ),
        )


class NaukriParser(GenericJobPageParser):
    source = "naukri"
    domains = ("naukri.com",)

    @classmethod
    def is_job_url(cls, url: str) -> bool:
        if not cls.can_handle(url):
            return False

        return bool(
            re.search(
                r"-(\d+)$",
                urlparse(url).path.rstrip("/"),
            )
        )

    def extract_external_job_id(
        self,
        url: str,
    ) -> str | None:
        match = re.search(
            r"-(\d+)$",
            url.rstrip("/"),
        )

        return match.group(1) if match else None


class IndeedParser(GenericJobPageParser):
    source = "indeed"
    domains = ("indeed.com",)

    @classmethod
    def is_job_url(cls, url: str) -> bool:
        parsed = urlparse(url)

        if not cls.can_handle(url):
            return False

        # Indeed email job links use the /rc/clk/dl path
        # or /viewjob and contain the job key `jk`.
        if (
            parsed.path.startswith("/rc/clk/dl")
            or parsed.path.startswith("/viewjob")
        ):
            params = dict(
                parse_qsl(parsed.query)
            )

            return bool(params.get("jk"))

        return False

    def extract_external_job_id(
        self,
        url: str,
    ) -> str | None:
        parsed = urlparse(url)
        params = dict(
            parse_qsl(parsed.query)
        )

        return params.get("jk")

    def parse(
        self,
        url: str,
        content: str | None = None,
    ) -> Job:
        jk = self.extract_external_job_id(url)

        # 1. First, attempt to parse directly from the
        # email HTML content if available.
        if content and jk:
            job_from_email = self._extract_from_email_html(
                content,
                jk,
                url,
            )

            if job_from_email:
                return job_from_email

        # 2. Fall back to standard HTTP fetch if
        # email content didn't yield a result.
        try:
            return super().parse(
                url,
                content=content,
            )

        except JDFetchError as exc:
            # Indeed aggressively protects job pages
            # with Cloudflare (403 / 401).
            cause = exc.__cause__

            http_error = (
                cause
                if isinstance(cause, requests.HTTPError)
                else None
            )

            is_protected = (
                http_error is not None
                and http_error.response is not None
                and http_error.response.status_code in (401, 403)
            )

            if is_protected and jk:
                clean_url = (
                    f"https://in.indeed.com/viewjob?jk={jk}"
                )

                return Job(
                    title=f"Indeed Job {jk}",
                    url=clean_url,
                    source=self.source,
                    external_job_id=jk,
                    jd_fetch_status="partial",
                    jd_fetch_error=(
                        "Indeed job page is protected; "
                        "no JD content could be fetched."
                    ),
                )

            raise

    def _extract_from_email_html(
        self,
        content: str,
        target_jk: str,
        original_url: str,
    ) -> Job | None:
        soup = BeautifulSoup(
            content,
            "html.parser",
        )

        # Find <a> tags linking to this job key.
        for a in soup.find_all(
            "a",
            href=True,
        ):
            href = a["href"]

            if "jk=" not in href:
                continue

            params = dict(
                parse_qsl(
                    urlparse(href).query
                )
            )

            if params.get("jk") != target_jk:
                continue

            title = a.get_text(strip=True)

            if not title or len(title) < 2:
                continue

            table = a.find_parent("table")

            company = None
            location = None
            salary = None

            if table:
                ps = [
                    p.get_text(strip=True)
                    for p in table.find_all("p")
                    if p.get_text(strip=True)
                ]

                if len(ps) > 0:
                    candidate = ps[0]
                    # Some cards repeat the title as the first <p> (or the
                    # anchor sits inside a one-cell table). A company that
                    # equals the title is not a company.
                    if candidate and candidate != title:
                        company = candidate

                if len(ps) > 1:
                    location = ps[1]

                if len(ps) > 2:
                    salary = ps[2]

            clean_url = (
                f"https://in.indeed.com/viewjob?jk={target_jk}"
            )

            return Job(
                title=title,
                company=company,
                location=location,
                salary=salary,
                url=clean_url,
                source=self.source,
                external_job_id=target_jk,
                jd_fetch_status="partial",
                jd_fetch_error=(
                    "JD extracted from email content only; "
                    "web fetch not used."
                ),
            )

        return None



def split_title_company(head: str, slug: str) -> tuple[str, str | None]:
    """
    Split a Hirist card head ("<Title> <Company>") using the URL slug.

    Slugs come in three shapes (all observed in live mails):
      1. <company>-<title>[-<exp>-yrs]-<id>   e.g. ozi-aiml-engineer-1676496
      2. <title>-<company>-<id>               e.g. senior-aiml-engineer-langchainlanggraph-1675617
      3. <title>-<id>                         e.g. aiml-engineer-1677493 (company absent)
    Returns (title, company); company is None when the boundary cannot
    be determined confidently.
    """
    title, company = _split_title_company_raw(head, slug)
    if company and title:
        title = _strip_trailing_company(title, company)
    return title, company


def _strip_trailing_company(title: str, company: str) -> str:
    """
    Drop a company name duplicated at the end of the title.

    Some cards render "<Company> - <Title> <Company>"; after the split
    the company leaks into the title's tail
    (e.g. title "AI Engineer (2-5 yrs) ConveGenius", company "ConveGenius").
    """
    title_norm = [
        re.sub(r"[^a-z0-9]", "", t.lower()) for t in title.split()
    ]
    company_norm = [
        re.sub(r"[^a-z0-9]", "", t.lower()) for t in company.split()
    ]
    company_norm = [t for t in company_norm if t]
    if not company_norm or len(company_norm) >= len(title_norm):
        return title
    if title_norm[-len(company_norm):] == company_norm:
        trimmed = " ".join(title.split()[: -len(company_norm)])
        if trimmed.strip():
            return trimmed.strip()
    return title


def _split_title_company_raw(head: str, slug: str) -> tuple[str, str | None]:
    """
    Split a Hirist card head ("<Title> <Company>") using the URL slug.

    Slugs come in three shapes (all observed in live mails):
      1. <company>-<title>[-<exp>-yrs]-<id>   e.g. ozi-aiml-engineer-1676496
      2. <title>-<company>-<id>               e.g. senior-aiml-engineer-langchainlanggraph-1675617
      3. <title>-<id>                         e.g. aiml-engineer-1677493 (company absent)
    Returns (title, company); company is None when the boundary cannot
    be determined confidently.
    """
    # Strip a trailing "(2-5 yrs)" experience fragment from the head —
    # it pollutes both the dash split and the title-only detection.
    head = re.sub(
        r"\s*\(\s*\d+\s*-\s*\d+\s*yrs?\s*\)\s*$", "", head, flags=re.IGNORECASE
    ).strip()

    core = re.sub(r"-\d+$", "", slug)
    core = re.sub(r"-\d+-\d+-yrs?$", "", core, flags=re.IGNORECASE)
    core_norm = [
        re.sub(r"[^a-z0-9]", "", t) for t in core.lower().split("-")
    ]
    core_norm = [t for t in core_norm if t]

    def norm_tokens(text: str) -> list[str]:
        tokens = [
            re.sub(r"[^a-z0-9]", "", t.lower()) for t in text.split()
        ]
        return [t for t in tokens if t]

    # Keep every word, but record its normalized form (None for
    # punctuation-only words like "-") so punctuation survives
    # in the title while matching works on normalized tokens.
    pairs = [
        (word, re.sub(r"[^a-z0-9]", "", word.lower()) or None)
        for word in head.split()
    ]
    head_norm = [norm for _, norm in pairs if norm]
    # Word index of each normalized token (for slicing `pairs`).
    word_at = [i for i, (_, norm) in enumerate(pairs) if norm]

    if not core_norm or len(head_norm) <= 1:
        return head, None

    # 1. Dash split for "<Company> - <Title>" heads on company-first
    #    slugs. The title side is the one carrying a job-title keyword;
    #    the company side must then match the slug's leading tokens.
    #    (Runs before the exact-cover check below: a dash split that
    #    self-validates against the slug is strictly better than
    #    treating the whole head as a company-less title.)
    if " - " in head:
        left, _, right = head.partition(" - ")
        left_norm = norm_tokens(left)
        right_norm = norm_tokens(right)
        left_kw = bool(_TITLE_KW_RX.search(left))
        right_kw = bool(_TITLE_KW_RX.search(right))
        if left_norm and right_norm and (left_kw != right_kw):
            company_side, title_side = (
                (right, left) if left_kw else (left, right)
            )
            company_norm = norm_tokens(company_side)
            if (
                len(company_norm) < len(core_norm)
                and core_norm[: len(company_norm)] == company_norm
            ):
                return title_side.strip(), company_side.strip()

    # 0. Exact cover: the card head's tokens are exactly the slug's core
    #    tokens (same order, nothing extra). The head is then the slug's
    #    "<company>-<title>" rendering with no separate company words —
    #    splitting it would fabricate a company from title words.
    #    e.g. head "Senior AI/ML Engineer - LangChain/LangGraph" with slug
    #    senior-aiml-engineer-langchainlanggraph-<id>, or head "AI Engineer"
    #    with slug ai-engineer-<id>.
    if head_norm == core_norm:
        return head, None

    # 2. Title-only / partial slug: the head's leading tokens are covered
    #    by the slug's tokens in order (the slug names the title, plus
    #    maybe a skill/category tag), and the company name only appears
    #    in the card as the trailing words.
    #    e.g. head "Software Engineer DEUTSCHE TELEKOM ..." with slug
    #    software-engineer-java-<id> -> company = "DEUTSCHE TELEKOM ...".
    if len(head_norm) > 2:
        consumed = 0
        core_pos = 0
        for token in head_norm:
            if core_pos < len(core_norm) and token == core_norm[core_pos]:
                core_pos += 1
                consumed += 1
            else:
                break
        leftover = head_norm[consumed:]
        _LEGAL_SUFFIXES = {
            "pvt", "ltd", "llp", "inc", "private", "limited", "co",
            "corp", "llc", "plc", "gmbh", "group", "holdings",
        }
        if (
            consumed >= 2
            and leftover
            and not set(leftover) <= _LEGAL_SUFFIXES
        ):
            cut = word_at[consumed]
            return (
                " ".join(w for w, _ in pairs[:cut]),
                " ".join(w for w, _ in pairs[cut:]) or None,
            )

    # 3. Structural match at some split point k. The card's company may
    #    extend past the slug's company tokens (legal suffixes like
    #    "Pvt. Ltd." / "Inc."), so the remainder only needs to START
    #    with them. Try the largest company first: single leading title
    #    words ("AI/ML", "Senior") must not win over the real boundary.
    for k in range(len(core_norm) - 1, 0, -1):
        comp_tokens = core_norm[:k]
        title_tokens = core_norm[k:]
        # Card order: "<Title> <Company...>"
        if (
            len(title_tokens) < len(head_norm)
            and head_norm[: len(title_tokens)] == title_tokens
            and head_norm[
                len(title_tokens): len(title_tokens) + k
            ] == comp_tokens
        ):
            cut = word_at[len(title_tokens)]
            return (
                " ".join(w for w, _ in pairs[:cut]),
                " ".join(w for w, _ in pairs[cut:]),
            )
        # Card order: "<Company...> <Title>"
        if (
            len(comp_tokens) < len(head_norm)
            and head_norm[:k] == comp_tokens
            and head_norm[k : k + len(title_tokens)] == title_tokens
        ):
            # Company words sit before the title; the equality checks
            # above pin down the boundary.
            cut = word_at[k]
            return (
                " ".join(w for w, _ in pairs[cut:]),
                " ".join(w for w, _ in pairs[:cut]),
            )

    # 4. Block fallback: the slug's company prefix appears verbatim as a
    #    contiguous run inside the card (card titles are often truncated
    #    vs the slug, and the company may carry extra legal-suffix words).
    for k in range(min(len(core_norm), len(head_norm) - 1), 0, -1):
        block = core_norm[:k]
        for p in range(1, len(head_norm) - k + 1):
            if head_norm[p : p + k] == block:
                cut = word_at[p]
                return (
                    " ".join(w for w, _ in pairs[:cut]),
                    " ".join(w for w, _ in pairs[cut:]),
                )

    # 5. Trailing-foreign-word fallback: a company name that appears in
    #    the card but nowhere in the slug (e.g. "AI Engineer - LLM/RAG
    #    HiringBlaze" with slug ai-engineer-llmrag-fintech-<id>).
    for n in range(min(3, len(head_norm) - 2), 0, -1):
        tail = head_norm[-n:]
        if not any(token in core_norm for token in tail):
            cut = word_at[len(head_norm) - n]
            return (
                " ".join(w for w, _ in pairs[:cut]),
                " ".join(w for w, _ in pairs[cut:]),
            )

    return head, None


class HiristParser(GenericJobPageParser):
    source = "hirist"
    domains = ("hirist.com", "hirist.tech")

    # Real job URLs look like https://www.hirist.tech/j/<company>-<title>-<min>-<max>-yrs-<id>
    _SLUG_RX = re.compile(r"/j/([a-z0-9\-]+?)(?:[/?]|$)", re.IGNORECASE)
    _TRAILING_ID_RX = re.compile(r"-(\d+)(?:[/?]|$)")
    # Card text inside alert mails: "Data Analyst IQVIA · 2 - 7 Yrs · Bangalore"
    # (the experience segment is optional on some cards)
    _CARD_TEXT_RX = re.compile(
        r"^(?P<head>.+?)"
        r"(?:\s*·\s*"
        r"(?P<exp>\d+\s*-\s*\d+\s*Yrs?|Fresher(?:\s*-\s*\d+\s*Yrs?)?|[IVXLCDM]+\s*-\s*[IVXLCDM]+\s*Yrs?|0-\d+\s*Yrs?)"
        r")?"
        r"(?:\s*·\s*(?P<loc>.+?))?\s*$",
        re.IGNORECASE,
    )

    @classmethod
    def is_job_url(cls, url: str) -> bool:
        if not cls.can_handle(url):
            return False
        parsed = urlparse(url)
        path_lower = parsed.path.lower()
        if "/job/" in path_lower or "/jobs/" in path_lower:
            return True
        # Hirist job slugs: /j/<slug>-<numeric-id>
        match = cls._SLUG_RX.search(parsed.path)
        return bool(match and cls._TRAILING_ID_RX.search(match.group(1)))

    def extract_external_job_id(
        self,
        url: str,
    ) -> str | None:
        parsed = urlparse(url)
        match = self._SLUG_RX.search(parsed.path)
        if match:
            id_match = self._TRAILING_ID_RX.search(match.group(1))
            if id_match:
                return id_match.group(1)
        # Fallback: any standalone numeric path segment (legacy /job/<id>)
        for part in parsed.path.rstrip("/").split("/"):
            if part.isdigit():
                return part
        return None

    def _extract_from_email_html(
        self,
        content: str,
        url: str,
    ) -> Job | None:
        """
        Parse the job card embedded in Hirist alert emails.

        Card anchor text: "<Title> <Company> · <exp> · <location>".
        The URL slug (<company>-<title>-<min>-<max>-yrs-<id>) is used to
        split the company name from the title when possible.
        """
        slug = ""
        match = self._SLUG_RX.search(urlparse(url).path)
        if match:
            slug = match.group(1)

        soup = BeautifulSoup(content, "html.parser")

        seen_ids: set[str] = set()
        jobs: list[Job] = []

        for anchor in soup.find_all("a", href=True):
            href = unwrap_redirect_url(anchor["href"])
            if not self.is_job_url(href):
                continue

            job_id = self.extract_external_job_id(href)
            if not job_id or job_id in seen_ids:
                continue

            text = " ".join(
                anchor.get_text(" ", strip=True).split()
            )
            card = self._CARD_TEXT_RX.match(text)

            title: str | None = None
            company: str | None = None
            experience: str | None = None
            location: str | None = None

            if card:
                head = card.group("head").strip()
                experience = (card.group("exp") or "").strip() or None
                location = (card.group("loc") or "").strip() or None

                title, company = split_title_company(head, slug)
            else:
                title = text or None

            if not title:
                continue

            seen_ids.add(job_id)
            jobs.append(
                Job(
                    title=title,
                    company=company,
                    location=location,
                    experience=experience,
                    salary=None,
                    description=None,
                    url=normalize_url(f"https://www.hirist.tech/j/{slug}" if slug else href),
                    source=self.source,
                    external_job_id=job_id,
                    posted_at=None,
                    jd_fetch_status="partial",
                    jd_fetch_error=(
                        "Extracted from email card only; "
                        "JD body requires the JD pipeline (Chrome fetch)."
                    ),
                )
            )

        if not jobs:
            return None

        # The worker processes one URL at a time; return the job matching
        # the requested URL when present, else the first card found.
        requested_id = self.extract_external_job_id(url)
        for job in jobs:
            if job.external_job_id == requested_id:
                return job
        return jobs[0]

    def parse(
        self,
        url: str,
        content: str | None = None,
    ) -> Job:
        # 1. Hirist alert mails embed full job cards — prefer them.
        if content:
            job_from_email = self._extract_from_email_html(content, url)
            if job_from_email:
                return job_from_email

        # 2. Fall back to the public job page (SSR has limited data; the
        #    JD body hydrates client-side, so this often yields metadata
        #    only — the JD pipeline completes it later).
        if not content:
            try:
                page_text = fetch_page_with_retry(url)
                content = page_text
            except Exception as e:
                raise JDFetchError(f"Hirist JD fetch failed for {url}: {e}") from e

        soup = BeautifulSoup(content, "html.parser")
        job_data = self.extract_job_posting(soup)

        return Job(
            title=job_data.get("title"),
            company=job_data.get("company"),
            location=job_data.get("location"),
            experience=job_data.get("experience"),
            salary=job_data.get("salary"),
            description=job_data.get("description"),
            url=normalize_url(url),
            source=self.source,
            external_job_id=self.extract_external_job_id(url) or uuid4().hex[:12],
            posted_at=job_data.get("posted_at"),
            jd_fetch_status=(
                "fetched"
                if job_data.get("description")
                else "partial"
            ),
            jd_fetch_error=(
                None
                if job_data.get("description")
                else ("No JD content could be extracted from " "the job page; stored partial metadata only.")
            ),
        )

class InternshalaParser(GenericJobPageParser):
    source = "internshala"
    domains = ("internshala.com",)

    @classmethod
    def can_handle(cls, url: str) -> bool:
        domain = get_domain(url)

        return (
            domain == "internshala.com"
            or domain.endswith(".internshala.com")
        )

    @classmethod
    def is_job_url(cls, url: str) -> bool:
        parsed = urlparse(url)
        domain = get_domain(url)

        # Direct Internshala job/internship URL.
        if domain == "internshala.com":
            return parsed.path.startswith(
                (
                    "/job/detail/",
                    "/internship/detail/",
                )
            )

        # Internshala email tracking URL.
        if (
            domain == "et.internshala.com"
            and "/CL0/" in parsed.path
        ):
            decoded_path = unquote(parsed.path)

            return (
                "/job/detail/" in decoded_path
                or "/internship/detail/" in decoded_path
            )

        return False

    def parse(
        self,
        url: str,
        content: str | None = None,
    ) -> Job:
        actual_url = self._extract_job_url(url)

        job = super().parse(
            actual_url,
            content=content,
        )

        job.source = self.source
        job.url = normalize_url(actual_url)
        job.external_job_id = (
            self.extract_external_job_id(actual_url)
        )

        return job

    @staticmethod
    def _extract_job_url(url: str) -> str:
        parsed = urlparse(url)

        if get_domain(url) == "internshala.com":
            return url

        decoded_path = unquote(parsed.path)

        match = re.search(
            r"(https?://internshala\.com/"
            r"(?:job|internship)/detail/[^\s]+)",
            decoded_path,
            re.IGNORECASE,
        )

        if not match:
            raise ValueError(
                "Unable to extract Internshala job URL."
            )

        return match.group(1)

    def extract_external_job_id(
        self,
        url: str,
    ) -> str | None:
        match = re.search(
            r"/(?:job|internship)/detail/"
            r"[^/]*?(\d+)(?:\?.*)?$",
            url.rstrip("/"),
        )

        return match.group(1) if match else None


# ---------------------------------------------------------------------------
# Parser discovery
# ---------------------------------------------------------------------------


def _get_all_subclasses(
    cls: type,
) -> list[type]:
    """
    Recursively find all subclasses of a given class.
    """
    subclasses = []

    for sub in cls.__subclasses__():
        subclasses.extend(
            _get_all_subclasses(sub)
        )
        subclasses.append(sub)

    return subclasses


def get_parser(
    url: str,
) -> PlatformParser | None:
    """
    Find the platform parser capable of handling
    the supplied URL.

    Recursively inspects all subclasses of
    PlatformParser.
    """
    parser_classes = _get_all_subclasses(
        PlatformParser
    )

    for parser_class in parser_classes:
        if getattr(parser_class, "domains", ()):
            if parser_class.can_handle(url):
                return parser_class()

    return None


def parse_job_url(
    url: str,
    content: str | None = None,
) -> Job | None:
    """
    Parse a job URL using the appropriate platform parser.
    """
    parser = get_parser(url)

    if parser is None:
        return None

    return parser.parse(
        url,
        content=content,
    )
