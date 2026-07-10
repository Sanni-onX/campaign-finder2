"""Campaign deduplication.

Two layers:
1. Exact: dedup_key = sha256(platform | type | reward signature | deposit).
   Same offer reported twice -> same key -> upsert.
2. Fuzzy: among the platform's active campaigns of the same type, token-set
   title similarity + reward proximity. Catches re-worded announcements of the
   same campaign ("$50 Welcome Bonus!" vs "Get a 50 USD bonus when you join").

An optional semantic layer (embeddings) can be plugged in via
SemanticMatcher; the default implementation is a no-op so the platform runs
without any embedding dependency.
"""
import hashlib
from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Campaign
from app.schemas.extraction import CampaignExtraction

TITLE_SIMILARITY_THRESHOLD = 88.0   # rapidfuzz token_set_ratio, 0-100
REWARD_PROXIMITY = 0.15             # rewards within 15% count as "the same"


def _normalize(text: str | None) -> str:
    return " ".join((text or "").lower().split())


def compute_dedup_key(platform_domain: str, extraction: CampaignExtraction) -> str:
    reward_sig = (
        f"{extraction.reward_value_usd or ''}|{extraction.reward_type or ''}|"
        f"{_normalize(extraction.reward_text)[:60]}"
    )
    raw = "|".join([
        platform_domain.lower(),
        extraction.campaign_type or "other",
        reward_sig,
        f"{extraction.deposit_min_usd or ''}",
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _rewards_close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a == b
    if a == 0 or b == 0:
        return a == b
    return abs(a - b) / max(a, b) <= REWARD_PROXIMITY


@dataclass
class SemanticMatcher:
    """Pluggable semantic-similarity hook. Replace `similar` with an
    embedding-based implementation (e.g. pgvector cosine distance) to enable
    semantic dedup; the default keeps the platform dependency-free."""

    def similar(self, text_a: str, text_b: str) -> bool:  # noqa: ARG002
        return False


def find_duplicate(
    session: Session,
    platform_id,
    platform_domain: str,
    extraction: CampaignExtraction,
    semantic: SemanticMatcher | None = None,
) -> Campaign | None:
    """Return the existing campaign this extraction duplicates, or None."""
    # Layer 1: exact key
    key = compute_dedup_key(platform_domain, extraction)
    existing = session.scalar(select(Campaign).where(Campaign.dedup_key == key))
    if existing is not None:
        return existing

    # Layer 2: fuzzy within (platform, type)
    candidates = session.scalars(
        select(Campaign).where(
            Campaign.platform_id == platform_id,
            Campaign.campaign_type == (extraction.campaign_type or "other"),
            Campaign.status == "active",
        )
    ).all()

    name = _normalize(extraction.campaign_name)
    summary = _normalize(extraction.summary)
    semantic = semantic or SemanticMatcher()

    for candidate in candidates:
        title_sim = fuzz.token_set_ratio(name, _normalize(candidate.name)) if name else 0.0
        if title_sim >= TITLE_SIMILARITY_THRESHOLD and _rewards_close(
            extraction.reward_value_usd, candidate.reward_value_usd
        ):
            return candidate
        # dates + reward identical is a strong match even with a new title
        if (
            extraction.end_date is not None
            and candidate.end_date == extraction.end_date
            and _rewards_close(extraction.reward_value_usd, candidate.reward_value_usd)
            and extraction.reward_value_usd is not None
            and title_sim >= 60.0
        ):
            return candidate
        if summary and candidate.summary and semantic.similar(summary, candidate.summary):
            return candidate

    return None
