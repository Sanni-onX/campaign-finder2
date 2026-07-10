# Deploying on Railway

The stack runs well on Railway with one architectural difference from local
compose: **Celery uses Redis as its broker** (Railway has no managed RabbitMQ,
and the config falls back to Redis automatically when `CELERY_BROKER_URL` is
unset). Everything else — Dockerfile builds, env-driven config, PORT binding,
schema bootstrap — is already wired for it.

## Service layout

One Railway project, six services:

| Service | Source | Root directory | Config-as-code path |
|---|---|---|---|
| **Postgres** | Railway database plugin | — | — |
| **Redis** | Railway database plugin | — | — |
| **api** | this repo | `backend` | `railway.api.json` |
| **worker** | this repo | `backend` | `railway.worker.json` |
| **beat** | this repo | `backend` | `railway.beat.json` |
| **frontend** | this repo | `frontend` | `railway.json` |

One worker service consuming **all** queues (`-Q discovery,crawl,process,llm,notify -c 4`)
is right for Railway-scale operation — split crawl into its own service later
only if the queue backs up. **Never scale beat above 1 replica.**

## Step by step

1. **Create the project**: New Project → Deploy from GitHub repo (push this
   repo to GitHub first). Add the **Postgres** and **Redis** database services
   from the catalog.
2. **Create the four app services** from the same repo. For each, open
   Settings and set the **Root Directory** and **Config file path** from the
   table above. The config files pin the Dockerfile builder, start commands
   and healthchecks, so there's nothing else to configure manually.
3. **Set variables** (Settings → Variables). Use Railway references so the
   private-network URLs are injected:

   Shared by api / worker / beat:
   ```
   DATABASE_URL   = ${{Postgres.DATABASE_URL}}
   REDIS_URL      = ${{Redis.REDIS_URL}}
   ANTHROPIC_API_KEY = sk-ant-…           # and/or OPENAI_API_KEY etc.
   LLM_DAILY_BUDGET_USD = 5
   CRAWLER_MAX_CONCURRENCY = 4            # keep Playwright RAM in check
   ```
   (Leave `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` / `SYNC_DATABASE_URL`
   unset — they derive from the two URLs above. A Railway **shared variable
   group** avoids pasting these three times.)

   api additionally:
   ```
   CORS_ORIGINS = https://<frontend-domain>.up.railway.app
   ```

   worker additionally (optional): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
   `DISCORD_WEBHOOK_URL`, `NOTIFY_MIN_QUALITY_SCORE`.

   frontend:
   ```
   NEXT_PUBLIC_API_URL = https://<api-domain>.up.railway.app
   ```
   This is baked in at **build** time (the Dockerfile declares the ARG), so
   changing it requires a redeploy of the frontend.
4. **Generate public domains** for `api` and `frontend` only (Settings →
   Networking). Postgres, Redis, worker and beat stay private — do not expose
   them.
5. **Deploy.** The api start command runs `python -m app.scripts.init_db`
   before uvicorn, which applies the schema on first boot and no-ops after.
   Beat seeds discovery within the hour; to kick it off immediately:
   ```
   railway run --service worker python -m app.scripts.seed
   railway run --service worker python -m app.scripts.trigger_crawl
   ```

## Sizing and cost expectations

Usage-based pricing; rough steady-state footprint:

| Service | RAM | Notes |
|---|---|---|
| api | 256–512 MB | tiny |
| worker | 1–2 GB | Playwright/Chromium dominates; `-c 4` keeps it bounded |
| beat | ~128 MB | scheduler only |
| frontend | ~256 MB | Next standalone |
| Postgres + Redis | plugin-managed | snapshots table is the growth driver |

Expect roughly **$15–35/month** at hobby-scale crawl volume; the worker is the
cost center. Levers, in order: lower `CRAWLER_MAX_CONCURRENCY`, stretch
recrawl intervals (`PRIORITY_RECRAWL_HOURS` in `discovery/seeds.py`), trim the
seed list, and enable [Railway app sleeping](https://docs.railway.com/reference/app-sleeping)
for the frontend. Don't sleep the worker/beat — the pipeline is the product.

## What you give up vs. compose

- **RabbitMQ** → Redis broker (fine at this scale; Redis visibility-timeout
  redelivery replaces AMQP acks — keep tasks idempotent, which they are).
- **Flower** → use Railway logs/metrics, or add Flower as a seventh service
  (`celery -A app.workers.celery_app flower --port $PORT`) behind Railway's
  private networking if you want the queue UI. Do not expose it publicly
  without auth.
- **Prometheus/Grafana** → Railway's built-in metrics cover CPU/RAM/network;
  the `/metrics` endpoint still works if you later point a hosted Prometheus
  (e.g. Grafana Cloud free tier) at the api's public domain.

## Troubleshooting

- **api healthcheck fails on first deploy** — usually the schema bootstrap
  waiting on Postgres provisioning; redeploy once Postgres is up.
- **Worker OOM** — lower `-c` in `railway.worker.json` (each concurrent crawl
  can hold a Chromium instance).
- **Frontend shows "Could not reach the API"** — `NEXT_PUBLIC_API_URL` was
  wrong at build time (it must be the api's *public* domain, since the
  browser makes these calls) or CORS_ORIGINS doesn't list the frontend domain.
- **asyncpg sslmode errors** — use the reference variable
  `${{Postgres.DATABASE_URL}}` (private network). The config strips `sslmode`
  for asyncpg automatically, but the private URL avoids TLS entirely.
