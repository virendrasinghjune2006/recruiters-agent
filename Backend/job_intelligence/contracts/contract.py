"""
Job Intelligence layer.

This module defines the contract between the Job Scraper application
and any external LLM that performs JD analysis. It contains:

1. Controlled vocabularies (categories, employment types, work modes,
   seniority levels, skill categories).
2. Skill/tag name normalization and canonicalization helpers.
3. Validation of LLM analysis payloads (batch-oriented).
4. Shared JD text helpers.

The module is LLM-agnostic: it never calls an LLM. It only defines
the input/output contract and validation rules. The caller (ChatGPT,
a future own LLM, ...) performs the reasoning and submits results
through the MCP tool or service layer.
"""

from datetime import datetime

from bs4 import BeautifulSoup

# Canonical skill-name matching lives with the Skill/Tag master tables
# in the core catalog schema (models.py); the analysis contract only
# consumes it.
from core.models import alias_canonical_name, skill_key

# ----------------------------------------------------------------------
# Controlled vocabularies
# ----------------------------------------------------------------------

JOB_CATEGORIES = (
    "AI/ML",
    "Backend",
    "Frontend",
    "Full Stack",
    "Data",
    "DevOps/Cloud",
    "Mobile",
    "QA/Testing",
    "Cybersecurity",
    "Software Development",
    "Other",
)

EMPLOYMENT_TYPES = (
    "Full Time",
    "Part Time",
    "Internship",
    "Contract",
    "Freelance",
    "Temporary",
    "Other",
)

WORK_MODES = (
    "Remote",
    "Hybrid",
    "Onsite",
    "Other",
)

SENIORITY_LEVELS = (
    "Intern",
    "Fresher",
    "Junior",
    "Mid",
    "Senior",
    "Lead",
    "Other",
)

SKILL_CATEGORIES = (
    "Backend",
    "Frontend",
    "Database",
    "DevOps/Cloud",
    "Data/ML",
    "Mobile",
    "Testing",
    "Environment",
    "Development",
    "Other",
)

REQUIREMENT_LEVELS = (
    "required",
    "preferred",
    "flexible",
)

ANALYSIS_VERSION = 1

# ----------------------------------------------------------------------
# Skill canonicalization
# ----------------------------------------------------------------------
#
# Canonical-key derivation, variant collapsing and alias display names
# moved to models.py (skill_key / alias_canonical_name) — they belong to
# the Skill/Tag master tables, which this contract validates against.
# ----------------------------------------------------------------------


