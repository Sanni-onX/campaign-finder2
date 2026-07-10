"""URL normalization, hashing and interest heuristics.

Duplicate avoidance starts here: two URLs that normalize to the same string
are the same page as far as the frontier is concerned.
"""
import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

try:
    import tldextract
except ImportError:
    # Fallback for minimal/offline environments: handles the common multi-part
    # public suffixes; production installs get the full PSL via tldextract.
    tldextract = None

_COMMON_MULTIPART_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au",
    "co.jp", "or.jp", "ne.jp", "com.br", "com.cn", "com.hk", "com.sg",
    "co.in", "co.kr", "com.mx", "com.tr", "co.za", "com.ar",
}

# Query params that never change page content
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "msclkid", "ref", "referrer", "affiliate_id", "aff",
    "mc_cid", "mc_eid", "igshid", "spm",
}

# Paths that historically carry promotional content
INTERESTING_PATH_PATTERNS = re.compile(
    r"/(promo(tion)?s?|bonus(es)?|campaigns?|rewards?|earn|referrals?|invite|"
    r"quests?|trading|events?|news|blog|announcements?|competitions?|offers?|"
    r"airdrops?|missions?|tasks?|points|cashback|deals?)(/|$|\?)",
    re.IGNORECASE,
)

# Never worth crawling
BORING_EXTENSIONS = re.compile(
    r"\.(jpg|jpeg|png|gif|webp|svg|ico|css|js|mjs|woff2?|ttf|eot|mp4|webm|mp3|"
    r"pdf|zip|gz|tar|rar|exe|dmg|apk|xml)$",
    re.IGNORECASE,
)
BORING_PATH_PATTERNS = re.compile(
    r"/(login|signin|signup|register|logout|cart|checkout|account|settings|"
    r"privacy|terms|cookie|legal|careers?|jobs)(/|$|\?)",
    re.IGNORECASE,
)


def normalize_url(url: str, base: str | None = None) -> str | None:
    """Resolve relative URLs, strip fragments/tracking params, lowercase host."""
    if base:
        url = urljoin(base, url)
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https"):
        return None
    if not parsed.netloc:
        return None

    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
             if k.lower() not in TRACKING_PARAMS]
    path = re.sub(r"/{2,}", "/", parsed.path) or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    return urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        "",  # params
        urlencode(sorted(query)),
        "",  # fragment
    ))


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def get_domain(url: str) -> str:
    """Registered domain (example.co.uk from sub.example.co.uk)."""
    if tldextract is not None:
        ext = tldextract.extract(url)
        return f"{ext.domain}.{ext.suffix}" if ext.suffix else ext.domain

    host = urlparse(url).netloc.lower().split(":")[0]
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in _COMMON_MULTIPART_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def is_interesting_path(url: str) -> bool:
    return bool(INTERESTING_PATH_PATTERNS.search(urlparse(url).path + "?"))


def is_crawlable(url: str) -> bool:
    parsed = urlparse(url)
    if BORING_EXTENSIONS.search(parsed.path):
        return False
    if BORING_PATH_PATTERNS.search(parsed.path + "?"):
        return False
    return True
