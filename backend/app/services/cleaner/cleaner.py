"""Content cleaning: raw HTML -> meaningful text.

Strategy: trafilatura (boilerplate removal trained on real pages) with a
BeautifulSoup fallback that strips nav/header/footer/script/style/cookie
banners manually. Also extracts the title and outbound links in one pass.
"""
import hashlib
import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

try:
    import trafilatura
except ImportError:  # allow unit tests without the heavy dependency
    trafilatura = None

BOILERPLATE_SELECTORS = [
    "nav", "header", "footer", "aside", "script", "style", "noscript", "svg",
    "form", "iframe", "button",
    '[class*="cookie"]', '[id*="cookie"]', '[class*="banner"]',
    '[class*="nav"]', '[class*="menu"]', '[class*="footer"]', '[class*="header"]',
    '[class*="sidebar"]', '[class*="advert"]', '[class*="promo-bar"]',
    '[role="navigation"]', '[role="banner"]', '[role="contentinfo"]',
]

MAX_CLEAN_TEXT_CHARS = 40_000  # cap what we store / send downstream


@dataclass
class CleanedPage:
    text: str
    title: str | None
    links: list[str] = field(default_factory=list)

    @property
    def content_hash(self) -> str:
        normalized = re.sub(r"\s+", " ", self.text).strip().lower()
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _dedupe_lines(text: str) -> str:
    """Drop exact-duplicate lines (repeated cards, list boilerplate)."""
    seen: set[str] = set()
    out: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        key = stripped.lower()
        if key in seen and len(stripped) > 25:
            continue
        seen.add(key)
        out.append(stripped)
    return "\n".join(out)


def _extract_links(soup: BeautifulSoup) -> list[str]:
    return [a["href"] for a in soup.find_all("a", href=True)]


def _fallback_clean(soup: BeautifulSoup) -> str:
    for selector in BOILERPLATE_SELECTORS:
        try:
            for el in soup.select(selector):
                el.decompose()
        except Exception:
            continue
    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{2,}", "\n", text)
    return text


def clean_html(html: str) -> CleanedPage:
    soup = BeautifulSoup(html, "lxml")

    title = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip()[:500]
    links = _extract_links(soup)

    text = None
    if trafilatura is not None:
        text = trafilatura.extract(
            html,
            include_comments=False,
            include_tables=True,
            favor_recall=True,  # promos often live in cards/tables that precision mode drops
        )
    if not text or len(text) < 80:
        text = _fallback_clean(soup)

    text = _dedupe_lines(text)[:MAX_CLEAN_TEXT_CHARS]
    return CleanedPage(text=text, title=title, links=links)
