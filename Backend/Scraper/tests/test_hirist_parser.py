import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.stdout.reconfigure(encoding='utf-8')

from Scraper.parser import extract_urls, get_parser, unwrap_redirect_url

# 1. Unwrap tests
wrapped = "https://postoffice.hirist.tech/CL0/https:%2F%2Fwww.hirist.tech%2Fj%2Fiqvia-data-analyst-2-7-yrs-1679995%3Fref=recom_apply/1/010101a16ddd0978-38da9d90-2481-4d38-b519-d8e1ab05c552-000000/ZPu8CGOscmWbeEqRyCo8GaaGaESxcBSpvNv7wZVhCLI=452"
unwrapped = unwrap_redirect_url(wrapped)
print("Hirist unwrap:", unwrapped)
assert unwrapped == "https://www.hirist.tech/j/iqvia-data-analyst-2-7-yrs-1679995", unwrapped

li = "https://www.linkedin.com/e/v2?urlhash=1Q9e&url=https%3A%2F%2Fwww%2Elinkedin%2Ecom%2Fjobs%2Fview%2F4123456789"
li_unwrapped = unwrap_redirect_url(li)
print("LinkedIn unwrap:", li_unwrapped)
assert "linkedin.com/jobs/view/4123456789" in li_unwrapped, li_unwrapped

# 2. Parser discovery + is_job_url on unwrapped URLs
p = get_parser(unwrapped)
print("Parser:", type(p).__name__)
assert p is not None and type(p).__name__ == "HiristParser"
assert p.is_job_url(unwrapped), "is_job_url failed for /j/ slug"
print("external_job_id:", p.extract_external_job_id(unwrapped))
assert p.extract_external_job_id(unwrapped) == "1679995"

# 3. Full extract_urls on a realistic email HTML snippet
email_html = '''
<html><body>
<a href="https://postoffice.hirist.tech/CL0/https:%2F%2Fwww.hirist.tech%2Fj%2Fiqvia-data-analyst-2-7-yrs-1679995%3Fref=recom_apply/1/010101/tok1">Data Analyst IQVIA &middot; 2 - 7 Yrs &middot; Bangalore</a>
<a href="https://postoffice.hirist.tech/CL0/https:%2F%2Fwww.hirist.tech%2Fj%2Fcywarden-ai-ml-engineer-1-4-yrs-1679716%3Fref=recom_apply/2/010101/tok2">AI ML Engineer CyWarden &middot; 1 - 4 Yrs &middot; Hyderabad</a>
<img src="https://recruiter-static-content.s3.ap-south-1.amazonaws.com/CompanyLogos/centralised-3212.webp">
</body></html>
'''
urls = extract_urls(email_html)
print("extract_urls:", urls)
assert "https://www.hirist.tech/j/iqvia-data-analyst-2-7-yrs-1679995" in urls
assert "https://www.hirist.tech/j/cywarden-ai-ml-engineer-1-4-yrs-1679716" in urls
assert not any("postoffice" in u for u in urls)
assert not any("webp" in u for u in urls)

# 4. Email card extraction
job = p.parse(urls[0], content=email_html)
print("Job:", job.title, "|", job.company, "|", job.experience, "|", job.location, "|", job.external_job_id, "|", job.jd_fetch_status)
assert job.title == "Data Analyst"
assert job.company == "IQVIA"
assert job.experience == "2 - 7 Yrs"
assert job.location == "Bangalore"
assert job.external_job_id == "1679995"
assert job.jd_fetch_status == "partial"

job2 = p.parse("https://www.hirist.tech/j/cywarden-ai-ml-engineer-1-4-yrs-1679716", content=email_html)
print("Job2:", job2.title, "|", job2.company, "|", job2.experience, "|", job2.location)
assert job2.title == "AI ML Engineer"
assert job2.company == "CyWarden"

# 5. split_title_company regressions (slug-shape ambiguity bugs)
from Scraper.parser import split_title_company

split_cases = [
    # shape-2 slug (title-skill): exact cover must NOT split into fake company
    (
        "senior-aiml-engineer-langchainlanggraph-1675617",
        "Senior AI/ML Engineer - LangChain/LangGraph",
        ("Senior AI/ML Engineer - LangChain/LangGraph", None),
    ),
    # shape-1 slug with dash: dash rule wins over exact cover
    (
        "convegenius-ai-engineer-1678409",
        "ConveGenius - AI Engineer (2-5 yrs)",
        ("AI Engineer", "ConveGenius"),
    ),
    # duplicated company at the tail must be stripped from the title
    (
        "convegenius-ai-engineer-1678409",
        "ConveGenius - AI Engineer (2-5 yrs) ConveGenius",
        ("AI Engineer (2-5 yrs)", "ConveGenius"),
    ),
    # title-only head matching the slug must not yield company="AI"
    ("ai-engineer-1677556", "AI Engineer", ("AI Engineer", None)),
    # classic company-first card
    ("iqvia-data-analyst-2-7-yrs-1679995", "Data Analyst IQVIA", ("Data Analyst", "IQVIA")),
    # title + legal-suffix company
    (
        "software-engineer-java-2-4-yrs-1675045",
        "Software Engineer DEUTSCHE TELEKOM DIGITAL LABS PRIVATE LIMITED",
        ("Software Engineer", "DEUTSCHE TELEKOM DIGITAL LABS PRIVATE LIMITED"),
    ),
]
for slug, head, expected in split_cases:
    got = split_title_company(head, slug)
    print(f"split: {head!r} -> {got}")
    assert got == expected, f"slug={slug!r} head={head!r}: {got} != {expected}"

print("ALL PARSER TESTS PASSED")
