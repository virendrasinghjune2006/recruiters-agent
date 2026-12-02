from typing import Protocol

from .groq_provider import GroqProvider
from ..support.pipeline_config import PipelineConfig

class LLMClient(Protocol):
    def complete_json(self, system_prompt: str, user_prompt: str) -> str: ...


class GroqJSONClient:
    def __init__(self, model: str | None = None):
        self.provider = GroqProvider(
            api_key=PipelineConfig.GROQ_API_KEY,
            model=model or PipelineConfig.EXTRACT_MODEL,
        )

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        return self.provider.analyze_json_batch(system_prompt, user_prompt)


class GeminiJSONClient:
    def __init__(self, model: str | None = None):
        self.api_key = PipelineConfig.GEMINI_API_KEY
        self.model = model or PipelineConfig.GEMINI_MODEL

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError("The optional google-genai package is not installed.") from exc

        client = genai.Client(
            api_key=self.api_key,
            http_options={"timeout": PipelineConfig.LLM_TIMEOUT * 1000},
        )
        response = client.models.generate_content(
            model=self.model,
            contents=f"{system_prompt}\n\n{user_prompt}",
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty response.")
        return response.text


def create_client(name: str, *, fallback: bool = False) -> LLMClient:
    normalized = (name or "groq").lower()
    model = PipelineConfig.FALLBACK_MODEL if fallback else PipelineConfig.EXTRACT_MODEL
    if normalized == "groq":
        return GroqJSONClient(model)
    if normalized == "gemini":
        return GeminiJSONClient(PipelineConfig.GEMINI_MODEL)
    raise ValueError(f"Unsupported JD LLM provider: {normalized}")
