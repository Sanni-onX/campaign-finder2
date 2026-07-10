"""Deterministic regex extraction. Runs on every candidate page before AI.

Pulls out: currencies, dollar/crypto values, percentages, dates, URLs,
promo codes, minimum deposits, reward amounts, time periods.

Also builds a draft CampaignExtraction when the signals are strong enough -
the detector uses draft completeness to decide whether the LLM is needed.
"""
import re
from datetime import date

from dateutil import parser as dateparser

from app.schemas.extraction import CampaignExtraction, RegexSignals

CURRENCY_CODES = (
    "USD|EUR|GBP|USDT|USDC|BTC|ETH|BNB|SOL|XRP|ADA|DOGE|TRX|DAI|BUSD|MATIC|AVAX|DOT|LTC"
)
_NUM = r"\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?"

RE_SYMBOL_AMOUNT = re.compile(rf"[$€£]\s?({_NUM})\s?([kKmM])?")
RE_AMOUNT_CODE = re.compile(rf"\b({_NUM})\s?([kKmM])?\s(?:in\s)?({CURRENCY_CODES})\b")
RE_PERCENT = re.compile(rf"\b({_NUM})\s?%")
RE_CURRENCY_MENTION = re.compile(rf"\b({CURRENCY_CODES})\b")
RE_URL = re.compile(r"https?://[^\s\"'<>)\]]+")
RE_PROMO_CODE = re.compile(
    r"(?:promo\s*code|bonus\s*code|coupon(?:\s*code)?|use\s+code|with\s+code|code)\s*[:\-]?\s*"
    r"([A-Z0-9]{4,20})\b"
)
RE_MIN_DEPOSIT = re.compile(
    rf"(?:min(?:imum)?\s+deposit(?:\s+of)?|deposit\s+(?:at\s+least\s+)?)"
    rf"[$€£]?\s?({_NUM})\s?([kKmM])?\s?({CURRENCY_CODES})?",
    re.IGNORECASE,
)
RE_REWARD = re.compile(
    rf"(?:earn|win|get|receive|claim|up\s+to|worth|share\s+of|prize\s+pool\s+of)\s+"
    rf"[$€£]?\s?({_NUM})\s?([kKmM])?\s?({CURRENCY_CODES})?",
    re.IGNORECASE,
)
RE_TIME_PERIOD = re.compile(rf"\b({_NUM})\s?(day|days|week|weeks|month|months|hour|hours)\b", re.IGNORECASE)
RE_DATE_TEXTUAL = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+\d{1,2}"
    r"(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b",
    re.IGNORECASE,
)
RE_DATE_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
RE_DATE_SLASH = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")
RE_END_DATE_CONTEXT = re.compile(
    r"(?:ends?|expires?|until|through|closes?|deadline|valid\s+(?:until|through))\s*[:\-]?\s*"
    r"([^\n.;]{4,40})",
    re.IGNORECASE,
)
RE_KYC = re.compile(r"\bKYC\b|identity\s+verification|verify\s+your\s+identity", re.IGNORECASE)
RE_GEO = re.compile(
    r"not\s+available\s+(?:in|to)\s+([^\n.;]{3,80})|excluded\s+(?:regions?|countries)\s*[:\-]?\s*([^\n.;]{3,80})"
    r"|residents\s+of\s+([^\n.;]{3,60})\s+are\s+not\s+eligible",
    re.IGNORECASE,
)

_MULTIPLIER = {"k": 1_000, "m": 1_000_000}


def _to_number(num_str: str, suffix: str | None) -> float:
    value = float(num_str.replace(",", ""))
    if suffix:
        value *= _MULTIPLIER.get(suffix.lower(), 1)
    return value


def _parse_dates(text: str) -> list[date]:
    found: list[date] = []
    candidates = (
        RE_DATE_ISO.findall(text)
        + RE_DATE_TEXTUAL.findall(text)
        + RE_DATE_SLASH.findall(text)
    )
    for cand in candidates[:20]:
        try:
            parsed = dateparser.parse(cand, fuzzy=False, default=None)
        except (ValueError, OverflowError, TypeError):
            continue
        if parsed and 2020 <= parsed.year <= 2035:
            d = parsed.date()
            if d not in found:
                found.append(d)
    return found


