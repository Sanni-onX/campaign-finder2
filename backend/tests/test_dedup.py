"""Dedup key + reward proximity tests (DB-independent parts)."""
from app.schemas.extraction import CampaignExtraction
from app.services.dedup.dedup import _rewards_close, compute_dedup_key


def test_same_campaign_same_key():
    a = CampaignExtraction(campaign_name="Summer Bonus", campaign_type="deposit_bonus",
                           reward_value_usd=50.0, reward_type="fixed", reward_text="50 USDT",
                           deposit_min_usd=100.0)
    b = CampaignExtraction(campaign_name="SUMMER bonus!!", campaign_type="deposit_bonus",
                           reward_value_usd=50.0, reward_type="fixed", reward_text="50 usdt",
                           deposit_min_usd=100.0)
    assert compute_dedup_key("binance.com", a) == compute_dedup_key("binance.com", b)


def test_different_platform_different_key():
    ex = CampaignExtraction(campaign_type="deposit_bonus", reward_value_usd=50.0)
    assert compute_dedup_key("binance.com", ex) != compute_dedup_key("bybit.com", ex)


def test_different_reward_different_key():
    a = CampaignExtraction(campaign_type="deposit_bonus", reward_value_usd=50.0)
    b = CampaignExtraction(campaign_type="deposit_bonus", reward_value_usd=100.0)
    assert compute_dedup_key("binance.com", a) != compute_dedup_key("binance.com", b)


def test_rewards_close():
    assert _rewards_close(100.0, 110.0)      # within 15%
    assert not _rewards_close(100.0, 200.0)
    assert _rewards_close(None, None)
    assert not _rewards_close(100.0, None)
    assert _rewards_close(0.0, 0.0)
    assert not _rewards_close(0.0, 10.0)
