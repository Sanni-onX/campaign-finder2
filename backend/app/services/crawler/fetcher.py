"""Page fetching: httpx first (cheap), Playwright fallback for JS-rendered pages.

Design decisions:
- UA rotation and optional proxy rotation on every request.
- Retries with exponential backoff live in the Celery task (visible, resumable),
  so fetch_* raise FetchError instead of retrying internally.
- A page "needs JS" when the static HTML has almost no text but plenty of
  script tags - the classic SPA shell signature.
"""
import random
import time
from dataclasses import dataclass

import httpx

from app.config import get_settings
from app.core.metrics import CRAWL_DURATION, PAGES_CRAWLED


class FetchError(Exception):
    def __init__(self, message: str, status_code: int | None = None, retryable: bool = True):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass
class FetchResult:
    url: str            # final URL after redirects
    html: str
    status_code: int
    fetched_with: str   # httpx | playwright


def _pick_user_agent() -> str:
    return random.choice(get_settings().user_agent_list)


def _pick_proxy() -> str | None:
    proxies = get_settings().proxy_list
    return random.choice(proxies) if proxies else None


def looks_like_spa_shell(html: str) -> bool:
    """Static HTML with nearly no visible text but heavy script usage."""
    lower = html.lower()
    script_count = lower.count("<script")
    # crude text estimate: strip tags is expensive; body length heuristic is enough here
    body_start = lower.find("<body")
    visible = html[body_start:] if body_start >= 0 else html
    import re

    text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>", " ", visible)
    text_len = len(text.split())
    return script_count >= 3 and text_len < 60


def fetch_static(url: str) -> FetchResult:
    settings = get_settings()
    headers = {
        "User-Agent": _pick_user_agent(),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    proxy = _pick_proxy()
    start = time.monotonic()
    try:
        with httpx.Client(
            headers=headers,
            timeout=settings.crawler_timeout_seconds,
            follow_redirects=True,
            proxy=proxy,
        ) as client:
            resp = client.get(url)
    except httpx.TimeoutException as e:
        raise FetchError(f"timeout: {e}") from e
    except httpx.HTTPError as e:
        raise FetchError(f"http error: {e}") from e
    finally:
        CRAWL_DURATION.labels(fetcher="httpx").observe(time.monotonic() - start)

    if resp.status_code == 429:
        raise FetchError("rate limited", status_code=429, retryable=True)
    if resp.status_code >= 500:
        raise FetchError(f"server error {resp.status_code}", status_code=resp.status_code, retryable=True)
    if resp.status_code >= 400:
        PAGES_CRAWLED.labels(fetcher="httpx", status=str(resp.status_code)).inc()
        raise FetchError(f"client error {resp.status_code}", status_code=resp.status_code, retryable=False)

    content_type = resp.headers.get("content-type", "")
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        raise FetchError(f"not html: {content_type}", status_code=resp.status_code, retryable=False)

    PAGES_CRAWLED.labels(fetcher="httpx", status="200").inc()
    return FetchResult(url=str(resp.url), html=resp.text, status_code=resp.status_code, fetched_with="httpx")


def fetch_rendered(url: str) -> FetchResult:
    """Playwright chromium render for SPA/JS-heavy pages."""
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    settings = get_settings()
    proxy = _pick_proxy()
    start = time.monotonic()
    try:
        with sync_playwright() as pw:
            launch_kwargs: dict = {"headless": True}
            if proxy:
                launch_kwargs["proxy"] = {"server": proxy}
            browser = pw.chromium.launch(**launch_kwargs)
            try:
                context = browser.new_context(
                    user_agent=_pick_user_agent(),
                    viewport={"width": 1366, "height": 900},
                    locale="en-US",
                )
                page = context.new_page()
                # block heavy resources - we only need the DOM
                page.route(
                    "**/*",
                    lambda route: route.abort()
                    if route.request.resource_type in ("image", "media", "font")
                    else route.continue_(),
                )
                resp = page.goto(url, timeout=settings.crawler_timeout_seconds * 1000, wait_until="domcontentloaded")
                page.wait_for_timeout(2500)  # let hydration finish
                html = page.content()
                status = resp.status if resp else 200
                final_url = page.url
            finally:
                browser.close()
    except PlaywrightError as e:
        raise FetchError(f"playwright: {e}") from e
    finally:
        CRAWL_DURATION.labels(fetcher="playwright").observe(time.monotonic() - start)

    if status >= 400:
        PAGES_CRAWLED.labels(fetcher="playwright", status=str(status)).inc()
        raise FetchError(f"status {status}", status_code=status, retryable=status >= 500)

    PAGES_CRAWLED.labels(fetcher="playwright", status="200").inc()
    return FetchResult(url=final_url, html=html, status_code=status, fetched_with="playwright")


def fetch(url: str, force_js: bool = False) -> FetchResult:
    """Fetch a page, escalating to Playwright only when needed."""
    if force_js:
        return fetch_rendered(url)
    result = fetch_static(url)
    if looks_like_spa_shell(result.html):
        return fetch_rendered(url)
    return result
