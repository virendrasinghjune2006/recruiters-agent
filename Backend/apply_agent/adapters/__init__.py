"""Site adapters.

Each adapter is a data module: it matches a URL (+ optional platform hint from
the scraper) and declares the patterns the engine and the LLM/instructor rely
on: which hosts are form pages, how blocked/expired pages look, and how to
recognize the review and confirmation steps.

The generic form engine (TAG_JS snapshot + profile-driven decisions) stays
platform-agnostic; adapters only carry per-site knowledge.
"""

from . import indeed, google_forms, career_page

ALL = [indeed, google_forms, career_page]


def adapter_for(url, source=None):
    """First matching adapter; career_page is the generic fallback."""
    from urllib.parse import urlparse
    netloc = urlparse(url or "").netloc.lower()
    for mod in ALL:
        try:
            if mod.match(netloc, url, source):
                return mod
        except Exception:
            continue
    return career_page


def form_hosts():
    """Hosts that are application-form pages (belong to the application tab)."""
    hosts = set()
    for mod in ALL:
        hosts.update(getattr(mod, "FORM_HOSTS", ()))
    return hosts
