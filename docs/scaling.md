# Scalability strategy

Designed for millions of pages. Every stage scales independently because the
only coupling is through the frontier (Redis), the broker (RabbitMQ) and
Postgres.

## Where the load actually is

| Stage | Bound by | Scale by |
|---|---|---|
| Discovery | trivial | nothing needed |
| Frontier | Redis memory | one frontier handles tens of millions of URLs; shard by domain hash if needed |
| Crawling | network + Playwright RAM | add `worker-crawl` replicas; KEDA on `crawl` queue depth |
| Cleaning + rules + regex | CPU | add `worker-process` replicas (pure CPU, cheap) |
| LLM extraction | budget + provider rate limits | it is *deliberately* the narrowest stage; raise `LLM_DAILY_BUDGET_USD` and the Celery rate limit together |
| Ingest/Postgres | write IOPS | see Postgres section |
| API | read QPS | replicas + Redis response caching |

## The funnel is the scaling model

At 1M crawled pages/day a realistic funnel looks like:

```
1,000,000 crawled
  ~600,000 unchanged content hash            → stop (free)
  ~360,000 rule-engine discard               → stop (free)
   ~25,000 regex-complete deterministic      → ingest (free)
   ~15,000 LLM extraction                    → ~$30-60/day at Opus-class pricing,
                                               far less with a cheaper fallback chain
```

Tuning the three thresholds (`RULES_*`) moves pages between the free and paid
buckets; the metrics (`ci_rule_engine_decisions_total`) show exactly where
pages go so the funnel can be tuned with data.

## Postgres

- Indexes already cover the hot paths (due-page scan, dedup key, quality sort,
  trigram search).
- First bottleneck will be `page_snapshots` writes/storage: prune old
  snapshots, or move snapshot bodies to object storage (S3) keeping only
  hashes in Postgres.
- Partition `pages` and `page_snapshots` by month when they pass ~50M rows.
- Read replicas serve the API/dashboard; only workers need the primary.

## Redis

- Frontier zset + seen-set: ~200 bytes/URL → 10M URLs ≈ 2 GB. Move the
  seen-set to a Bloom filter (RedisBloom) to cut that 10x when needed.
- All other keys are small TTL'd caches.

## Distributed crawling

Already distributed: any number of crawl workers on any number of machines
consume the same queues. For geo-distributed crawling, run crawl workers in
multiple regions pointing at the same broker, with region-specific proxy
pools via `CRAWLER_PROXY_URLS`.

## Cost levers, in order of impact

1. Detector thresholds (free vs paid bucket split)
2. Provider order - put a cheap/local model first for a triage pass and keep
   the strong model for pages the cheap one is unsure about
3. Recrawl intervals per priority tier
4. Prompt caching (already structured for it: static system prompt, volatile
   user message)
5. Batch APIs for non-urgent backfills (50% off on Anthropic/OpenAI batch)
