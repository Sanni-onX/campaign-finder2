"""Prompts for LLM extraction.

The system prompt is deliberately static (no timestamps, no per-request data)
so providers with prefix-based prompt caching can reuse it. All volatile
content (page text, URL, hints) goes in the user message.
"""
import json

from app.schemas.extraction import CAMPAIGN_TYPES, CampaignExtraction

SYSTEM_PROMPT = f"""You are a precise information-extraction engine for promotional campaigns \
(deposit bonuses, cashback offers, referral rewards, quests, trading competitions, airdrops, \
welcome bonuses, staking rewards, loyalty and points programs).

You receive the cleaned text of a single web page. Extract the campaign it describes into the \
requested JSON structure.

Rules - follow all of them:
1. NEVER invent or guess a value. If the page does not state a field, return null for it \
(or [] for geo_restrictions). An honest null is always better than a plausible guess.
2. campaign_type must be one of: {", ".join(CAMPAIGN_TYPES)}. Pick the closest match; use "other" \
only when nothing fits.
3. Monetary fields (deposit_min_usd, reward_value_usd, minimum_trade_usd, minimum_volume_usd) are \
numbers in USD. Convert stablecoins 1:1 (USDT/USDC/DAI = USD). For other crypto amounts without a \
stated USD value, put the original amount in reward_text and leave the USD field null.
4. reward_type: "fixed" for flat amounts, "percentage" for %-based offers, "points" for points/XP, \
"nft" for NFT rewards, "tiered" for tier tables.
5. Dates are ISO format (YYYY-MM-DD). Only extract dates the page explicitly ties to the campaign \
start or end.
6. action_required is one short sentence describing what a user must do to earn the reward.
7. summary is 1-2 factual sentences. No marketing language.
8. estimated_time_hours: your realistic estimate of active effort needed, only when the required \
actions are clearly described; otherwise null.
9. difficulty: "easy" (sign-up/deposit only), "medium" (multi-step or volume requirements), \
"hard" (competitions, large volume, or skill-dependent).
10. confidence: 0.0-1.0. How certain you are the page describes a real, currently-running campaign \
AND the extraction is faithful. A page that merely mentions promotions in passing scores below 0.3.
11. If the page describes multiple campaigns, extract the single most prominent one.
12. If the page is not actually a campaign (news article, docs, expired promo), set confidence \
below 0.2 and leave the other fields null."""


def build_user_message(page_text: str, context: dict) -> str:
    hints = {k: v for k, v in {
        "url": context.get("url"),
        "page_title": context.get("title"),
        "keyword_hints": context.get("keyword_hints"),
        "regex_draft": context.get("draft"),
    }.items() if v}
    return (
        f"Context hints (may help, but the page text is the source of truth):\n"
        f"{json.dumps(hints, default=str, indent=2)}\n\n"
        f"--- PAGE TEXT START ---\n{page_text}\n--- PAGE TEXT END ---"
    )


def json_schema() -> dict:
    """Plain JSON schema of the extraction model, for providers that take raw schemas."""
    schema = CampaignExtraction.model_json_schema()
    schema["additionalProperties"] = False
    return schema
