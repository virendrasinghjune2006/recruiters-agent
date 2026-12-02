import pytest

from job_intelligence.parsing import ParserRegistry
from job_intelligence.parsing.html_cleaner import clean_html_text
from job_intelligence.stages.parse import PageAccessBlocked, parse_job_html


def test_cleaner_removes_noise_and_enforces_cap():
    cleaned = clean_html_text(
        "<html><nav>Menu</nav><div class='cookie-banner'>accept</div>"
        "<script>secret()</script><main><h1>Engineer</h1><p>Python role</p></main></html>",
        max_tokens=8,
    )
    assert "Menu" not in cleaned
    assert "accept" not in cleaned
    assert "secret" not in cleaned
    assert len(cleaned) <= 32


def test_registry_prioritizes_jsonld_job_posting():
    html = """<script type="application/ld+json">{
      "@context":"https://schema.org", "@type":"JobPosting",
      "title":"Backend Engineer", "description":"Build APIs",
      "hiringOrganization":{"name":"Example Co"},
      "jobLocation":{"address":{"addressLocality":"Pune"}}
    }</script><h1>Other title</h1>"""
    parser = ParserRegistry().resolve("https://jobs.example.com/role/1")
    fields = parser.parse(html)
    assert fields["title"] == "Backend Engineer"
    assert fields["company"] == "Example Co"
    assert fields["description"] == "Build APIs"
    assert fields["location"] == "Pune"


def test_registry_uses_embedded_state_then_configured_selectors(tmp_path):
    registry = ParserRegistry(tmp_path)
    registry.save_config("jobs.example.com", {"company": "[data-company]"})
    parser = registry.resolve("https://jobs.example.com/posting")
    html = """<script id="__NEXT_DATA__" type="application/json">
      {"props":{"pageProps":{"job":{"title":"Data Engineer",
      "description":"Warehouse role"}}}}
    </script><span data-company="">Example Inc</span>"""
    fields = parser.parse(html)
    assert fields["title"] == "Data Engineer"
    assert fields["description"] == "Warehouse role"
    assert fields["company"] == "Example Inc"


def test_registry_rejects_non_css_parser_payload(tmp_path):
    registry = ParserRegistry(tmp_path)
    try:
        registry.save_config("jobs.example.com", {"title": "__import__('os')"})
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe selector was accepted")


def test_internshala_builtin_selectors_extract_job_fields():
    html = """
    <h1 class="heading_2_4 heading_title">Junior Sales Executive</h1>
    <p class="company-name">WeMakeScholars</p>
    <div id="job-ai_summary-container">
      <div class="job_summary">Role Overview: Manage applications, support
      students, coordinate with partners, and maintain accurate records.</div>
    </div>
    """
    parser = ParserRegistry().resolve("https://internshala.com/job/detail/example")

    fields = parse_job_html(html, "https://internshala.com/job/detail/example", parser)

    assert fields["title"] == "Junior Sales Executive"
    assert fields["company"] == "WeMakeScholars"
    assert "Manage applications" in fields["description"]
    assert parser.version == "builtin-2"


def test_indeed_builtin_selectors_extract_job_fields():
    html = """
    <div data-testid="jobsearch-JobInfoHeader-title">Operations Manager</div>
    <div data-testid="jobsearch-CompanyInfoContainer">
      <a>Nexhire Solutions</a><span>Vasai, Maharashtra</span>
    </div>
    <div class="react-native-html-content simple-job-description-html">
      Operations role in industrial automation. Lead maintenance teams and
      improve safety, production quality, and equipment reliability.
    </div>
    """
    parser = ParserRegistry().resolve("https://in.indeed.com/viewjob?jk=example")

    fields = parse_job_html(html, "https://in.indeed.com/viewjob?jk=example", parser)

    assert fields["title"] == "Operations Manager"
    assert fields["company"] == "Nexhire Solutions"
    assert "industrial automation" in fields["description"]


def test_access_challenge_is_not_treated_as_a_job_description():
    html = """
    <html><head><title>Additional Verification Required</title></head>
    <body><main class="error">Cloudflare Ray ID: example. Verify you are human.</main></body></html>
    """
    parser = ParserRegistry().resolve("https://in.indeed.com/viewjob?jk=blocked")

    with pytest.raises(PageAccessBlocked, match="anti-bot verification"):
        parse_job_html(html, "https://in.indeed.com/viewjob?jk=blocked", parser)
