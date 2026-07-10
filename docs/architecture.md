# Architecture

## System overview

```
                        ┌─────────────────────────────────────────────────┐
                        │                 DISCOVERY SERVICE               │
                        │  seeds · RSS feeds · search queries · sitemaps  │
                        │  link-graph expansion (A→B→C)                   │
                        └───────────────────────┬─────────────────────────┘
                                                │ URLs + priority
                                                ▼
                    ┌──────────────────────────────────────────┐
   robots.txt ────► │            CRAWL FRONTIER (Redis)        │ ◄──── recrawl scheduler
   politeness       │   priority zset · seen-set · domain caps │        (priority → frequency)
                    └───────────────────┬──────────────────────┘
                                        │ drain (Celery `crawl` queue)
                                        ▼
                        ┌──────────────────────────────┐
                        │        CRAWLER SERVICE       │
                        │ httpx first → Playwright for │
                        │ SPA shells · UA + proxy      │
                        │ rotation · retry/backoff     │
                        └──────────────┬───────────────┘
                                       │ HTML
                                       ▼
                        ┌──────────────────────────────┐
                        │        CONTENT CLEANER       │
                        │ trafilatura + bs4 fallback   │
                        │ boilerplate/nav/cookie strip │
                        │ content-hash change detection│──── unchanged? → STOP
                        └──────────────┬───────────────┘
                                       │ cleaned text (snapshot stored)
                                       ▼
                 ┌────────────────────────────────────────────┐
                 │       RULE ENGINE (deterministic, free)     │
                 │  weighted keywords ± · URL/title bonuses    │
                 │  → confidence 0..1                          │
                 └───────────────────┬────────────────────────┘
                                     ▼
                 ┌────────────────────────────────────────────┐
                 │       REGEX EXTRACTOR (deterministic)       │
                 │  currencies · amounts · % · dates · codes   │
                 │  min deposits · rewards · geo · KYC         │
                 │  → RegexSignals + draft CampaignExtraction  │
                 └───────────────────┬────────────────────────┘
                                     ▼
                 ┌────────────────────────────────────────────┐
                 │            CAMPAIGN DETECTOR                │
                 │  DISCARD ──────────────── (most pages)      │
                 │  DETERMINISTIC ─────── (complete drafts)    │
                 │  LLM ── only uncertain + monetary signals   │
                 └──────┬──────────────────────┬───────────────┘
                        │ deterministic        │ llm queue (rate + budget limited)
                        │                      ▼
                        │        ┌──────────────────────────────┐
                        │        │      LLM EXTRACTION           │
                        │        │ Anthropic → OpenAI → Google   │
                        │        │ → local, automatic fallback   │
                        │        │ daily budget · usage ledger   │
                        │        └──────────────┬────────────────┘
                        ▼                       ▼
                 ┌────────────────────────────────────────────┐
                 │                 INGEST                      │
                 │  dedup (exact key + fuzzy title/reward)     │
                 │  ROI engine · quality score · platform intel│
                 │  campaign_history diffs                     │
                 └───────────────────┬────────────────────────┘
                                     ▼
              PostgreSQL ◄──────────────────────► Redis (cache)
                                     │
                    ┌────────────────┼─────────────────┐
                    ▼                ▼                 ▼
          ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐
          │ NOTIFICATION │  │  REST + RSS  │  │     GraphQL      │
          │  telegram    │  │   FastAPI    │  │   /graphql       │
          │  discord     │  └──────┬───────┘  └────────┬─────────┘
          │  email       │         └───────┬───────────┘
          │  webhooks    │                 ▼
          └──────────────┘        Next.js dashboard
```

Every box is independently deployable: the API, each Celery queue
(`discovery`, `crawl`, `process`, `llm`, `notify`), beat, the dashboard, and
the datastores are separate containers wired only through RabbitMQ/Redis/
Postgres.

## Folder structure

