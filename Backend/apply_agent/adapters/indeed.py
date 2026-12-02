"""Indeed adapter — validated end-to-end on 2026-10-29 (job #336, submitted).

Facts encoded here:
- Job details live on in.indeed.com/viewjob?jk=...
- "Apply now" opens smartapply.indeed.com (Indeed Apply), usually in the same
  tab; the smartapply URL carries the original jk inside its pingbackUrl param.
- Indeed pre-fills from the user's Indeed profile and often lands directly on
  the "Review your application" step — the review step can be the FIRST step.
- Indeed shows a reCAPTCHA footer line on every page; it must never be treated
  as a captcha wall (apply_agent filters it in the main-frame check).
"""

NAME = "indeed"

FORM_HOSTS = ("smartapply.indeed.com",)

BLOCK_PATTERNS = (
    r"request blocked",
    r"additional verification required",
    r"just a moment",
    r"you have been blocked",
)

APPLY_PATTERN = r"apply now"
REVIEW_PATTERN = r"review your application"
CONFIRM_PATTERN = r"your application has been submitted"


def match(netloc, url, source=None):
    u = (url or "").lower()
    return ("indeed.com" in (netloc or "")) or ("indeed.com" in u) \
        or ((source or "").lower() == "indeed")
