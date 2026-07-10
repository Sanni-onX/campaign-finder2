"""Detector routing tests: the AI-cost gate."""
from app.schemas.extraction import CampaignExtraction, RegexSignals
from app.services.detector.detector import Decision, detect
from app.services.rules.engine import RuleResult


def rules(confidence: float) -> RuleResult:
    return RuleResult(raw_score=int(confidence * 30), confidence=confidence)


def rich_signals() -> RegexSignals:
    return RegexSignals(dollar_values=[50.0], min_deposits=[100.0], reward_amounts=[50.0])


def complete_draft() -> CampaignExtraction:
    from datetime import date

    return CampaignExtraction(
        campaign_name="Summer Bonus",
        campaign_type="deposit_bonus",
        reward_text="50 USDT",
        reward_value_usd=50.0,
        action_required=None,
        end_date=date(2026, 7, 31),
        deposit_required=True,
    )


def test_low_confidence_discarded():
    result = detect(rules(0.1), rich_signals(), complete_draft())
    assert result.decision == Decision.DISCARD


def test_no_money_no_llm():
    result = detect(rules(0.5), RegexSignals(), CampaignExtraction())
    assert result.decision == Decision.DISCARD


def test_high_confidence_complete_draft_skips_llm():
    result = detect(rules(0.85), rich_signals(), complete_draft())
    assert result.decision == Decision.DETERMINISTIC
    assert result.draft is not None
    assert result.draft.confidence <= 0.85


def test_high_confidence_incomplete_draft_goes_llm():
    incomplete = CampaignExtraction(campaign_name="Something")
    result = detect(rules(0.85), rich_signals(), incomplete)
    assert result.decision == Decision.LLM


def test_medium_confidence_goes_llm():
    result = detect(rules(0.5), rich_signals(), CampaignExtraction(campaign_name="x"))
    assert result.decision == Decision.LLM


def test_uncertain_with_money_goes_llm():
    result = detect(rules(0.3), rich_signals(), CampaignExtraction())
    assert result.decision == Decision.LLM


def test_uncertain_without_money_discarded():
    result = detect(rules(0.3), RegexSignals(), CampaignExtraction())
    assert result.decision == Decision.DISCARD
