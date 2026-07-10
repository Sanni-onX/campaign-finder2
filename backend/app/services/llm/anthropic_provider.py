"""Anthropic provider - the primary extraction engine.

Uses the official SDK with:
- messages.parse() + Pydantic output_format -> schema-validated CampaignExtraction
- a static system prompt marked with cache_control so repeated extraction calls
  share the cached prefix (page text stays in the user message, after the
  cache breakpoint)
- adaptive thinking at low effort: extraction is a simple structured task in a
  high-volume pipeline
"""
from app.config import get_settings
from app.schemas.extraction import CampaignExtraction
from app.services.llm.base import LLMProvider, LLMUsageInfo, ProviderError
from app.services.llm.prompts import SYSTEM_PROMPT, build_user_message

try:
    import anthropic
except ImportError:
    anthropic = None


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None

    def is_configured(self) -> bool:
        return anthropic is not None and bool(self.settings.anthropic_api_key)

    @property
    def client(self):
        if self._client is None:
            self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
        return self._client

    def extract(self, page_text: str, context: dict) -> tuple[CampaignExtraction, LLMUsageInfo]:
        model = self.settings.anthropic_model
        try:
            response = self.client.messages.parse(
                model=model,
                max_tokens=4096,
                thinking={"type": "adaptive"},
                output_config={"effort": "low"},
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": build_user_message(page_text, context)}],
                output_format=CampaignExtraction,
            )
        except anthropic.RateLimitError as e:
            raise ProviderError(f"anthropic rate limited: {e}") from e
        except anthropic.APIStatusError as e:
            raise ProviderError(f"anthropic api error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise ProviderError(f"anthropic connection error: {e}") from e

        if response.stop_reason == "refusal":
            raise ProviderError("anthropic refused the request")
        if response.parsed_output is None:
            raise ProviderError("anthropic returned unparseable output")

        usage = LLMUsageInfo(
            provider=self.name,
            model=model,
            input_tokens=response.usage.input_tokens
            + (response.usage.cache_creation_input_tokens or 0)
            + (response.usage.cache_read_input_tokens or 0),
            output_tokens=response.usage.output_tokens,
        )
        return response.parsed_output, usage
