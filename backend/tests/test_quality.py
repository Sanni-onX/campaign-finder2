"""Quality score tests."""
from datetime import date

from app.schemas.extraction import CampaignExtraction
from app.services.quality.score import compute_quality_score
from app.services.roi.engine import ROIResult

TODAY = date(2026, 7, 1)


def roi(rating="good") -> ROIResult:
    return ROIResult(roi_percent=25.0, estimated_profit_usd=20.0, risk_score=0.3, rating=rating)


def test_score_in_range():
    ex = CampaignExtraction(campaign_name="x", confidence=0.9, end_date=date(2026, 7, 20))
    score = compute_quality_score(ex, roi(), platform_trust=0.7, today=TODAY)
    assert 0 <= score <= 100


def test_excellent_beats_poor():
    ex = CampaignExtraction(campaign_name="x", confidence=0.9)
    good = compute_quality_score(ex, roi("excellent"), platform_trust=0.7, today=TODAY)
    bad = compute_quality_score(ex, roi("poor"), platform_trust=0.7, today=TODAY)
    assert good > bad


def test_expired_campaign_time_factor_zero():
    live = CampaignExtraction(campaign_name="x", confidence=0.8, end_date=date(2026, 7, 20))
    dead = CampaignExtraction(campaign_name="x", confidence=0.8, end_date=date(2026, 6, 1))
    assert compute_quality_score(live, roi(), today=TODAY) > compute_quality_score(dead, roi(), today=TODAY)


def test_kyc_penalty():
    no_kyc = CampaignExtraction(campaign_name="x", confidence=0.8, kyc_required=False)
    kyc = CampaignExtraction(campaign_name="x", confidence=0.8, kyc_required=True)
    assert compute_quality_score(no_kyc, roi(), today=TODAY) > compute_quality_score(kyc, roi(), today=TODAY)


def test_geo_restrictions_penalty():
    open_geo = CampaignExtraction(campaign_name="x", confidence=0.8)
    restricted = CampaignExtraction(campaign_name="x", confidence=0.8,
                                    geo_restrictions=["US", "UK", "CN", "RU"])
    assert compute_quality_score(open_geo, roi(), today=TODAY) > compute_quality_score(
        restricted, roi(), today=TODAY)


def test_big_deposit_penalty():
    small = CampaignExtraction(campaign_name="x", confidence=0.8, deposit_min_usd=10)
    huge = CampaignExtraction(campaign_name="x", confidence=0.8, deposit_min_usd=5000)
    assert compute_quality_score(small, roi(), today=TODAY) > compute_quality_score(
        huge, roi(), today=TODAY)


def test_platform_trust_matters():
    ex = CampaignExtraction(campaign_name="x", confidence=0.8)
    trusted = compute_quality_score(ex, roi(), platform_trust=0.9, today=TODAY)
    shady = compute_quality_score(ex, roi(), platform_trust=0.1, today=TODAY)
    assert trusted > shady