def clean_jd_html(raw_description: str | None) -> str | None:
    """
    Convert an HTML job description into plain, readable text.

    Used before sending JD content to an LLM. The raw content stored
    in the database is never modified.
    """
    if not raw_description:
        return None

    if "<" not in raw_description and "&" not in raw_description:
        return raw_description.strip()

    soup = BeautifulSoup(raw_description, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    text = soup.get_text(separator="\n")

    stripped: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if line or (stripped and stripped[-1]):
            stripped.append(line)

    cleaned = "\n".join(stripped).strip()

    return cleaned or None


# ----------------------------------------------------------------------
# Analysis payload validation
# ----------------------------------------------------------------------


class AnalysisValidationError(ValueError):
    """
    Raised when an LLM analysis result fails validation.
    """

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _as_int(value, field: str, errors: list[str]) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{field} must be an integer or null, got {value!r}")
        return None
    if value < 0:
        errors.append(f"{field} must be >= 0, got {value}")
        return None
    return value


def _checked_enum(value, allowed, field: str, errors: list[str]):
    if value is None:
        return None
    if not isinstance(value, str) or value not in allowed:
        errors.append(
            f"{field} '{value}' is not one of: {', '.join(allowed)}"
        )
        return None
    return value


def _clean_str(value, field: str, errors: list[str], max_len: int):
    if value is None:
        return None
    if not isinstance(value, str):
        errors.append(f"{field} must be a string or null, got {value!r}")
        return None
    value = value.strip()
    if not value:
        return None
    return value[:max_len]


def _validate_location(payload_location, errors: list[str]) -> dict | None:
    if payload_location is None:
        return None
    if not isinstance(payload_location, dict):
        errors.append("location must be an object or null")
        return None

    location = {
        "city": _clean_str(
            payload_location.get("city"), "location.city", errors, 200
        ),
        "state": _clean_str(
            payload_location.get("state"), "location.state", errors, 200
        ),
        "country": _clean_str(
            payload_location.get("country"), "location.country", errors, 200
        ),
    }

    return location if any(location.values()) else None


def _validate_experience(payload_experience, errors: list[str]) -> dict | None:
    if payload_experience is None:
        return None
    if not isinstance(payload_experience, dict):
        errors.append("experience must be an object or null")
        return None

    experience = {
        "min_years": _as_int(
            payload_experience.get("min_years"),
            "experience.min_years",
            errors,
        ),
        "max_years": _as_int(
            payload_experience.get("max_years"),
            "experience.max_years",
            errors,
        ),
        "requirement": _checked_enum(
            payload_experience.get("requirement"),
            REQUIREMENT_LEVELS,
            "experience.requirement",
            errors,
        ),
        "raw_text": _clean_str(
            payload_experience.get("raw_text"),
            "experience.raw_text",
            errors,
            500,
        ),
    }

    if (
        experience["min_years"] is not None
        and experience["max_years"] is not None
        and experience["min_years"] > experience["max_years"]
    ):
        errors.append("experience.min_years must be <= experience.max_years")

    if any(v is not None for v in experience.values()):
        return experience

    return None


def _validate_education(payload_education, errors: list[str]) -> dict | None:
    if payload_education is None:
        return None
    if not isinstance(payload_education, dict):
        errors.append("education must be an object or null")
        return None

    education = {
        "level": _clean_str(
            payload_education.get("level"), "education.level", errors, 100
        ),
        "degree": _clean_str(
            payload_education.get("degree"), "education.degree", errors, 200
        ),
        "field": _clean_str(
            payload_education.get("field"), "education.field", errors, 300
        ),
        "requirement": _checked_enum(
            payload_education.get("requirement"),
            REQUIREMENT_LEVELS,
            "education.requirement",
            errors,
        ),
    }

    if any(v is not None for v in education.values()):
        return education

    return None


def _validate_skills(payload_skills, errors: list[str]) -> list[dict]:
    """
    Validate and normalize the skills list.

    Returns a list of {"name": ..., "category": ...} dicts. Names are
    canonicalized through the alias map; unknown categories fall back
    to "Other" with a recorded notice (not a hard error, so that valid
    skills are not dropped because of a soft taxonomy miss).
    """
    if payload_skills is None:
        return []

    if not isinstance(payload_skills, list):
        errors.append("skills must be a list")
        return []

    validated: list[dict] = []
    seen_keys: set[str] = set()

    for i, item in enumerate(payload_skills):
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict) or not item.get("name"):
            errors.append(f"skills[{i}] must provide a name")
            continue

        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"skills[{i}].name must be a non-empty string")
            continue

        name = name.strip()[:200]
        canonical = alias_canonical_name(name) or name
        key = skill_key(canonical)

        if key in seen_keys:
            continue  # duplicate within the same result - skip silently

        seen_keys.add(key)

        category = item.get("category")
        if category is not None:
            if not isinstance(category, str) or category not in SKILL_CATEGORIES:
                category = "Other"
        else:
            category = None

        validated.append(
            {
                "name": canonical,
                "category": category,
            }
        )

    return validated


def _validate_tags(payload_tags, errors: list[str]) -> list[str]:
    if payload_tags is None:
        return []

    if not isinstance(payload_tags, list):
        errors.append("tags must be a list")
        return []

    validated: list[str] = []
    seen_keys: set[str] = set()

    for i, tag in enumerate(payload_tags):
        if not isinstance(tag, str) or not tag.strip():
            errors.append(f"tags[{i}] must be a non-empty string")
            continue

        name = tag.strip()[:200]
        canonical = alias_canonical_name(name) or name
        key = skill_key(canonical)

        if key in seen_keys:
            continue

        seen_keys.add(key)
        validated.append(canonical)

    return validated


