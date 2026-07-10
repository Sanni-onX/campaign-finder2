"""ROI engine tests."""
from app.schemas.extraction import CampaignExtraction
from app.services.roi.engine import (
    RATING_EXCELLENT,
    RATING_POOR,
    evaluate,
)


def make(**kwargs) -> CampaignExtraction:
    return CampaignExtraction(**kwargs)


def test_simple_deposit_bonus():
    # $50 reward on $100 deposit, 1h effort -> roi 50%, profit $35
    ex = make(reward_value_usd=50, deposit_min_usd=100, estimated_time_hours=1)
    result = evaluate(ex, platform_risk=0.2)
    assert result.roi_percent == 50.0
    assert result.estimated_profit_usd == 35.0
    assert result.rating == RATING_EXCELLENT


def test_no_deposit_uses_baseline():
    ex = make(reward_value_usd=25, estimated_time_hours=0.5)
    result = evaluate(ex, platform_risk=0.2)
    assert result.roi_percent == 50.0  # 25 / 50 baseline
    assert result.estimated_profit_usd == 17.5


def test_effort_heavy_campaign_rated_poor():
    # $10 reward for 5 hours of grinding -> negative profit
    ex = make(reward_value_usd=10, deposit_min_usd=100, estimated_time_hours=5)
    result = evaluate(ex)
    assert result.estimated_profit_usd < 0
    assert result.rating == RATING_POOR


def test_unknown_reward_neutral():
    ex = make(campaign_name="mystery")
    result = evaluate(ex)
    assert result.roi_percent is None
    assert result.rating == "average"


def test_percentage_reward_with_deposit():
    ex = make(reward_type="percentage", reward_text="20%", deposit_min_usd=500,
              estimated_time_hours=1)
    result = evaluate(ex, platform_risk=0.2)
    assert result.roi_percent == 20.0  # 100/500


def test_risk_factors_accumulate():
    safe = evaluate(make(reward_value_usd=100, deposit_min_usd=100), platform_risk=0.2)
    risky = evaluate(
        make(reward_value_usd=100, deposit_min_usd=100, lockup_days=180,
             withdrawal_restrictions="30x wagering", kyc_required=True),
        platform_risk=0.8,
    )
    assert risky.risk_score > safe.risk_score
    assert risky.risk_score <= 1.0


def test_risk_lowers_rating():
    low_risk = evaluate(make(reward_value_usd=30, deposit_min_usd=100, estimated_time_hours=0.5),
                        platform_risk=0.1)
    high_risk = evaluate(make(reward_value_usd=30, deposit_min_usd=100, estimated_time_hours=0.5,
                              lockup_days=365, withdrawal_restrictions="locked"),
                         platform_risk=0.9)
    order = ["poor", "average", "good", "excellent"]
    assert order.index(high_risk.rating) <= order.index(low_risk.rating)
