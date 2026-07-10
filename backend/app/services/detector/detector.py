"""Campaign detector: the routing brain that keeps LLM costs near zero.

Decision ladder (cheapest exit first):
    1. rule confidence < discard threshold          -> DISCARD (no AI, ever)
    2. no monetary/reward regex signal at all       -> DISCARD unless rules are very confident
    3. rules very confident AND regex draft complete -> DETERMINISTIC (no AI)
    4. rules >= llm threshold                        -> LLM (worth the spend)
    5. in between                                    -> LLM only if regex found money signals,
                                                       else DISCARD
"""
from dataclasses import dataclass
from enum import Enum

from app.config import get_settings
from app.core.metrics import RULE_ENGINE_DECISIONS
from app.schemas.extraction import CampaignExtraction, RegexSignals
from app.services.rules.engine import RuleResult

DRAFT_COMPLETENESS_REQUIRED = 0.66  # 4 of 6 key fields


class Decision(str, Enum):
    DISCARD = "discard"
    DETERMINISTIC = "deterministic"
    LLM = "llm"


@dataclass
class DetectionResult:
    decision: Decision
    rule_confidence: float
    draft: CampaignExtraction | None = None
    reason: str = ""


def detect(
    rule_result: RuleResult,
    signals: RegexSignals,
    draft: CampaignExtraction,
) -> DetectionResult:
    settings = get_settings()
    conf = rule_result.confidence

    def done(decision: Decision, reason: str, use_draft: bool = False) -> DetectionResult:
        RULE_ENGINE_DECISIONS.labels(decision=decision.value).inc()
        return DetectionResult(
            decision=decision,
            rule_confidence=conf,
            draft=draft if use_draft else None,
            reason=reason,
        )

    # 1. clearly not a campaign page
    if conf < settings.rules_discard_below:
        return done(Decision.DISCARD, f"rule confidence {conf:.2f} below discard threshold")

    # 2. campaign words but zero concrete value anywhere -> marketing fluff
    if not signals.has_monetary_signal() and conf < settings.rules_deterministic_threshold:
        return done(Decision.DISCARD, "no monetary signal and rules not confident enough")

    # 3. deterministic path: strong rules + complete draft = skip the LLM
    if (
        conf >= settings.rules_deterministic_threshold
        and draft.completeness() >= DRAFT_COMPLETENESS_REQUIRED
    ):
        draft.confidence = round(min(conf, 0.85), 3)  # deterministic caps at 0.85
        return done(Decision.DETERMINISTIC, "high rule confidence + complete regex draft", use_draft=True)

    # 4. confident enough that LLM spend is justified
    if conf >= settings.rules_llm_threshold:
        return done(Decision.LLM, f"rule confidence {conf:.2f} above LLM threshold", use_draft=True)

    # 5. uncertain band: only escalate when there's real money on the page
    if signals.has_monetary_signal():
        return done(Decision.LLM, "uncertain rules but concrete monetary signals", use_draft=True)

    return done(Decision.DISCARD, "uncertain band without monetary signals")
