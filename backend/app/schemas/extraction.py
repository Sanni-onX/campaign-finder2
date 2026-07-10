"""Pydantic schemas shared by the deterministic extractors and the LLM extractor.

CampaignExtraction is the single canonical structure a page is reduced to,
regardless of whether regex or an LLM produced it.
"""
from datetime import date

from pydantic import BaseModel, Field

CAMPAIGN_TYPES = [
    "deposit_bonus",
    "cashback",
    "referral",
    "quest",
    "trading_competition",
    "trading_rewards",
    "staking_rewards",
    "welcome_bonus",
    "signup_bonus",
    "prediction_rewards",
    "airdrop",
    "loyalty_program",
    "seasonal_promotion",
    "points_campaign",
    "nft_campaign",
    "social_campaign",
    "other",
]


class CampaignExtraction(BaseModel):
    """Structured campaign data. Unknown fields MUST be null - never guessed."""

    campaign_name: str | None = None
    campaign_type: str | None = Field(default=None, description=f"One of: {', '.join(CAMPAIGN_TYPES)}")
    platform: str | None = None
    action_required: str | None = None
    deposit_required: bool | None = None
    deposit_min_usd: float | None = None
    reward_text: str | None = None
    reward_value_usd: float | None = None
    reward_currency: str | None = None
    reward_type: str | None = Field(default=None, description="fixed | percentage | points | nft | tiered")
    minimum_trade_usd: float | None = None
    minimum_volume_usd: float | None = None
    kyc_required: bool | None = None
    geo_restrictions: list[str] = Field(default_factory=list)
    start_date: date | None = None
    end_date: date | None = None
    estimated_time_hours: float | None = None
    difficulty: str | None = Field(default=None, description="easy | medium | hard")
    lockup_days: float | None = None
    withdrawal_restrictions: str | None = None
    summary: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    def completeness(self) -> float:
        """Fraction of high-value fields filled. Used by the detector to decide
        whether a deterministic draft is good enough to skip the LLM."""
        important = [
            self.campaign_name,
            self.campaign_type,
            self.reward_text or self.reward_value_usd,
            self.action_required,
            self.end_date,
            self.deposit_required,
        ]
        return sum(1 for f in important if f is not None) / len(important)


class RegexSignals(BaseModel):
    """Everything the regex pass could pull out of a page deterministically."""

    currencies: list[str] = Field(default_factory=list)
    dollar_values: list[float] = Field(default_factory=list)
    percentages: list[float] = Field(default_factory=list)
    dates: list[date] = Field(default_factory=list)
    urls: list[str] = Field(default_factory=list)
    promo_codes: list[str] = Field(default_factory=list)
    min_deposits: list[float] = Field(default_factory=list)
    reward_amounts: list[float] = Field(default_factory=list)
    time_periods_days: list[float] = Field(default_factory=list)

    def has_monetary_signal(self) -> bool:
        return bool(self.dollar_values or self.percentages or self.reward_amounts or self.min_deposits)
