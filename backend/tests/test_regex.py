"""Regex extraction engine tests."""
from datetime import date

from app.services.extraction.regex_extractor import build_draft, extract_signals

SAMPLE = """
Summer Trading Festival! Deposit $20 to join. Earn 15% cashback on all trades.
Trade $500 in volume to unlock the next tier. Prize pool of 100,000 USDT.
Use code SUMMER25 at checkout. Bonus expires July 31, 2026.
Campaign runs for 30 days. Not available in United States or North Korea.
KYC required for withdrawals above $1,000. Visit https://example.com/promo for details.
Minimum deposit 100 USDT.
"""


def test_dollar_values():
    signals = extract_signals(SAMPLE)
    assert 20.0 in signals.dollar_values
    assert 500.0 in signals.dollar_values


def test_k_m_suffixes():
    signals = extract_signals("Win $5k now, prize pool $2M total")
    assert 5000.0 in signals.dollar_values
    assert 2_000_000.0 in signals.dollar_values


def test_percentages():
    signals = extract_signals(SAMPLE)
    assert 15.0 in signals.percentages


def test_currencies():
    signals = extract_signals(SAMPLE)
    assert "USDT" in signals.currencies


def test_amount_with_currency_code():
    signals = extract_signals(SAMPLE)
    assert 100_000.0 in signals.dollar_values  # "100,000 USDT"


def test_promo_code():
    signals = extract_signals(SAMPLE)
    assert "SUMMER25" in signals.promo_codes


def test_min_deposit():
    signals = extract_signals(SAMPLE)
    assert 100.0 in signals.min_deposits


def test_dates():
    signals = extract_signals(SAMPLE)
    assert date(2026, 7, 31) in signals.dates


def test_time_periods():
    signals = extract_signals(SAMPLE)
    assert 30.0 in signals.time_periods_days


def test_time_period_units():
    signals = extract_signals("valid for 2 weeks and another 3 months")
    assert 14.0 in signals.time_periods_days
    assert 90.0 in signals.time_periods_days


def test_urls():
    signals = extract_signals(SAMPLE)
    assert "https://example.com/promo" in signals.urls


def test_monetary_signal_detection():
    assert extract_signals(SAMPLE).has_monetary_signal()
    assert not extract_signals("just some words about nothing").has_monetary_signal()


def test_draft_campaign_type():
    signals = extract_signals(SAMPLE)
    draft = build_draft(SAMPLE, "Cashback Festival", "https://example.com/promo", signals)
    assert draft.campaign_type == "cashback"


def test_draft_end_date_from_context():
    signals = extract_signals(SAMPLE)
    draft = build_draft(SAMPLE, None, "https://example.com/promo", signals)
    assert draft.end_date == date(2026, 7, 31)


def test_draft_geo_restrictions():
    signals = extract_signals(SAMPLE)
    draft = build_draft(SAMPLE, None, "https://example.com/promo", signals)
    assert any("United States" in g for g in draft.geo_restrictions)


def test_draft_kyc():
    signals = extract_signals(SAMPLE)
    draft = build_draft(SAMPLE, None, "https://example.com/promo", signals)
    assert draft.kyc_required is True


def test_draft_nulls_when_unknown():
    text = "Welcome bonus for new users!"
    signals = extract_signals(text)
    draft = build_draft(text, None, "https://x.com", signals)
    assert draft.deposit_min_usd is None
    assert draft.end_date is None
    assert draft.summary is None


def test_empty_text():
    signals = extract_signals("")
    assert not signals.has_monetary_signal()
    assert signals.dates == []
