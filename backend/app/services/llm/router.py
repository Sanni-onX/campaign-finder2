"""Provider router: budget enforcement + automatic fallback.

Order comes from LLM_PROVIDER_ORDER. A provider is skipped when unconfigured;
the chain falls through on ProviderError. Every call (success or failure) is
recorded in llm_usage and counted against the Redis daily budget.
"""
from datetime import date

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import get_logger
from app.core.metrics import LLM_CALLS, LLM_COST
from app.core.redis import LLM_SPEND_KEY, get_redis
from app.models import LLMUsage
from app.schemas.extraction import CampaignExtraction
from app.services.llm.anthropic_provider import AnthropicProvider
from app.services.llm.base import LLMProvider, LLMUsageInfo, ProviderError
from app.services.llm.google_provider import GoogleProvider
from app.services.llm.local_provider import LocalProvider
from app.services.llm.openai_provider import OpenAIProvider

log = get_logger(__name__)

PROVIDERS: dict[str, type[LLMProvider]] = {
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "google": GoogleProvider,
    "local": LocalProvider,
}


class BudgetExceededError(Exception):
    pass


class AllProvidersFailedError(Exception):
    pass


def _spend_key() -> str:
    return LLM_SPEND_KEY.format(date.today().isoformat())


def daily_spend_usd() -> float:
    value = get_redis().get(_spend_key())
    return float(value) if value else 0.0


def _record_spend(cost: float) -> None:
    r = get_redis()
    key = _spend_key()
    r.incrbyfloat(key, cost)
    r.expire(key, 3 * 86400)


def _record_usage(session: Session | None, usage: LLMUsageInfo, page_id: int | None, success: bool) -> None:
    cost = usage.cost_usd()
    LLM_COST.labels(provider=usage.provider).inc(cost)
    _record_spend(cost)
    if session is not None:
        session.add(
            LLMUsage(
                provider=usage.provider,
                model=usage.model,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cost_usd=cost,
                page_id=page_id,
                success=success,
            )
        )


def extract_with_fallback(
    page_text: str,
    context: dict,
    session: Session | None = None,
    page_id: int | None = None,
) -> tuple[CampaignExtraction, str]:
    """Try providers in configured order. Returns (extraction, provider_name).

    Raises BudgetExceededError before spending anything over budget, or
    AllProvidersFailedError when the whole chain fails.
    """
    settings = get_settings()
    if daily_spend_usd() >= settings.llm_daily_budget_usd:
        LLM_CALLS.labels(provider="none", outcome="budget_exceeded").inc()
        raise BudgetExceededError(
            f"daily LLM budget ${settings.llm_daily_budget_usd:.2f} exhausted"
        )

    errors: list[str] = []
    for name in settings.provider_order:
        provider_cls = PROVIDERS.get(name)
        if provider_cls is None:
            continue
        provider = provider_cls()
        if not provider.is_configured():
            continue
        try:
            extraction, usage = provider.extract(page_text, context)
        except ProviderError as e:
            log.warning("llm_provider_failed", provider=name, error=str(e))
            LLM_CALLS.labels(provider=name, outcome="error").inc()
            errors.append(f"{name}: {e}")
            continue

        LLM_CALLS.labels(provider=name, outcome="success").inc()
        _record_usage(session, usage, page_id, success=True)
        return extraction, name

    raise AllProvidersFailedError("; ".join(errors) or "no provider configured")