```
.
├── docker-compose.yml           # full local stack
├── monitoring/                  # prometheus + grafana provisioning
├── backend/
│   ├── railway.*.json           # Railway service configs (api/worker/beat)
│   ├── app/
│   │   ├── config.py            # single Settings object
│   │   ├── main.py              # FastAPI entrypoint
│   │   ├── db/init.sql          # canonical schema (compose mount + PaaS bootstrap)
│   │   ├── core/                # db, redis, logging, metrics
│   │   ├── models/              # SQLAlchemy ORM (mirrors init.sql)
│   │   ├── schemas/             # Pydantic: API + CampaignExtraction
│   │   ├── api/                 # REST routes + GraphQL schema
│   │   ├── services/
│   │   │   ├── discovery/       # seeds, frontier, link graph
│   │   │   ├── crawler/         # fetcher, robots, url_utils
│   │   │   ├── cleaner/         # HTML → meaningful text
│   │   │   ├── rules/           # keyword rule engine
│   │   │   ├── extraction/      # regex extractor
│   │   │   ├── detector/        # discard / deterministic / llm routing
│   │   │   ├── llm/             # providers + router + prompts
│   │   │   ├── dedup/           # exact + fuzzy dedup
│   │   │   ├── roi/             # ROI engine
│   │   │   ├── quality/         # 0-100 quality score
│   │   │   ├── platform_intel/  # trust/risk/popularity stats
│   │   │   ├── notify/          # channels + event engine
│   │   │   └── ingest.py        # single campaign write path
│   │   ├── workers/             # celery app + tasks + beat schedule
│   │   └── scripts/             # seed, trigger_crawl
│   └── tests/
└── frontend/                    # Next.js + Tailwind + Recharts dashboard
```

## Data flow decisions

**Why a Redis frontier instead of queueing crawl tasks directly?** The frontier
is a priority structure: a newly discovered high-priority exchange page must
jump ahead of thousands of queued blog pages. A zset gives priority ordering,
the seen-set gives O(1) dedup, and per-domain counters cap runaway sites.
`drain_frontier` (beat, 1/min) converts the top of the frontier into Celery
tasks, so RabbitMQ holds only in-flight work.

**Why store snapshots?** Change detection (hash compare), reprocessing after
rule/extractor upgrades without recrawling, and audit ("what did the page say
when we extracted this").

**Why sync SQLAlchemy in workers but async in the API?** Workers are
concurrency-per-process (Celery), so sync sessions are simpler and safer;
the API benefits from asyncio under concurrent HTTP load.

**Where does the money go?** Only `llm_extract_page` costs anything. It sits
behind: rule-engine discard → monetary-signal requirement → deterministic
shortcut → Celery rate limit (30/min) → daily USD budget in Redis → provider
fallback ladder. A page must clear five gates before a dollar is spent, and
`llm_usage` records every call for the /stats dashboard.

## Crawl strategy

| Priority | Platform kinds | Recrawl every |
|---|---|---|
| 1 (high) | crypto exchange, sportsbook, prediction market, trading, fintech, wallet | 6h |
| 2 (medium) | aggregators, startups, gaming, investment tools | 24h |
| 3 (low) | blogs, personal sites, unknown | 72h |

- robots.txt honored (cached 6h/host), crawl-delay respected via per-domain lock
- httpx first; Playwright only when the static HTML looks like an SPA shell
  (`needs_js` is remembered per page so the next crawl goes straight to Playwright)
- retries: exponential backoff w/ jitter, page blocked after 5 consecutive failures
- UA rotation per request (`CRAWLER_USER_AGENTS`, `||`-separated), optional proxy
  rotation (`CRAWLER_PROXY_URLS`)
- interesting paths (`/promotions`, `/bonus`, `/earn`, `/rewards`, `/quests`, ...)
  get priority boosts and are the only external links followed

## Discovery strategy

1. **Seeds** — curated platform list with industry labels (ships small on purpose)
2. **RSS** — news feeds filtered by promo words in titles
3. **Link graph** — every crawled page's outbound links are classified:
   internal interesting → same depth; external interesting → new platform, depth+1,
   capped at `DISCOVERY_MAX_DEPTH` and `DISCOVERY_MAX_PAGES_PER_DOMAIN`
4. **Search connector** — `SEARCH_QUERIES` in seeds.py are data; plug a
   SerpAPI/Brave/Bing client into discovery/service.py to activate them
5. **Social connectors** — Telegram/Discord/X ingest follows the same pattern as
   RSS: a task that turns messages into frontier URLs (left as extension points)
