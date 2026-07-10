"""Rule engine tests: keyword scoring, bonuses, normalization."""
from app.services.rules.engine import score_page

PROMO_TEXT = """
Deposit Bonus Extravaganza! Deposit $100 or more and get a 50 USDT bonus.
New users earn cashback on every trade. This limited time promotion expires
July 31. Claim your reward now. Minimum deposit: 100 USDT. KYC required.
"""

NEWS_TEXT = """
The quarterly earnings report shows revenue growth across all segments.
Shareholders approved the annual report at the meeting. The press release
contains forward-looking statements about market conditions.
"""

DOCS_TEXT = """
API reference for the trading endpoint. See the documentation and changelog
for version history. Authentication requires an API key.
"""


def test_promo_page_scores_high():
    result = score_page(PROMO_TEXT, url="https://example.com/promotions/summer")
    assert result.confidence > 0.6
    assert "bonus" in result.matched_positive
    assert "cashback" in result.matched_positive
    assert result.url_bonus_applied


def test_news_page_scores_low():
    result = score_page(NEWS_TEXT, url="https://example.com/investors/q3")
    assert result.confidence < 0.2


def test_docs_page_scores_low():
    result = score_page(DOCS_TEXT, url="https://example.com/docs/api")
    assert result.confidence < 0.2
    assert "api reference" in result.matched_negative


def test_negative_keywords_reduce_score():
    with_ended = PROMO_TEXT + "\nNote: this promotion has ended."
    base = score_page(PROMO_TEXT).raw_score
    ended = score_page(with_ended).raw_score
    assert ended < base


def test_keyword_repetition_is_capped():
    spam = "bonus " * 500
    result = score_page(spam)
    # 3 capped hits * weight 6 = 18 raw, not 3000
    assert result.raw_score <= 20


def test_title_bonus():
    plain = score_page(PROMO_TEXT)
    titled = score_page(PROMO_TEXT, title="Huge Airdrop Campaign")
    assert titled.raw_score == plain.raw_score + 4
    assert titled.title_bonus_applied


def test_empty_text():
    result = score_page("")
    assert result.confidence == 0.0


def test_confidence_bounded():
    huge = " ".join(f"{kw} bonus cashback reward" for kw in ["deposit"] * 50)
    result = score_page(huge, url="https://x.com/promotions")
    assert 0.0 <= result.confidence <= 1.0
