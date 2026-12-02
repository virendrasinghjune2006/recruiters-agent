"""Career-page / generic adapter.

Default for every URL nothing else matched: company career portals and ATS
providers (Workday, Greenhouse, Lever, SmartRecruiters, Taleo, SAP
SuccessFactors, Ashby...). The generic TAR_JS snapshot + profile-driven fill
covers most of them; the common cross-provider quirks live here:

- Forms are frequently embedded in iframes - snapshot() already tags every
  frame; the instructor/LLM must pick elements from any frame (ids are
  f<frame>-<n>).
- Workday splits long forms into sections with Next buttons and a final
  "Review" section; confirmation usually says "thank you for your application".
- Greenhouse/Lever deep-links to the description page with one Apply button
  that navigates to the real form - the APPLY_PATTERN hint covers it.
"""

NAME = "career_page"

FORM_HOSTS = (
    "myworkdayjobs.com", "greenhouse.io", "lever.co", "smartrecruiters.com",
    "jobvite.com", "taleo.net", "successfactors.com", "ashbyhq.com",
    "eightfold.ai", "recrutitee.com", "zoho.com",
)

BLOCK_PATTERNS = (
    r"no longer accepting applications",
    r"this job (has been )?(closed|filled|removed)",
    r"position (has been )?filled",
)

APPLY_PATTERN = r"apply( now| for this job| here)?"
REVIEW_PATTERN = r"review (your|the) (application|information|details)"
CONFIRM_PATTERN = \
    r"thank you for (your )?(application|applying|interest)|" \
    r"your (application|response) (has|was) (been )?(submitted|received)"


def match(netloc, url, source=None):
    return True   # generic fallback: always matches
