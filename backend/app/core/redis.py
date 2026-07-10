"""Shared Redis client. Used for the crawl frontier, dedup sets, rate limits and caching."""
from functools import lru_cache

import redis

from app.config import get_settings


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, decode_responses=True)


# Key namespaces (documented in one place so they never collide)
FRONTIER_KEY = "frontier:urls"            # zset: url -> priority score (lower = sooner)
SEEN_URLS_KEY = "frontier:seen"           # set: normalized url hashes
DOMAIN_PAGE_COUNT = "frontier:domain:{}"  # counter per domain
ROBOTS_CACHE = "robots:{}"                # cached robots.txt per host
RATE_LIMIT_KEY = "ratelimit:domain:{}"    # per-domain crawl politeness
LLM_SPEND_KEY = "llm:spend:{}"            # daily USD spend, key per YYYY-MM-DD
API_CACHE_KEY = "apicache:{}"             # cached API responses
