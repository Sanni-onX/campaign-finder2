"""Discovery service: seeds the frontier and expands the platform link graph.

Flow:
- run_seed_discovery(): push seed sites + RSS entries into the frontier,
  registering platforms/sources in Postgres.
- expand_from_page(): called after every crawl; takes the outbound links from a
  crawled page and pushes interesting ones back into the frontier. This is what
  makes "Site A links to Site B -> crawl Site B" happen continuously.
"""
from datetime import datetime, timedelta

import feedparser
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models import Page, Platform, Source
from app.services.crawler import url_utils
from app.services.discovery import frontier
from app.services.discovery.seeds import (
    INDUSTRY_PRIORITY,
    PRIORITY_RECRAWL_HOURS,
    RSS_FEEDS,
    SEED_SITES,
)

log = get_logger(__name__)


def classify_platform_priority(industry: str) -> int:
    return INDUSTRY_PRIORITY.get(industry, 3)


def ensure_platform(session: Session, url: str, industry: str = "unknown") -> Platform:
    """Find or create the platform that owns a URL."""
    domain = url_utils.get_domain(url)
    platform = session.scalar(select(Platform).where(Platform.domain == domain))
    if platform is None:
        platform = Platform(
            domain=domain,
            name=domain.split(".")[0].title(),
            website_url=f"https://{domain}",
            industry=industry,
            priority=classify_platform_priority(industry),
        )
        session.add(platform)
        session.flush()
        log.info("platform_discovered", domain=domain, industry=industry)
    elif industry != "unknown" and platform.industry == "unknown":
        # first classification wins over unknown
        platform.industry = industry
        platform.priority = classify_platform_priority(industry)
    return platform


def ensure_page(session: Session, url: str, platform: Platform, depth: int) -> Page | None:
    normalized = url_utils.normalize_url(url)
    if not normalized:
        return None
    page = session.scalar(select(Page).where(Page.url == normalized))
    if page is None:
        page = Page(
            url=normalized,
            url_hash=url_utils.url_hash(normalized),
            platform_id=platform.id,
            priority=platform.priority,
            depth=depth,
        )
        session.add(page)
        session.flush()
    return page


def run_seed_discovery(session: Session) -> int:
    """Push all seeds into the frontier. Idempotent (frontier dedupes)."""
    pushed = 0
    for seed in SEED_SITES:
        platform = ensure_platform(session, seed["url"], seed["industry"])
        source = session.scalar(select(Source).where(Source.url == seed["url"]))
        if source is None:
            session.add(Source(kind="seed", url=seed["url"], platform_id=platform.id))
        ensure_page(session, seed["url"], platform, depth=0)
        if frontier.push(seed["url"], priority=platform.priority, depth=0):
            pushed += 1
    return pushed


def run_rss_discovery(session: Session) -> int:
    """Parse RSS feeds; push entries whose title smells like a promotion."""
    promo_words = ("bonus", "promo", "campaign", "reward", "airdrop", "competition",
                   "cashback", "referral", "earn", "quest", "giveaway", "points")
    pushed = 0
    for feed_url in RSS_FEEDS:
        try:
            parsed = feedparser.parse(feed_url)
        except Exception as e:  # feedparser rarely raises, but be safe
            log.warning("rss_parse_failed", feed=feed_url, error=str(e))
            continue
        for entry in parsed.entries[:50]:
            title = (entry.get("title") or "").lower()
            link = entry.get("link")
            if not link or not any(w in title for w in promo_words):
                continue
            platform = ensure_platform(session, link)
            source = session.scalar(select(Source).where(Source.url == link))
            if source is None:
                session.add(Source(kind="rss", url=link, platform_id=platform.id,
                                   discovered_from=feed_url))
            ensure_page(session, link, platform, depth=0)
            if frontier.push(link, priority=2, depth=0):
                pushed += 1
    return pushed


def expand_from_page(session: Session, parent_url: str, links: list[str], parent_depth: int) -> int:
    """Link-graph expansion. Interesting paths get priority; new external
    domains become new platforms."""
    parent_domain = url_utils.get_domain(parent_url)
    pushed = 0
    for raw in links[:300]:
        normalized = url_utils.normalize_url(raw, base=parent_url)
        if not normalized or not url_utils.is_crawlable(normalized):
            continue

        link_domain = url_utils.get_domain(normalized)
        is_external = link_domain != parent_domain
        interesting = url_utils.is_interesting_path(normalized)

        # Internal boring links only when shallow; external links only when interesting
        # or from an aggregator-style page.
        if is_external and not interesting:
            continue
        if not is_external and not interesting and parent_depth >= 1:
            continue

        platform = ensure_platform(session, normalized)
        depth = parent_depth + 1 if is_external else parent_depth
        page = ensure_page(session, normalized, platform, depth)
        if page is None:
            continue
        priority = min(platform.priority, 2) if interesting else platform.priority
        if frontier.push(normalized, priority=priority, depth=depth):
            if is_external:
                session.add(Source(kind="link", url=normalized, platform_id=platform.id,
                                   discovered_from=parent_url, depth=depth))
            pushed += 1
    return pushed


def schedule_recrawls(session: Session) -> int:
    """Re-queue pages whose recrawl interval elapsed. Priority sets frequency."""
    now = datetime.utcnow()
    requeued = 0
    due_pages = session.scalars(
        select(Page).where(Page.status == "crawled", Page.next_crawl_at <= now).limit(2000)
    )
    for page in due_pages:
        frontier.mark_recrawl(page.url)
        if frontier.push(page.url, priority=page.priority, depth=page.depth):
            hours = PRIORITY_RECRAWL_HOURS.get(page.priority, 72)
            page.next_crawl_at = now + timedelta(hours=hours)
            requeued += 1
    return requeued
