# API specification

Base URL: `http://localhost:8000` (interactive docs at `/docs`, GraphQL
playground at `/graphql`).

## REST

### GET /campaigns
Paginated, filterable, sortable campaign list.

| Query param | Type | Notes |
|---|---|---|
| `page`, `page_size` | int | page_size ≤ 100 |
| `status` | str | `active` (default), `expired`, `all` |
| `campaign_type` | str | category slug (`deposit_bonus`, `cashback`, ...) |
| `platform_id` | uuid | |
| `country` | str | excludes campaigns geo-restricted for that country |
| `kyc_required` | bool | |
| `deposit_max_usd` | float | includes no-deposit campaigns |
| `min_quality` | float | 0-100 |
| `min_confidence` | float | 0-1 |
| `roi_rating` | str | `excellent` / `good` / `average` / `poor` |
| `reward_type` | str | `fixed` / `percentage` / `points` / `nft` / `tiered` |
| `ending_within_days` | int | |
| `sort_by` | str | `quality_score` (default), `roi_percent`, `end_date`, `first_seen_at`, `reward_value_usd`, `deposit_min_usd`, `confidence` |
| `sort_dir` | str | `asc` / `desc` |

Response: `{ items: Campaign[], total, page, page_size }`

### GET /campaigns/{id}
Campaign detail including embedded platform profile.

### GET /campaigns/{id}/history
Change log: `[{change_type, old_value, new_value, created_at}]`

### GET /platforms
Filters: `industry`, `min_trust`, `has_campaigns`, `limit`, `offset`.

### GET /platforms/{id} · GET /platforms/{id}/campaigns

### GET /search?q=...
Fuzzy search across campaign names, summaries, platform names/domains.

### GET /stats
Dashboard aggregate: totals, per-type and per-rating counts, weekly novelty,
ending-soon count, average quality, 30-day LLM spend, 24h crawl volume.

### POST /feedback
`{campaign_id?, kind: accurate|inaccurate|expired|scam|other, comment?}` → 201.
Scam reports feed platform trust scoring.

### GET /feed.rss
RSS 2.0 feed of the latest active campaigns (notification channel).

### Ops
`GET /health` (liveness) · `GET /metrics` (Prometheus).

## GraphQL

```graphql
{
  campaigns(status: "active", minQuality: 60, limit: 10) {
    name campaignType rewardText qualityScore roiRating endDate
    platform { name domain trustScore }
  }
  campaign(id: "…") { name summary url }
  platforms(limit: 20) { name industry campaignCount }
}
```

## Campaign object

```json
{
  "id": "uuid",
  "name": "Summer Deposit Bonus",
  "campaign_type": "deposit_bonus",
  "summary": "Deposit $100+ to receive a 50 USDT bonus.",
  "url": "https://exchange.example/promotions/summer",
  "action_required": "Deposit at least $100 during the campaign period",
  "reward_text": "50 USDT",
  "reward_value_usd": 50.0,
  "reward_currency": "USDT",
  "reward_type": "fixed",
  "deposit_required": true,
  "deposit_min_usd": 100.0,
  "minimum_trade_usd": null,
  "minimum_volume_usd": null,
  "kyc_required": true,
  "geo_restrictions": ["United States"],
  "start_date": "2026-07-01",
  "end_date": "2026-07-31",
  "estimated_time_hours": 0.5,
  "difficulty": "easy",
  "lockup_days": null,
  "withdrawal_restrictions": null,
  "roi_percent": 50.0,
  "roi_rating": "excellent",
  "estimated_profit_usd": 42.5,
  "risk_score": 0.21,
  "quality_score": 78.4,
  "confidence": 0.94,
  "extraction_method": "llm",
  "status": "active",
  "first_seen_at": "2026-07-08T14:02:11Z",
  "last_seen_at": "2026-07-09T02:00:41Z"
}
```
