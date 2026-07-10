"""OpenAI provider (first fallback). JSON mode + Pydantic validation."""
import json

from pydantic import ValidationError

from app.config import get_settings
from app.schemas.extraction import CampaignExtraction
from app.services.llm.base import LLMProvider, LLMUsageInfo, ProviderError
from app.services.llm.prompts import SYSTEM_PROMPT, build_user_message, json_schema

try:
    import openai
except ImportError:
    openai = None


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, base_url: str | None = None, api_key: str | None = None, model: str | None = None):
        self.settings = get_settings()
        self.base_url = base_url
        self.api_key = api_key if api_key is not None else self.settings.openai_api_key
        self.model = model or self.settings.openai_model
        self._client = None

    def is_configured(self) -> bool:
        return openai is not None and bool(self.api_key or self.base_url)

    @property
    def client(self):
        if self._client is None:
            kwargs: dict = {"api_key": self.api_key or "unused"}
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._client = openai.OpenAI(**kwargs)
        return self._client

    def extract(self, page_text: str, context: dict) -> tuple[CampaignExtraction, LLMUsageInfo]:
        system = (
            SYSTEM_PROMPT
            + "\n\nReturn ONLY a JSON object matching this schema:\n"
            + json.dumps(json_schema())
        )
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": build_user_message(page_text, context)},
                ],
                response_format={"type": "json_object"},
            )
        except Exception as e:  # openai has many exception types; all are terminal here
            raise ProviderError(f"openai error: {e}") from e

        raw = response.choices[0].message.content or ""
        try:
            extraction = CampaignExtraction.model_validate_json(raw)
        except ValidationError as e:
            raise ProviderError(f"openai returned invalid schema: {e}") from e

        usage = LLMUsageInfo(
            provider=self.name,
            model=self.model,
            input_tokens=getattr(response.usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(response.usage, "completion_tokens", 0) or 0,
        )
        return extraction, usage
