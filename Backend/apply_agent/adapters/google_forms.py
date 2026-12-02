"""Google Forms adapter.

Google-Form intake (user sends the link on Telegram / CLI). DOM specifics:
- One section per page; navigation via "Next" / "Back" buttons; the last page
  has a "Submit" button.
- Required fields are marked with an asterisk text node and
  aria-required="true" / [required] wrappers around role=radio lists -
  TAG_JS covers inputs, selects, textareas, radios and checkboxes.
- Free-text boxes are usually single-line inputs; long answers are textareas.
- File upload sections contain a real input[type=file] - upload_resume works.
- Some forms require sign-in; BLOCK_PATTERNS makes that a human wall, and the
  login must be completed in the user's real Chrome (chrome_profile cookies:
  a Google account logged into that profile unlocks these silently).
- Confirmation page: "Your response has been recorded" -> done(submitted).
"""

NAME = "google_forms"

FORM_HOSTS = ("docs.google.com",)

BLOCK_PATTERNS = (
    r"sign in to continue",
    r"you must sign in",
)

APPLY_PATTERN = r"submit"
REVIEW_PATTERN = r"review your answers"
CONFIRM_PATTERN = r"your response has been recorded"


def match(netloc, url, source=None):
    u = (url or "").lower()
    return "docs.google.com" in (netloc or "") \
        or ("docs.google.com/forms" in u) or ("forms.gle/" in u)