def extract_signals(text: str) -> RegexSignals:
    signals = RegexSignals()
    if not text:
        return signals

    signals.currencies = sorted(set(RE_CURRENCY_MENTION.findall(text)))[:15]

    for num, suffix in RE_SYMBOL_AMOUNT.findall(text)[:40]:
        signals.dollar_values.append(_to_number(num, suffix))
    for num, suffix, _code in RE_AMOUNT_CODE.findall(text)[:40]:
        signals.dollar_values.append(_to_number(num, suffix))

    signals.percentages = [float(p.replace(",", "")) for p in RE_PERCENT.findall(text)[:20]
                           if float(p.replace(",", "")) <= 1000]
    signals.dates = _parse_dates(text)
    signals.urls = list(dict.fromkeys(RE_URL.findall(text)))[:30]
    signals.promo_codes = list(dict.fromkeys(RE_PROMO_CODE.findall(text)))[:10]

    for num, suffix, _code in RE_MIN_DEPOSIT.findall(text)[:10]:
        if num:
            signals.min_deposits.append(_to_number(num, suffix))
    for num, suffix, _code in RE_REWARD.findall(text)[:20]:
        if num:
            signals.reward_amounts.append(_to_number(num, suffix))

    for num, unit in RE_TIME_PERIOD.findall(text)[:10]:
        days = _to_number(num, None)
        unit = unit.lower()
        if unit.startswith("week"):
            days *= 7
        elif unit.startswith("month"):
            days *= 30
        elif unit.startswith("hour"):
            days /= 24
        signals.time_periods_days.append(round(days, 2))

    return signals


def _guess_campaign_type(text: str) -> str | None:
    lower = text.lower()
    checks = [
        ("trading competition", "trading_competition"),
        ("trading_competition", "trading_competition"),
        ("deposit bonus", "deposit_bonus"),
        ("first deposit", "deposit_bonus"),
        ("welcome bonus", "welcome_bonus"),
        ("sign-up bonus", "signup_bonus"),
        ("signup bonus", "signup_bonus"),
        ("cashback", "cashback"),
        ("rebate", "cashback"),
        ("referral", "referral"),
        ("invite friends", "referral"),
        ("airdrop", "airdrop"),
        ("staking reward", "staking_rewards"),
        ("staking", "staking_rewards"),
        ("quest", "quest"),
        ("loyalty", "loyalty_program"),
        ("points program", "points_campaign"),
        ("nft", "nft_campaign"),
        ("prediction", "prediction_rewards"),
    ]
    for phrase, slug in checks:
        if phrase in lower:
            return slug
    return None


def _find_end_date(text: str, known_dates: list[date]) -> date | None:
    for match in RE_END_DATE_CONTEXT.finditer(text):
        try:
            parsed = dateparser.parse(match.group(1), fuzzy=True)
        except (ValueError, OverflowError, TypeError):
            continue
        if parsed and 2020 <= parsed.year <= 2035:
            return parsed.date()
    # fallback: latest date on the page is usually the deadline
    return max(known_dates) if known_dates else None


def build_draft(text: str, title: str | None, url: str, signals: RegexSignals) -> CampaignExtraction:
    """Best-effort deterministic draft. Null where the regex layer can't know."""
    campaign_type = _guess_campaign_type((title or "") + "\n" + text[:5000])

    reward_value = max(signals.reward_amounts) if signals.reward_amounts else None
    if reward_value is None and signals.dollar_values:
        reward_value = max(signals.dollar_values)

    reward_type = None
    reward_text = None
    if signals.percentages and not signals.reward_amounts:
        reward_type = "percentage"
        reward_text = f"{max(signals.percentages)}%"
    elif reward_value is not None:
        reward_type = "fixed"
        currency = signals.currencies[0] if signals.currencies else "USD"
        reward_text = f"{reward_value:g} {currency}"

    min_deposit = min(signals.min_deposits) if signals.min_deposits else None
    geo: list[str] = []
    for match in RE_GEO.finditer(text):
        region = next((g for g in match.groups() if g), None)
        if region:
            geo.append(region.strip()[:80])

    return CampaignExtraction(
        campaign_name=(title or "").strip()[:200] or None,
        campaign_type=campaign_type,
        deposit_required=bool(signals.min_deposits) or None,
        deposit_min_usd=min_deposit,
        reward_text=reward_text,
        reward_value_usd=reward_value if reward_type == "fixed" else None,
        reward_currency=signals.currencies[0] if signals.currencies else None,
        reward_type=reward_type,
        kyc_required=bool(RE_KYC.search(text)) or None,
        geo_restrictions=geo[:10],
        end_date=_find_end_date(text, signals.dates),
        start_date=min(signals.dates) if len(signals.dates) >= 2 else None,
        summary=None,  # only the LLM writes summaries
    )
