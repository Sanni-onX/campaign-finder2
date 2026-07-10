"""Seed sources for the discovery service.

Three kinds of seeds:
1. SEED_SITES     - platforms we always track, with industry hints
2. RSS_FEEDS      - news/aggregator feeds that regularly link to new campaigns
3. SEARCH_QUERIES - queries for a pluggable search API (SerpAPI/Brave/Bing);
                    left as data so the connector can be swapped freely

The list ships small on purpose - the platform grows it automatically through
the link graph (site A links to site B -> B enters the frontier).
"""

SEED_SITES: list[dict] = [
    # Crypto exchanges (high priority)
    {"url": "https://www.binance.com/en/activity", "industry": "crypto_exchange"},
    {"url": "https://www.bybit.com/en/promo", "industry": "crypto_exchange"},
    {"url": "https://www.okx.com/campaigns", "industry": "crypto_exchange"},
    {"url": "https://www.kucoin.com/activity", "industry": "crypto_exchange"},
    {"url": "https://www.gate.io/activities", "industry": "crypto_exchange"},
    {"url": "https://crypto.com/exchange/promotions", "industry": "crypto_exchange"},
    {"url": "https://www.kraken.com/promotions", "industry": "crypto_exchange"},
    {"url": "https://www.bitget.com/events", "industry": "crypto_exchange"},
    {"url": "https://www.mexc.com/activity", "industry": "crypto_exchange"},
    # Prediction markets
    {"url": "https://polymarket.com/rewards", "industry": "prediction_market"},
    {"url": "https://kalshi.com/promotions", "industry": "prediction_market"},
    # Fintech / trading
    {"url": "https://robinhood.com/promotions", "industry": "fintech"},
    {"url": "https://www.webull.com/promotion", "industry": "fintech"},
    {"url": "https://public.com/promotions", "industry": "fintech"},
    {"url": "https://www.moomoo.com/us/promo", "industry": "fintech"},
    {"url": "https://www.sofi.com/promotions", "industry": "fintech"},
    # Wallets / DeFi
    {"url": "https://www.coinbase.com/earn", "industry": "wallet"},
    {"url": "https://www.ledger.com/coinify-offers", "industry": "wallet"},
    # Aggregators (medium priority; rich in outbound links -> feeds the graph)
    {"url": "https://airdrops.io", "industry": "aggregator"},
    {"url": "https://cryptorank.io/drophunting", "industry": "aggregator"},
    {"url": "https://galxe.com/explore", "industry": "aggregator"},
    {"url": "https://zealy.io/explore", "industry": "aggregator"},
    {"url": "https://layer3.xyz/quests", "industry": "aggregator"},
]

RSS_FEEDS: list[str] = [
    "https://cointelegraph.com/rss",
    "https://decrypt.co/feed",
    "https://www.theblock.co/rss.xml",
    "https://blog.binance.com/en/rss",
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
]

SEARCH_QUERIES: list[str] = [
    "new deposit bonus crypto exchange",
    "trading competition prize pool announcement",
    "cashback promotion fintech app",
    "referral program reward crypto",
    "airdrop campaign points program",
    "welcome bonus sportsbook new users",
    "staking rewards promotion",
]

# Industry -> crawl priority (1=high, 2=medium, 3=low)
INDUSTRY_PRIORITY: dict[str, int] = {
    "crypto_exchange": 1,
    "sportsbook": 1,
    "prediction_market": 1,
    "trading_platform": 1,
    "fintech": 1,
    "wallet": 1,
    "aggregator": 2,
    "startup": 2,
    "gaming": 2,
    "investment_tools": 2,
    "blog": 3,
    "personal": 3,
    "unknown": 3,
}

# Priority -> recrawl interval (hours)
PRIORITY_RECRAWL_HOURS: dict[int, int] = {1: 6, 2: 24, 3: 72}
