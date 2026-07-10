"""Provider interface for LLM extraction."""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.schemas.extraction import CampaignExtraction


@dataclass
class LLMUsageInfo:
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0

    def cost_usd(self) -> float:
        rates = PRICING_PER_MTOK.get(self.model) or PRICING_PER_MTOK.get(self.provider, (1.0, 4.0))
        return (self.input_tokens * rates[0] + self.output_tokens * rates[1]) / 1_000_000


# (input $/MTok, output $/MTok). Keyed by model where known, provider as fallback.
PRICING_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-5": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
    "anthropic": (5.0, 25.0),
    "openai": (2.5, 10.0),
    "google": (1.25, 10.0),
    "local": (0.0, 0.0),
}


class ProviderError(Exception):
    """Raised by a provider when a call fails; the router falls through."""


class LLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def extract(self, page_text: str, context: dict) -> tuple[CampaignExtraction, LLMUsageInfo]:
        """Extract structured campaign data from cleaned page text.

        context carries url/title/rule hints. Implementations must return null
        fields rather than guessing, and raise ProviderError on failure.
        """
