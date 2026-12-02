"""
JD Analyzer response contract.

The exact intelligence contract is defined by the Job Intelligence package
under `Backend/job_intelligence/`.
authoritative for validation; this module only defines the model-facing
response envelope and tolerant JSON extraction for provider output.
Raw model responses are never trusted or persisted here — analyzer.py
runs everything through validate_analysis_payload() next.
"""

# Expected response envelope (batch-oriented). Every result must carry
# the job_id it came from — results are mapped by job_id, never by
# array ordering.
RESPONSE_CONTRACT = (
    'Respond with a single JSON object of the exact shape:\n'
    '{\n'
    '  "results": [\n'
    '    {\n'
    '      "job_id": <integer>,\n'
    '      "category": "one of the allowed categories",\n'
    '      "role": "string or null",\n'
    '      "seniority": "one of the allowed seniority levels or null",\n'
    '      "employment_type": "one of the allowed employment types or null",\n'
    '      "work_mode": "one of the allowed work modes or null",\n'
    '      "location": {"city": str|null, "state": str|null, "country": str|null},\n'
    '      "education": {"level": str|null, "degree": str|null, "field": str|null,\n'
    '                    "requirement": "required"|"preferred"|"flexible"|null},\n'
    '      "experience": {"min_years": int|null, "max_years": int|null,\n'
    '                     "requirement": "required"|"preferred"|"flexible"|null,\n'
    '                     "raw_text": str|null},\n'
    '      "skills": [{"name": str, "category": "one of the allowed skill categories"|null}],\n'
    '      "tags": [str]\n'
    '    }\n'
    '  ]\n'
    '}\n'
    'Include one result for EVERY job in the input batch, each carrying\n'
    'its exact job_id. Output raw JSON only - no markdown fences, no\n'
    'commentary.'
)


class AnalyzerResponseError(ValueError):
    """
    Raised when the model response cannot be parsed into the expected
    {"results": [...]} envelope.
    """


def parse_model_results(raw: str) -> dict:
    """
    Parse the raw model response into {"results": [...]}.

    Tolerates stray markdown code fences and leading/trailing prose by
    extracting the outermost JSON object. Performs NO field
    validation — that belongs to validate_analysis_payload().
    """
    if isinstance(raw, dict):
        payload = raw
    else:
        text = (raw or "").strip()

        # Strip a single ```json / ``` fence if present.
        if text.startswith("```") and "```" in text[3:]:
            text = text[3:].split("```", 1)[0].strip()

        if not text.startswith("{"):
            start = text.find("{")
            end = text.rfind("}")
            if start == -1 or end <= start:
                raise AnalyzerResponseError(
                    "No JSON object found in model response."
                )
            text = text[start : end + 1]

        import json

        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise AnalyzerResponseError(
                f"Model response is not valid JSON: {exc}"
            ) from exc

    if not isinstance(payload, dict) or not isinstance(
        payload.get("results"), list
    ):
        raise AnalyzerResponseError(
            'Model response must be an object with a "results" list.'
        )

    return payload
