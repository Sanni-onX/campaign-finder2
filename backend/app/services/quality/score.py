"""Campaign quality score: 0-100 blend of everything we know.

Weights sum to 1.0. Each factor is normalized to 0..1 before weighting, so
the score stays interpretable when factors are missing (missing factors get
a neutral 0.5).
"""
from datetime import date

from app.schemas.extraction import CampaignExtraction
from app.services.roi.engine import ROIResult

WEIGHTS = {
    "roi": 0.24,
    "platform_trust": 0.16,
    "time_remaining": 0.10,
    "withdrawal_ease": 0.09,
    "kyc": 0.06,
    "restrictions": 0.07,
    "difficulty": 0.08,
    "deposit_size": 0.08,
    "confidence": 0.12,
}

_RATING_VALUE = {"excellent": 1.0, "good": 0.75, "average": 0.45, "poor": 0.10}
_DIFFICULTY_VALUE = {"easy": 1.0, "medium": 0.6, "hard": 0.3}


def _time_remaining_factor(end_date: date | None, today: date | None = None) -> float:
    if end_date is None:
        return 0.6  # open-ended campaigns are fine, slightly less urgent
    today = today or date.today()
    days_left = (end_date - today).days
    if days_left < 0:
        return 0.0
    if days_left <= 2:
        return 0.25  # barely actionable
    if days_left <= 7:
        return 0.6
    if days_left <= 30:
        return 1.0
    return 0.85  # far-out deadlines are slightly less exciting


def _deposit_factor(deposit_min_usd: float | None) -> float:
    if not deposit_min_usd:
        return 1.0
    if deposit_min_usd <= 20:
        return 0.9
    if deposit_min_usd <= 100:
        return 0.7
    if deposit_min_usd <= 500:
        return 0.5
    if deposit_min_usd <= 2000:
        return 0.3
    return 0.15


def compute_quality_score(
    extraction: CampaignExtraction,
    roi: ROIResult,
    platform_trust: float = 0.5,
    today: date | None = None,
) -> float:
    factors = {
        "roi": _RATING_VALUE.get(roi.rating, 0.45),
        "platform_trust": platform_trust,
        "time_remaining": _time_remaining_factor(extraction.end_date, today),
        "withdrawal_ease": 0.3 if extraction.withdrawal_restrictions else 0.9,
        "kyc": 0.5 if extraction.kyc_required else (0.9 if extraction.kyc_required is False else 0.7),
        "restrictions": max(0.2, 1.0 - 0.1 * len(extraction.geo_restrictions)),
        "difficulty": _DIFFICULTY_VALUE.get(extraction.difficulty or "", 0.6),
        "deposit_size": _deposit_factor(extraction.deposit_min_usd),
        "confidence": extraction.confidence,
    }
    score = sum(WEIGHTS[name] * value for name, value in factors.items())
    return round(score * 100.0, 1)
