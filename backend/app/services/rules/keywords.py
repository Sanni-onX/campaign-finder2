"""Keyword weights for the rule engine.

Positive weights push a page toward "this is a campaign page";
negative weights pull it away. Tuned so a genuine promo page with 4-6 strong
keywords lands around 0.6-0.9 after normalization.
"""

POSITIVE_KEYWORDS: dict[str, int] = {
    # strong signals
    "bonus": 6,
    "cashback": 6,
    "deposit bonus": 8,
    "welcome bonus": 8,
    "sign-up bonus": 8,
    "signup bonus": 8,
    "prize pool": 7,
    "airdrop": 6,
    # medium signals
    "deposit": 4,
    "reward": 4,
    "rewards": 4,
    "promotion": 4,
    "promo code": 5,
    "giveaway": 5,
    "campaign": 3,
    "earn": 3,
    "referral": 3,
    "invite": 3,
    "competition": 3,
    "quest": 3,
    "rebate": 3,
    "staking": 3,
    "trading competition": 7,
    "loyalty": 3,
    # weak signals
    "claim": 2,
    "points": 2,
    "leaderboard": 2,
    "tier": 1,
    "eligible": 2,
    "terms and conditions": 1,
    "usdt": 1,
    "usdc": 1,
    "btc": 1,
    "eth": 1,
    "expires": 2,
    "limited time": 3,
    "new users": 3,
    "first deposit": 5,
    "min deposit": 4,
    "minimum deposit": 4,
    "kyc": 2,
    "wager": 2,
    "free spins": 4,
    "free bet": 4,
}

NEGATIVE_KEYWORDS: dict[str, int] = {
    "404": -6,
    "page not found": -8,
    "job opening": -5,
    "we're hiring": -5,
    "careers at": -5,
    "privacy policy": -3,
    "cookie policy": -3,
    "terms of service": -2,
    "press release": -2,
    "annual report": -4,
    "shareholders": -4,
    "documentation": -3,
    "api reference": -5,
    "changelog": -4,
    "out of stock": -4,
    "add to cart": -4,
    "expired promotion": -3,
    "promotion has ended": -5,
    "campaign has ended": -5,
    "no longer available": -4,
}

# Bonus applied when the URL path itself looks promotional
URL_PATH_BONUS = 6
# Bonus applied when the page <title> contains a strong keyword
TITLE_BONUS = 4

# Score normalization ceiling: raw scores at/above this map to confidence 1.0
NORMALIZATION_CEILING = 30