def validate_analysis_item(item: any) -> dict:
    """
    Validate a single LLM analysis result.

    Returns a normalized dict ready for persistence:

        {
            "job_id": int,
            "category": str,
            "role": str,
            "seniority": str,
            "employment_type": str,
            "work_mode": str,
            "location": dict,
            "education": dict,
            "experience": dict,
            "skills": list[dict],
            "tags": list[str],
            "analysis_version": int,
            "analyzed_at": datetime
        }

    Raises AnalysisValidationError on any hard validation failure.
    """
    errors: list[str] = []

    if not isinstance(item, dict):
        raise AnalysisValidationError(["result must be a JSON object"])

    job_id = item.get("job_id")
    if isinstance(job_id, bool) or not isinstance(job_id, int):
        errors.append("job_id must be an integer")
        raise AnalysisValidationError(errors or ["job_id must be an integer"])

    validated: dict = {
        "job_id": job_id,
        "category": _checked_enum(
            item.get("category"), JOB_CATEGORIES, "category", errors
        ),
        "role": _clean_str(item.get("role"), "role", errors, 300),
        "seniority": _checked_enum(
            item.get("seniority"), SENIORITY_LEVELS, "seniority", errors
        ),
        "employment_type": _checked_enum(
            item.get("employment_type"),
            EMPLOYMENT_TYPES,
            "employment_type",
            errors,
        ),
        "work_mode": _checked_enum(
            item.get("work_mode"), WORK_MODES, "work_mode", errors
        ),
        "location": _validate_location(item.get("location"), errors),
        "education": _validate_education(item.get("education"), errors),
        "experience": _validate_experience(item.get("experience"), errors),
    }

    error_prefix = f"job_id {job_id}: "
    errors = [error_prefix + e for e in errors]

    if errors:
        raise AnalysisValidationError(errors)

    validated["skills"] = _validate_skills(item.get("skills"), [])
    validated["tags"] = _validate_tags(item.get("tags"), [])
    validated["analysis_version"] = ANALYSIS_VERSION
    validated["analyzed_at"] = datetime.now().astimezone()

    return validated


def validate_analysis_payload(payload: any) -> tuple[list[dict], list[dict]]:
    """
    Validate a batch-oriented LLM payload.

    Accepts either:
        {"results": [ ... ]}   (recommended batch contract)
        [ ... ]                (bare list)
        { ...single item... }  (batch of one)

    Returns:
        (valid_results, invalid_results)

        invalid_results is a list of
        {"error": "...", "original": <item>}.
    """
    if isinstance(payload, dict):
        items = payload.get("results", payload)
    else:
        items = payload

    if isinstance(items, dict):
        items = [items]

    if not isinstance(items, list):
        return [], [
            {
                "error": (
                    "Payload must contain a 'results' list "
                    "(a single result object is also accepted)."
                ),
                "original": None,
            }
        ]

    valid: list[dict] = []
    invalid: list[dict] = []

    for index, item in enumerate(items):
        try:
            valid.append(validate_analysis_item(item))
        except AnalysisValidationError as exc:
            invalid.append(
                {
                    "error": "; ".join(exc.errors),
                    "original": item,
                }
            )
        except Exception as exc:  # noqa: BLE001 - explicit surface only
            invalid.append(
                {
                    "error": f"Unexpected validation error: {exc}",
                    "original": item,
                }
            )

    return valid, invalid


def format_analysis_input_for_llm(job: any) -> dict:
    """
    Build the LLM-facing input object for one job.

    Contains only the data the LLM needs. Never exposes database
    internals or credentials.
    """
    return {
        "job_id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "experience": job.experience,
        "salary": job.salary,
        "description": clean_jd_html(job.description),
        "posted_at": (
            job.posted_at.isoformat() if job.posted_at else None
        ),
        "source": job.source,
    }
