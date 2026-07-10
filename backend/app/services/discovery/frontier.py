"""Crawl frontier: a Redis priority queue with duplicate suppression and
per-domain caps.

Score layout in the zset (lower = crawled sooner):
    score = priority * 1_000_000 + depth * 10_000 + arrival_counter % 10_000
so high-priority platforms always drain first, shallow pages beat deep ones,
and FIFO breaks ties.
"""
import time

from app.config import get_settings
from app.core.metrics import FRONTIER_SIZE
from app.core.redis import DOMAIN_PAGE_COUNT, FRONTIER_KEY, SEEN_URLS_KEY, get_redis
from app.services.crawler import url_utils


def push(url: str, priority: int = 3, depth: int = 0) -> bool:
    """Add a URL to the frontier. Returns False if it was seen or filtered."""
    settings = get_settings()
    normalized = url_utils.normalize_url(url)
    if not normalized or not url_utils.is_crawlable(normalized):
        return False
    if depth > settings.discovery_max_depth:
        return False

    r = get_redis()
    h = url_utils.url_hash(normalized)
    if not r.sadd(SEEN_URLS_KEY, h):  # 0 -> already seen
        return False

    domain = url_utils.get_domain(normalized)
    domain_count = r.incr(DOMAIN_PAGE_COUNT.format(domain))
    if domain_count > settings.discovery_max_pages_per_domain:
        return False

    score = priority * 1_000_000 + depth * 10_000 + int(time.time()) % 10_000
    r.zadd(FRONTIER_KEY, {f"{priority}|{depth}|{normalized}": score})
    FRONTIER_SIZE.set(r.zcard(FRONTIER_KEY))
    return True


def pop_batch(batch_size: int = 50) -> list[tuple[str, int, int]]:
    """Atomically pop the next URLs. Returns list of (url, priority, depth)."""
    r = get_redis()
    members = r.zpopmin(FRONTIER_KEY, batch_size)
    FRONTIER_SIZE.set(r.zcard(FRONTIER_KEY))
    out = []
    for member, _score in members:
        try:
            priority_s, depth_s, url = member.split("|", 2)
            out.append((url, int(priority_s), int(depth_s)))
        except ValueError:
            continue
    return out


def mark_recrawl(url: str) -> None:
    """Allow a URL to re-enter the frontier (scheduled recrawl)."""
    normalized = url_utils.normalize_url(url)
    if normalized:
        get_redis().srem(SEEN_URLS_KEY, url_utils.url_hash(normalized))


def size() -> int:
    return get_redis().zcard(FRONTIER_KEY)
