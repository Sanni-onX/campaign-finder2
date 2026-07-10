# Production deployment guide

> Deploying to **Railway** instead of your own machine? See
> [railway.md](railway.md) — the stack runs there without local Docker.

## Local / single host (Docker Compose)

```bash
cp .env.example .env          # fill in at least one LLM API key
docker compose up -d --build
docker compose exec api python -m app.scripts.seed
```

Services: API :8000 · dashboard :3000 · Flower :5555 · RabbitMQ mgmt :15672 ·
Prometheus :9090 · Grafana :3001.

The schema is applied automatically on first boot from
`backend/app/db/init.sql` (compose mounts it into Postgres; on PaaS the
`python -m app.scripts.init_db` bootstrap applies it). For schema changes
after go-live, adopt Alembic and generate migrations from the models (the
models already mirror the SQL).

## Hardening checklist before exposing anything

1. Change `API_SECRET_KEY`, RabbitMQ, Postgres and Grafana credentials.
2. Put the API and dashboard behind a TLS reverse proxy (Caddy/Traefik/nginx).
3. Don't publish Postgres/Redis/RabbitMQ ports; remove their `ports:` mappings.
4. Set `CORS_ORIGINS` to the dashboard's real origin.
5. Set a real `LLM_DAILY_BUDGET_USD`.

## Kubernetes

The compose services map 1:1 to Deployments; images are stateless and receive
all configuration via env vars.

| Compose service | K8s object | Scaling knob |
|---|---|---|
| api | Deployment + HPA + Service/Ingress | CPU / RPS |
| worker-crawl | Deployment | queue depth (KEDA on RabbitMQ `crawl`) |
| worker-process | Deployment | queue depth (`process`, `llm`, `notify`) |
| beat | Deployment, **replicas: 1** | never scale beat |
| frontend | Deployment + Service/Ingress | RPS |
| postgres | managed service (RDS/Cloud SQL) recommended | — |
| redis / rabbitmq | managed or operator-managed | — |

Notes:
- Workers need no inbound network: no Service required.
- Playwright needs ~1 GB RAM headroom per crawl worker; set requests/limits
  (`requests: 512Mi / limits: 2Gi` is a sane start) and `-c 4` concurrency.
- Use `celery -A app.workers.celery_app inspect ping` as the worker liveness probe.
- KEDA's RabbitMQ scaler on queue length is the natural autoscaling signal:
  scale crawl workers 1→N on `crawl` depth, keep `llm` workers at 1-2 since the
  real limit is the budget, not CPU.

## Configuration reference

Everything is in `.env.example`. The critical ones:

| Var | Meaning |
|---|---|
| `LLM_PROVIDER_ORDER` | fallback chain, e.g. `anthropic,openai,google,local` |
| `LLM_DAILY_BUDGET_USD` | hard daily spend cap enforced before every call |
| `RULES_DISCARD_BELOW` / `RULES_LLM_THRESHOLD` / `RULES_DETERMINISTIC_THRESHOLD` | detector thresholds |
| `CRAWLER_RESPECT_ROBOTS` | keep `true` |
| `CRAWLER_PROXY_URLS` | comma-separated proxies for rotation |
| `DISCOVERY_MAX_DEPTH` / `DISCOVERY_MAX_PAGES_PER_DOMAIN` | graph expansion limits |
| `NOTIFY_MIN_QUALITY_SCORE` | quality gate for new-campaign alerts |

## Backup & retention

- Postgres: daily `pg_dump` (campaigns, history, llm_usage are the valuable data).
- `page_snapshots` grows fastest; prune snapshots older than N days with a
  scheduled `DELETE ... WHERE fetched_at < now() - interval '30 days'`
  keeping the latest per page.
- Redis is reconstructible (frontier reseeds itself); persistence is enabled
  but loss is not fatal.

## Monitoring & logging

- API and workers log structured JSON to stdout - ship with your platform's
  log collector (Loki, CloudWatch, etc.).
- Prometheus scrapes `/metrics` (see `monitoring/prometheus.yml`). Key series:
  `ci_pages_crawled_total`, `ci_rule_engine_decisions_total{decision}`,
  `ci_llm_calls_total{provider,outcome}`, `ci_llm_cost_usd_total`,
  `ci_campaigns_created_total`, `ci_notifications_sent_total`, `ci_frontier_size`.
- Alert suggestions: LLM cost > 80% of budget, frontier size stuck at 0
  (discovery broken), crawl error ratio > 30%, notifications failing.
- Set `OTEL_EXPORTER_OTLP_ENDPOINT` to enable OpenTelemetry traces on the API.
