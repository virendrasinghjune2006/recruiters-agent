"""
Groq provider — the ONLY file that talks to Groq.

Called exclusively by the Job Intelligence agent (job_intelligence).
Scraper code, service.py, intelligence.py, app.py and the MCP layer
never import this module.
"""

from shared.config import Config

from ..support.pipeline_config import PipelineConfig


class GroqProviderError(RuntimeError):
    """
    Raised for configuration and Groq API failures. Analyzer errors
    (networking, auth, rate limits, empty responses) surface here so
    the analyzer can record batch failures and honor retry limits.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: str | None = None,
        response=None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.response = response


class GroqProvider:
    """
    Submits one batch analysis prompt to Groq and returns the raw
    model response text. Model/API details are deliberately hidden
    from the rest of the application.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
    ):
        """api_key/model injection exists for structural tests only."""
        self.api_key = api_key or Config.GROQ_API_KEY
        self.model = model or Config.GROQ_MODEL

    # ------------------------------------------------------------------
    # Single batch call
    # ------------------------------------------------------------------
    def analyze_batch(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """
        Run one chat completion over the analysis batch.

        Returns the raw assistant content string. Never parses or
        validates the JSON here — that is the analyzer's job.
        """
        return self._complete(system_prompt, user_prompt, json_mode=False)

    def analyze_json_batch(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Request a JSON-object response for the resumable JD pipeline."""
        return self._complete(system_prompt, user_prompt, json_mode=True)

    def _complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool,
    ) -> str:
        if not self.api_key:
            raise GroqProviderError(
                "GROQ_API_KEY is not configured. The JD Analyzer agent "
                "cannot run without it (see .env / config.py)."
            )

        # Import inside the call so packages that never use the
        # analyzer do not require the SDK.
        try:
            from groq import Groq, GroqError
        except ImportError as exc:  # pragma: no cover
            raise GroqProviderError(
                f"The 'groq' SDK is not installed: {exc}"
            ) from exc

        try:
            client = Groq(
                api_key=self.api_key,
                timeout=float(PipelineConfig.LLM_TIMEOUT),
                max_retries=2,
            )

            options = {}
            if json_mode:
                options["response_format"] = {"type": "json_object"}

            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_completion_tokens=8192,
                **options,
            )

        except GroqError as exc:
            response_obj = getattr(exc, "response", None)
            headers = getattr(response_obj, "headers", {}) or {}
            raise GroqProviderError(
                f"Groq API error ({self.model}): {exc}",
                status_code=getattr(exc, "status_code", None),
                retry_after=headers.get("retry-after"),
                response=response_obj,
            ) from exc

        content = None
        if response.choices:
            content = response.choices[0].message.content

        if not content or not content.strip():
            raise GroqProviderError(
                "Groq returned an empty response."
            )

        return content
