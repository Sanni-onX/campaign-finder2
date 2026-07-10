# Campaign Intelligence Platform

Autonomous discovery, crawling, extraction, scoring and alerting for online
promotional campaigns — deposit bonuses, cashback, referrals, quests, trading
competitions, airdrops, staking rewards and more.

**Not a scraper.** It's a pipeline: Google-Alerts-style discovery → polite
distributed crawler → boilerplate-free cleaning → deterministic rule + regex
analysis → LLM extraction *only for the pages that earn it* → dedup → ROI &
quality scoring → notifications → dashboard/API.

## The core design principle: LLMs are expensive

Every page must climb a ladder of free, deterministic filters before a model
is called:

```
crawl → unchanged-content skip → rule-engine confidence → regex signals
      → detector: DISCARD | DETERMINISTIC ingest | LLM
                                                   └─ rate-limited queue
                                                      → daily USD budget gate
                                                      → provider fallback chain
```

In practice >95% of crawled pages never reach an LLM, and the ones that do are
extracted once, deduplicated, and only re-extracted when their content hash
changes. Spend is metered per call in `llm_usage` and hard-capped by
`LLM_DAILY_BUDGET_USD`.

## Quick start

```bash
cp .env.example .env      # add at least one LLM key (or run purely deterministic)
docker compose up -d --build
docker compose exec api python -m app.scripts.seed
```

| Service | URL |
|---|---|
| Dashboard | http://localhost:3000 |
| REST API + docs | http://localhost:8000/docs |
| GraphQL | http://localhost:8000/graphql |
| RSS feed | http://localhost:8000/feed.rss |
| Flower (queues) | http://localhost:5555 |
| Grafana | http://localhost:3001 |

The beat scheduler starts discovery hourly and drains the crawl frontier every
minute; campaigns appear as the crawl converges. `make crawl-once` triggers a
cycle immediately.

## What each campaign answers

Which website · what the campaign is · required action · reward · deposit
required · geo restrictions · KYC · start/end dates · estimated ROI + profit ·
difficulty · risk · a 0-100 quality score · extraction confidence.

## Stack

Python 3.12, FastAPI, Celery + RabbitMQ, PostgreSQL 16, Redis 7, httpx +
Playwright, trafilatura/BeautifulSoup, Anthropic/OpenAI/Google/local-LLM
fallback chain, Strawberry GraphQL, Next.js + TypeScript + Tailwind +
Recharts, Prometheus + Grafana, structlog + OpenTelemetry, Docker Compose
(Kubernetes-ready).

## Repository map

- [docs/architecture.md](docs/architecture.md) — full architecture, folder map, crawl & discovery strategy
- [docs/api.md](docs/api.md) — REST + GraphQL specification
- [docs/deployment.md](docs/deployment.md) — production/K8s deployment guide
- [docs/railway.md](docs/railway.md) — one-click-ish Railway deployment (no local Docker needed)
- [docs/security.md](docs/security.md) — security considerations
- [docs/scaling.md](docs/scaling.md) — scalability strategy & cost levers
- [backend/app/db/init.sql](backend/app/db/init.sql) — canonical database schema
- [backend/](backend/) — services, workers, API, tests
- [frontend/](frontend/) — dashboard

## Development

```bash
make test          # backend unit tests (pytest)
make lint          # ruff
make logs          # tail the stack
```

Tests also run without pytest via `python tests/standalone_runner.py`
(useful in constrained environments). CI (GitHub Actions) lints, tests, and
builds both images on every push.

## Extending

- **New discovery source** (Telegram, Discord, X, a search API): add a task in
  `app/workers/tasks/discovery.py` that pushes URLs via
  `app/services/discovery/frontier.push()` — everything downstream is automatic.
- **New notification channel**: add a sender in `app/services/notify/channels.py`
  and register it in `engine.py`.
- **New LLM provider**: subclass `LLMProvider` in `app/services/llm/`, register
  in `router.PROVIDERS`, add to `LLM_PROVIDER_ORDER`.
- **Semantic dedup**: implement `SemanticMatcher.similar()` in
  `app/services/dedup/dedup.py` (e.g. pgvector embeddings).
