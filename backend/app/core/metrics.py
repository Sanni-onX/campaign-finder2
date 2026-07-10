"""Prometheus metrics shared across services. Exposed at /metrics by the API,
and pushed from workers via the default registry (scraped per-process)."""
from prometheus_client import Counter, Gauge, Histogram

PAGES_CRAWLED = Counter("ci_pages_crawled_total", "Pages fetched", ["fetcher", "status"])
PAGES_SKIPPED_UNCHANGED = Counter("ci_pages_skipped_unchanged_total", "Pages skipped: content hash unchanged")
CRAWL_DURATION = Histogram("ci_crawl_duration_seconds", "Fetch duration", ["fetcher"])

RULE_ENGINE_DECISIONS = Counter("ci_rule_engine_decisions_total", "Detector routing decisions", ["decision"])

LLM_CALLS = Counter("ci_llm_calls_total", "LLM extraction calls", ["provider", "outcome"])
LLM_COST = Counter("ci_llm_cost_usd_total", "LLM spend in USD", ["provider"])

CAMPAIGNS_CREATED = Counter("ci_campaigns_created_total", "New unique campaigns", ["campaign_type"])
CAMPAIGNS_UPDATED = Counter("ci_campaigns_updated_total", "Campaign updates")
DEDUP_MERGED = Counter("ci_dedup_merged_total", "Campaigns merged into existing ones")

NOTIFICATIONS_SENT = Counter("ci_notifications_sent_total", "Notifications dispatched", ["channel", "status"])

FRONTIER_SIZE = Gauge("ci_frontier_size", "URLs waiting in the crawl frontier")
