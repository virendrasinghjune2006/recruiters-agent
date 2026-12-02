import os


def _integer(name: str, default: int) -> int:
    try:
        return max(int(os.getenv(name, str(default))), 1)
    except ValueError:
        return default


class PipelineConfig:
    """JD pipeline settings, isolated from the app's shared config surface."""

    PROVIDER = os.getenv("JD_LLM_PROVIDER", "groq").lower()
    FAILOVER_PROVIDER = os.getenv("JD_LLM_FAILOVER_PROVIDER", "").lower() or None
    EXTRACT_MODEL = os.getenv("JD_LLM_EXTRACT_MODEL", "openai/gpt-oss-20b")
    FALLBACK_MODEL = os.getenv("JD_LLM_FALLBACK_MODEL", "openai/gpt-oss-120b")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("JD_GEMINI_MODEL", "gemini-2.0-flash")
    MAX_JD_TOKENS = _integer("JD_MAX_INPUT_TOKENS", 3000)
    MAX_BATCH_TOKENS = _integer("JD_MAX_BATCH_TOKENS", 4000)
    MAX_BATCH_JOBS = _integer("JD_MAX_BATCH_JOBS", 3)
    RPM = _integer("JD_LLM_RPM", 30)
    RPD = _integer("JD_LLM_RPD", 1000)
    TPM = _integer("JD_LLM_TPM", 7000)
    TPD = _integer("JD_LLM_TPD", 200000)
    MAX_RETRIES = _integer("JD_LLM_MAX_RETRIES", 5)
    LLM_TIMEOUT = _integer("JD_LLM_TIMEOUT", 120)  # seconds per LLM call
    HTML_DIR = os.getenv("JD_HTML_DIR", "")
    PARSER_DIR = os.getenv("JD_PARSER_CONFIG_DIR", "")
    CHROME_CDP = os.getenv("CHROME_CDP", "http://127.0.0.1:9222")