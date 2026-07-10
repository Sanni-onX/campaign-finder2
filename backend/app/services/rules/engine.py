"""Deterministic rule engine. Runs before any AI.

Produces a RuleResult with a 0..1 confidence that the page describes a
promotional campaign, plus the matched keywords (useful for debugging and for
the LLM prompt as hints).
"""
import re
from dataclasses import dataclass, field

from app.services.crawler.url_utils import is_interesting_path
from app.services.rules.keywords import (
    NEGATIVE_KEYWORDS,
    NORMALIZATION_CEILING,
    POSITIVE_KEYWORDS,
    TITLE_BONUS,
    URL_PATH_BONUS,
)

# Pre-compile one pattern per keyword at import time
_POSITIVE_PATTERNS = {
    kw: re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE) for kw in POSITIVE_KEYWORDS
}
_NEGATIVE_PATTERNS = {
    kw: re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE) for kw in NEGATIVE_KEYWORDS
}

# Each keyword counts at most this many times (spam pages repeat "bonus" 200x)
MAX_HITS_PER_KEYWORD = 3

STRONG_TITLE_WORDS = ("bonus", "cashback", "airdrop", "promotion", "reward",
                      "competition", "giveaway", "quest", "earn")


@dataclass
class RuleResult:
    raw_score: int
    confidence: float                       # 0..1
    matched_positive: dict[str, int] = field(default_factory=dict)
    matched_negative: dict[str, int] = field(default_factory=dict)
    url_bonus_applied: bool = False
    title_bonus_applied: bool = False


def score_page(text: str, url: str = "", title: str | None = None) -> RuleResult:
    result = RuleResult(raw_score=0, confidence=0.0)
    if not text or len(text) < 40:
        return result

    score = 0
    for kw, weight in POSITIVE_KEYWORDS.items():
        hits = min(len(_POSITIVE_PATTERNS[kw].findall(text)), MAX_HITS_PER_KEYWORD)
        if hits:
            result.matched_positive[kw] = hits
            score += weight * hits

    for kw, weight in NEGATIVE_KEYWORDS.items():
        hits = min(len(_NEGATIVE_PATTERNS[kw].findall(text)), MAX_HITS_PER_KEYWORD)
        if hits:
            result.matched_negative[kw] = hits
            score += weight * hits  # weight is negative

    if url and is_interesting_path(url):
        score += URL_PATH_BONUS
        result.url_bonus_applied = True

    if title and any(w in title.lower() for w in STRONG_TITLE_WORDS):
        score += TITLE_BONUS
        result.title_bonus_applied = True

    result.raw_score = score
    result.confidence = max(0.0, min(1.0, score / NORMALIZATION_CEILING))
    return result
