"""ROI engine: turns an extraction into economics.

Outputs:
- roi_percent        reward / capital-at-work (deposit or effort proxy)
- estimated_profit   reward minus estimated effort cost
- risk_score         0..1, from lockup, withdrawal restrictions, KYC, platform risk
- rating             excellent / good / average / poor
"""
from dataclasses import dataclass

from app.schemas.extraction import CampaignExtraction

HOURLY_EFFORT_COST_USD = 15.0     # opportunity cost of a user's hour
NO_DEPOSIT_BASELINE_USD = 50.0    # capital proxy for zero-deposit offers (time/attention)

RATING_EXCELLENT = "excellent"
RATING_GOOD = "good"
RATING_AVERAGE = "average"
RATING_POOR = "poor"


@dataclass
class ROIResult:
    roi_percent: float | None
    estimated_profit_usd: float | None
    risk_score: float
    rating: str
    reward_pct_of_deposit: float | None = None


def _estimate_risk(extraction: CampaignExtraction, platform_risk: float = 0.5) -> float:
    risk = platform_risk * 0.5  # platform reputation is half the story
    if extraction.lockup_days:
        risk += min(extraction.lockup_days / 365.0, 0.25)
    if extraction.withdrawal_restrictions:
        risk += 0.10
    if extraction.kyc_required:
        risk += 0.05
    if extraction.deposit_min_usd and extraction.deposit_min_usd > 1000:
        risk += 0.10
    return round(min(risk, 1.0), 3)


def _rate(roi_percent: float | None, risk: float, profit: float | None) -> str:
    if roi_percent is None or profit is None:
        return RATING_AVERAGE
    if profit <= 0:
        return RATING_POOR
    # risk-adjusted ROI
    adjusted = roi_percent * (1.0 - risk)
    if adjusted >= 40 and profit >= 25:
        return RATING_EXCELLENT
    if adjusted >= 20 and profit >= 10:
        return RATING_GOOD
    if adjusted >= 5:
        return RATING_AVERAGE
    return RATING_POOR


def evaluate(extraction: CampaignExtraction, platform_risk: float = 0.5) -> ROIResult:
    reward = extraction.reward_value_usd

    # percentage rewards: value depends on the user's own capital; treat the
    # percentage itself as ROI against deposit when we know the deposit
    if reward is None and extraction.reward_type == "percentage" and extraction.reward_text:
        try:
            pct = float(extraction.reward_text.replace("%", "").strip())
        except ValueError:
            pct = None
        if pct is not None and extraction.deposit_min_usd:
            reward = extraction.deposit_min_usd * pct / 100.0

    risk = _estimate_risk(extraction, platform_risk)

    if reward is None:
        return ROIResult(roi_percent=None, estimated_profit_usd=None, risk_score=risk,
                         rating=RATING_AVERAGE)

    capital = extraction.deposit_min_usd or NO_DEPOSIT_BASELINE_USD
    effort_cost = (extraction.estimated_time_hours or 1.0) * HOURLY_EFFORT_COST_USD

    roi_percent = round(reward / capital * 100.0, 2)
    profit = round(reward - effort_cost, 2)
    reward_pct = round(reward / extraction.deposit_min_usd * 100.0, 2) if extraction.deposit_min_usd else None

    return ROIResult(
        roi_percent=roi_percent,
        estimated_profit_usd=profit,
        risk_score=risk,
        rating=_rate(roi_percent, risk, profit),
        reward_pct_of_deposit=reward_pct,
    )
