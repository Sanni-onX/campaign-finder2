-- ==========================================================================
-- Campaign Intelligence Platform - PostgreSQL schema
-- Applied automatically by the postgres container on first boot.
-- The SQLAlchemy models in backend/app/models mirror this schema.
-- ==========================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pg_trgm;    -- trigram search for /search

-- --------------------------------------------------------------------------
-- Platforms: one row per website/company we track
-- --------------------------------------------------------------------------
CREATE TABLE platforms (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    domain            TEXT NOT NULL UNIQUE,
    name              TEXT NOT NULL,
    website_url       TEXT NOT NULL,
    industry          TEXT NOT NULL DEFAULT 'unknown',          -- crypto_exchange, sportsbook, prediction_market, fintech, wallet, gaming, startup, blog, other
    country           TEXT,
    socials           JSONB NOT NULL DEFAULT '{}'::jsonb,       -- {twitter, telegram, discord, ...}
    priority          SMALLINT NOT NULL DEFAULT 3,              -- 1=high, 2=medium, 3=low  -> crawl frequency
    trust_score       REAL NOT NULL DEFAULT 0.5,                -- 0..1
    risk_score        REAL NOT NULL DEFAULT 0.5,                -- 0..1 (higher = riskier)
    popularity        REAL NOT NULL DEFAULT 0.0,
    campaign_count    INTEGER NOT NULL DEFAULT 0,
    avg_reward_usd    REAL,
    campaign_frequency_per_month REAL,
    first_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_crawled_at   TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_platforms_priority ON platforms (priority, last_crawled_at NULLS FIRST);
CREATE INDEX idx_platforms_industry ON platforms (industry);

-- --------------------------------------------------------------------------
-- Sources: where a URL came from (seed list, rss, link graph, sitemap, ...)
-- --------------------------------------------------------------------------
CREATE TABLE sources (
    id            BIGSERIAL PRIMARY KEY,
    kind          TEXT NOT NULL,                                -- seed, rss, sitemap, link, search, social
    url           TEXT NOT NULL UNIQUE,
    platform_id   UUID REFERENCES platforms(id) ON DELETE SET NULL,
    discovered_from TEXT,                                       -- parent URL in the link graph
    depth         SMALLINT NOT NULL DEFAULT 0,
    enabled       BOOLEAN NOT NULL DEFAULT TRUE,
    last_checked_at TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_sources_kind ON sources (kind) WHERE enabled;

-- --------------------------------------------------------------------------
-- Pages: crawl frontier + latest state per URL
-- --------------------------------------------------------------------------
CREATE TABLE pages (
    id              BIGSERIAL PRIMARY KEY,
    url             TEXT NOT NULL UNIQUE,
    url_hash        CHAR(64) NOT NULL,                          -- sha256(normalized url)
    platform_id     UUID REFERENCES platforms(id) ON DELETE CASCADE,
    priority        SMALLINT NOT NULL DEFAULT 3,
    depth           SMALLINT NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'pending',            -- pending, crawled, failed, blocked, irrelevant
    http_status     SMALLINT,
    content_hash    CHAR(64),                                   -- sha256(cleaned text) - change detection
    rule_score      REAL,
    needs_js        BOOLEAN NOT NULL DEFAULT FALSE,
    fail_count      SMALLINT NOT NULL DEFAULT 0,
    last_crawled_at TIMESTAMPTZ,
    next_crawl_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_pages_due ON pages (next_crawl_at) WHERE status <> 'blocked';
CREATE INDEX idx_pages_platform ON pages (platform_id);
CREATE INDEX idx_pages_url_hash ON pages (url_hash);

-- --------------------------------------------------------------------------
-- Page snapshots: raw + cleaned content history (change tracking)
-- --------------------------------------------------------------------------
CREATE TABLE page_snapshots (
    id            BIGSERIAL PRIMARY KEY,
    page_id       BIGINT NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    content_hash  CHAR(64) NOT NULL,
    cleaned_text  TEXT NOT NULL,
    title         TEXT,
    fetched_with  TEXT NOT NULL DEFAULT 'httpx',                -- httpx | playwright
    http_status   SMALLINT,
    fetched_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_snapshots_page ON page_snapshots (page_id, fetched_at DESC);
CREATE INDEX idx_snapshots_hash ON page_snapshots (content_hash);

-- --------------------------------------------------------------------------
-- Categories
-- --------------------------------------------------------------------------
CREATE TABLE categories (
    id    SERIAL PRIMARY KEY,
    slug  TEXT NOT NULL UNIQUE,
    name  TEXT NOT NULL
);
INSERT INTO categories (slug, name) VALUES
    ('deposit_bonus', 'Deposit Bonus'),
    ('cashback', 'Cashback'),
    ('referral', 'Referral'),
    ('quest', 'Quest'),
    ('trading_competition', 'Trading Competition'),
    ('trading_rewards', 'Trading Rewards'),
    ('staking_rewards', 'Staking Rewards'),
    ('welcome_bonus', 'Welcome Bonus'),
    ('signup_bonus', 'Sign-up Bonus'),
    ('prediction_rewards', 'Prediction Rewards'),
    ('airdrop', 'Airdrop'),
    ('loyalty_program', 'Loyalty Program'),
    ('seasonal_promotion', 'Seasonal Promotion'),
    ('points_campaign', 'Points Campaign'),
    ('nft_campaign', 'NFT Campaign'),
    ('social_campaign', 'Social Campaign'),
    ('other', 'Other');

-- --------------------------------------------------------------------------
-- Campaigns: the core structured output
-- --------------------------------------------------------------------------
CREATE TABLE campaigns (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    platform_id        UUID NOT NULL REFERENCES platforms(id) ON DELETE CASCADE,
    source_page_id     BIGINT REFERENCES pages(id) ON DELETE SET NULL,
    dedup_key          CHAR(64) NOT NULL,                       -- sha256(platform|type|reward signature)
    name               TEXT NOT NULL,
    campaign_type      TEXT NOT NULL REFERENCES categories(slug) DEFAULT 'other',
    summary            TEXT,
    url                TEXT NOT NULL,
    action_required    TEXT,
    reward_text        TEXT,
    reward_value_usd   REAL,
    reward_currency    TEXT,
    reward_type        TEXT,                                    -- fixed, percentage, points, nft, tiered
    deposit_required   BOOLEAN,
    deposit_min_usd    REAL,
    minimum_trade_usd  REAL,
    minimum_volume_usd REAL,
    kyc_required       BOOLEAN,
    geo_restrictions   JSONB NOT NULL DEFAULT '[]'::jsonb,
    start_date         DATE,
    end_date           DATE,
    estimated_time_hours REAL,
    difficulty         TEXT,                                    -- easy, medium, hard
    lockup_days        REAL,
    withdrawal_restrictions TEXT,
    -- scoring
    roi_percent        REAL,
    roi_rating         TEXT,                                    -- excellent, good, average, poor
    estimated_profit_usd REAL,
    risk_score         REAL,
    quality_score      REAL,                                    -- 0..100
    confidence         REAL NOT NULL DEFAULT 0.0,               -- 0..1
    extraction_method  TEXT NOT NULL DEFAULT 'deterministic',   -- deterministic | llm | hybrid
    llm_provider       TEXT,
    status             TEXT NOT NULL DEFAULT 'active',          -- active, expired, ended, suspected_scam
    first_seen_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (dedup_key)
);
CREATE INDEX idx_campaigns_platform ON campaigns (platform_id);
CREATE INDEX idx_campaigns_type ON campaigns (campaign_type);
CREATE INDEX idx_campaigns_status_quality ON campaigns (status, quality_score DESC NULLS LAST);
CREATE INDEX idx_campaigns_end_date ON campaigns (end_date) WHERE status = 'active';
CREATE INDEX idx_campaigns_name_trgm ON campaigns USING gin (name gin_trgm_ops);

-- --------------------------------------------------------------------------
-- Campaign history: every material change, for diff-based notifications
-- --------------------------------------------------------------------------
CREATE TABLE campaign_history (
    id           BIGSERIAL PRIMARY KEY,
    campaign_id  UUID NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    change_type  TEXT NOT NULL,                                 -- created, updated, reward_increased, deposit_lowered, ending_soon, expired, region_added
    old_value    JSONB,
    new_value    JSONB,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_history_campaign ON campaign_history (campaign_id, created_at DESC);

-- --------------------------------------------------------------------------
-- Users + notification preferences
-- --------------------------------------------------------------------------
CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         TEXT NOT NULL UNIQUE,
    api_key_hash  TEXT,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    preferences   JSONB NOT NULL DEFAULT '{}'::jsonb,           -- {min_quality, categories, countries, channels}
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE notifications (
    id           BIGSERIAL PRIMARY KEY,
    user_id      UUID REFERENCES users(id) ON DELETE CASCADE,   -- NULL = broadcast channels
    campaign_id  UUID REFERENCES campaigns(id) ON DELETE CASCADE,
    event_type   TEXT NOT NULL,                                 -- new_campaign, campaign_updated, ending_soon, reward_increased, deposit_lowered, region_added
    channel      TEXT NOT NULL,                                 -- telegram, discord, email, webhook, rss
    payload      JSONB NOT NULL DEFAULT '{}'::jsonb,
    status       TEXT NOT NULL DEFAULT 'pending',               -- pending, sent, failed
    error        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at      TIMESTAMPTZ
);
CREATE INDEX idx_notifications_pending ON notifications (status, created_at) WHERE status = 'pending';

-- --------------------------------------------------------------------------
-- Feedback (POST /feedback)
-- --------------------------------------------------------------------------
CREATE TABLE feedback (
    id           BIGSERIAL PRIMARY KEY,
    campaign_id  UUID REFERENCES campaigns(id) ON DELETE CASCADE,
    user_id      UUID REFERENCES users(id) ON DELETE SET NULL,
    kind         TEXT NOT NULL,                                 -- accurate, inaccurate, expired, scam, other
    comment      TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- --------------------------------------------------------------------------
-- LLM usage accounting (cost control)
-- --------------------------------------------------------------------------
CREATE TABLE llm_usage (
    id            BIGSERIAL PRIMARY KEY,
    provider      TEXT NOT NULL,
    model         TEXT NOT NULL,
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd      REAL NOT NULL DEFAULT 0,
    page_id       BIGINT,
    success       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_llm_usage_day ON llm_usage (created_at);

-- updated_at triggers
CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_platforms_updated BEFORE UPDATE ON platforms
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER trg_campaigns_updated BEFORE UPDATE ON campaigns
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
