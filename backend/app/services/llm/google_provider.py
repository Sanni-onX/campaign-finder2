"""Google Gemini provider (second fallback)."""
from pydantic import ValidationError

from app.config import get_settings
from app.schemas.extraction import CampaignExtraction
from app.services.llm.base import LLMProvider, LLMUsageInfo, ProviderError
from app.services.llm.prompts import SYSTEM_PROMPT, build_user_message

try:
    from google import genai
except ImportError:
    genai = None


class GoogleProvider(LLMProvider):
    name = "google"

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None

    def is_configured(self) -> bool:
        return genai is not None and bool(self.settings.google_api_key)

    @property
    def client(self):
        if self._client is None:
            self._client = genai.Client(api_key=self.settings.google_api_key)
        return self._client

    def extract(self, page_text: str, context: dict) -> tuple[CampaignExtraction, LLMUsageInfo]:
        try:
            response = self.client.models.generate_content(
                model=self.settings.google_model,
                contents=build_user_message(page_text, context),
                config={
                    "system_instruction": SYSTEM_PROMPT,
                    "response_mime_type": "application/json",
                    "response_schema": CampaignExtraction,
                },
            )
        except Exception as e:
            raise ProviderError(f"google error: {e}") from e

        try:
            extraction = CampaignExtraction.model_validate_json(response.text or "")
        except ValidationError as e:
            raise ProviderError(f"google returned invalid schema: {e}") from e

        meta = getattr(response, "usage_metadata", None)
        usage = LLMUsageInfo(
            provider=self.name,
            model=self.settings.google_model,
            input_tokens=getattr(meta, "prompt_token_count", 0) or 0,
            output_tokens=getattr(meta, "candidates_token_count", 0) or 0,
        )
        return extraction, usage
