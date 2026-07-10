"""API response/request schemas."""
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PlatformOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    domain: str
    name: str
    website_url: str
    industry: str
    country: str | None
    socials: dict
    priority: int
    trust_score: float
    risk_score: float
    popularity: float
    campaign_count: int
    avg_reward_usd: float | None
    campaign_frequency_per_month: float | None
    last_crawled_at: datetime | None


class CampaignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform_id: uuid.UUID
    name: str
    campaign_type: str
    summary: str | None
    url: str
    action_required: str | None
    reward_text: str | None
    reward_value_usd: float | None
    reward_currency: str | None
    reward_type: str | None
    deposit_required: bool | None
    deposit_min_usd: float | None
    minimum_trade_usd: float | None
    minimum_volume_usd: float | None
    kyc_required: bool | None
    geo_restrictions: list
    start_date: date | None
    end_date: date | None
    estimated_time_hours: float | None
    difficulty: str | None
    lockup_days: float | None
    withdrawal_restrictions: str | None
    roi_percent: float | None
    roi_rating: str | None
    estimated_profit_usd: float | None
    risk_score: float | None
    quality_score: float | None
    confidence: float
    extraction_method: str
    status: str
    first_seen_at: datetime
    last_seen_at: datetime


class CampaignDetailOut(CampaignOut):
    platform: PlatformOut


class PaginatedCampaigns(BaseModel):
    items: list[CampaignOut]
    total: int
    page: int
    page_size: int


class FeedbackIn(BaseModel):
    campaign_id: uuid.UUID | None = None
    kind: str = Field(pattern="^(accurate|inaccurate|expired|scam|other)$")
    comment: str | None = None


class StatsOut(BaseModel):
    total_campaigns: int
    active_campaigns: int
    total_platforms: int
    campaigns_by_type: dict[str, int]
    campaigns_by_rating: dict[str, int]
    new_last_7_days: int
    ending_soon_7_days: int
    avg_quality_score: float | None
    llm_cost_last_30_days: float
    pages_crawled_last_24h: int
