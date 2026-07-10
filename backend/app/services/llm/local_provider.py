"""Local model provider (last-resort fallback, zero marginal cost).

Any OpenAI-compatible endpoint works: Ollama (/v1), vLLM, LM Studio, llama.cpp
server. Reuses the OpenAI provider with a custom base_url.
"""
from app.config import get_settings
from app.services.llm.openai_provider import OpenAIProvider


class LocalProvider(OpenAIProvider):
    name = "local"

    def __init__(self) -> None:
        settings = get_settings()
        super().__init__(
            base_url=settings.local_llm_base_url or None,
            api_key="local",
            model=settings.local_llm_model or "llama3.1:8b",
        )

    def is_configured(self) -> bool:
        return bool(get_settings().local_llm_base_url)
