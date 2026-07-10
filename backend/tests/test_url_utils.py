"""URL normalization and heuristics tests."""
from app.services.crawler.url_utils import (
    get_domain,
    is_crawlable,
    is_interesting_path,
    normalize_url,
)


def test_strips_tracking_params():
    url = "https://Example.com/promo?utm_source=x&utm_medium=y&id=5"
    assert normalize_url(url) == "https://example.com/promo?id=5"


def test_strips_fragment_and_trailing_slash():
    assert normalize_url("https://example.com/promo/#section") == "https://example.com/promo"


def test_resolves_relative():
    assert normalize_url("/bonus", base="https://example.com/page") == "https://example.com/bonus"


def test_rejects_non_http():
    assert normalize_url("mailto:a@b.com") is None
    assert normalize_url("javascript:void(0)") is None


def test_sorted_query_params_stable():
    a = normalize_url("https://x.com/p?b=2&a=1")
    b = normalize_url("https://x.com/p?a=1&b=2")
    assert a == b


def test_get_domain():
    assert get_domain("https://promo.sub.example.co.uk/x") == "example.co.uk"
    assert get_domain("https://www.binance.com/en") == "binance.com"


def test_interesting_paths():
    assert is_interesting_path("https://x.com/promotions")
    assert is_interesting_path("https://x.com/en/bonus")
    assert is_interesting_path("https://x.com/rewards/summer")
    assert not is_interesting_path("https://x.com/pricing")


def test_boring_urls_not_crawlable():
    assert not is_crawlable("https://x.com/logo.png")
    assert not is_crawlable("https://x.com/login")
    assert not is_crawlable("https://x.com/privacy")
    assert is_crawlable("https://x.com/promotions")
