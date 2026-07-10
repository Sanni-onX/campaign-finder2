"""robots.txt handling with Redis caching (6h TTL per host)."""
import urllib.robotparser
from urllib.parse import urlparse

import httpx

from app.config import get_settings
from app.core.redis import ROBOTS_CACHE, get_redis

ROBOTS_TTL_SECONDS = 6 * 3600


def _fetch_robots(host: str) -> str:
    try:
        resp = httpx.get(f"https://{host}/robots.txt", timeout=10, follow_redirects=True)
        if resp.status_code == 200 and len(resp.text) < 512_000:
            return resp.text
    except httpx.HTTPError:
        pass
    return ""  # no robots.txt -> everything allowed


def is_allowed(url: str, user_agent: str) -> bool:
    settings = get_settings()
    if not settings.crawler_respect_robots:
        return True

    host = urlparse(url).netloc
    if not host:
        return False

    r = get_redis()
    cache_key = ROBOTS_CACHE.format(host)
    robots_txt = r.get(cache_key)
    if robots_txt is None:
        robots_txt = _fetch_robots(host)
        r.setex(cache_key, ROBOTS_TTL_SECONDS, robots_txt)

    if not robots_txt.strip():
        return True

    parser = urllib.robotparser.RobotFileParser()
    parser.parse(robots_txt.splitlines())
    return parser.can_fetch(user_agent, url)


def crawl_delay(url: str, user_agent: str) -> float:
    """Politeness delay for the host: robots crawl-delay if set, else 1s."""
    host = urlparse(url).netloc
    r = get_redis()
    robots_txt = r.get(ROBOTS_CACHE.format(host)) or ""
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(robots_txt.splitlines())
    delay = parser.crawl_delay(user_agent)
    return float(delay) if delay else 1.0
