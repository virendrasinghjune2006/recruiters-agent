import re

from bs4 import BeautifulSoup


REMOVE_TAGS = (
    "script",
    "style",
    "svg",
    "nav",
    "header",
    "footer",
    "form",
    "iframe",
    "noscript",
    "aside",
)
NOISE_PATTERN = re.compile(
    r"cookie|consent|advert|sponsor|banner|breadcrumb|navigation|footer",
    re.IGNORECASE,
)


def clean_html_text(raw_html: str | None, max_tokens: int = 3000) -> str:
    """Return compact visible text, bounded before it can reach an LLM."""
    if not raw_html:
        return ""

    soup = BeautifulSoup(raw_html, "html.parser")

    for tag in soup(REMOVE_TAGS):
        tag.decompose()

    for tag in soup.find_all(True):
        if tag.attrs is None:
            continue
        marker_values = []
        for name in ("id", "class", "role", "aria-label"):
            value = tag.get(name)
            if isinstance(value, str):
                marker_values.append(value)
            elif isinstance(value, list):
                marker_values.extend(item for item in value if isinstance(item, str))
        marker = " ".join(marker_values)
        if marker and NOISE_PATTERN.search(marker):
            tag.decompose()

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in soup.get_text("\n").splitlines()
    ]
    text = "\n".join(line for line in lines if line)

    # A conservative character estimate keeps input bounded without a tokenizer dependency.
    max_chars = max(max_tokens, 1) * 4
    if len(text) > max_chars:
        text = text[:max_chars]
        last_break = text.rfind("\n")
        if last_break > max_chars * 0.75:
            text = text[:last_break]

    return text.strip()