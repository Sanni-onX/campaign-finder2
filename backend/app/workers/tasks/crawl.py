"""Crawl tasks: frontier draining and page fetching.

Politeness: a per-domain Redis lock throttles concurrent hits on one host.
Retries: exponential backoff via Celery autoretry, bounded by fail_count.
Change detection: unchanged content hash -> stop the pipeline right there.
"""
from datetime import datetime

from sqlalchemy import select

from app.config import get_settings
from app.core.db import worker_session
from app.core.logging import get_logger
from app.core.metrics import PAGES_SKIPPED_UNCHANGED
from app.core.redis import RATE_LIMIT_KEY, get_redis
from app.models import Page, PageSnapshot
from app.services.cleaner.cleaner import clean_html
from app.services.crawler import robots, url_utils
from app.services.crawler.fetcher import FetchError, fetch
from app.services.discovery import frontier, service as discovery_service
from app.workers.celery_app import celery_app

log = get_logger(__name__)

CRAWL_BATCH = 50
MAX_FAILS_BEFORE_BLOCK = 5


@celery_app.task
def drain_frontier():
    """Pop a batch from the frontier and fan out crawl tasks."""
    batch = frontier.pop_batch(CRAWL_BATCH)
    for url, priority, depth in batch:
        crawl_url.delay(url, priority, depth)
    return len(batch)


def _politeness_gate(url: str) -> bool:
    """Only one fetch per domain per crawl-delay window."""
    domain = url_utils.get_domain(url)
    settings = get_settings()
    delay = robots.crawl_delay(url, settings.user_agent_list[0])
    return bool(get_redis().set(RATE_LIMIT_KEY.format(domain), "1", nx=True, ex=max(int(delay), 1)))


@celery_app.task(
    bind=True,
    max_retries=3,
    autoretry_for=(FetchError,),
    retry_backoff=30,
    retry_backoff_max=600,
    retry_jitter=True,
)
def crawl_url(self, url: str, priority: int = 3, depth: int = 0):
    settings = get_settings()

    if not robots.is_allowed(url, settings.user_agent_list[0]):
        with worker_session() as session:
            page = session.scalar(select(Page).where(Page.url == url))
            if page:
                page.status = "blocked"
        log.info("crawl_blocked_by_robots", url=url)
        return "blocked"

    if not _politeness_gate(url):
        # domain busy: put it back and try later without burning a retry
        raise self.retry(countdown=10, max_retries=10)

    with worker_session() as session:
        page = session.scalar(select(Page).where(Page.url == url))
        if page is None:
            platform = discovery_service.ensure_platform(session, url)
            page = discovery_service.ensure_page(session, url, platform, depth)
            if page is None:
                return "invalid"

        try:
            result = fetch(url, force_js=page.needs_js or settings.crawler_render_js_default)
        except FetchError as e:
            page.fail_count += 1
            page.http_status = e.status_code
            if page.fail_count >= MAX_FAILS_BEFORE_BLOCK or not e.retryable:
                page.status = "failed"
                log.warning("crawl_failed_permanent", url=url, error=str(e))
                return "failed"
            raise  # -> celery autoretry with backoff

        cleaned = clean_html(result.html)
        page.http_status = result.status_code
        page.last_crawled_at = datetime.utcnow()
        page.needs_js = result.fetched_with == "playwright"
        page.fail_count = 0
        page.status = "crawled"

        # change detection: same content -> skip processing entirely
        if page.content_hash == cleaned.content_hash:
            PAGES_SKIPPED_UNCHANGED.inc()
            return "unchanged"
        page.content_hash = cleaned.content_hash

        snapshot = PageSnapshot(
            page_id=page.id,
            content_hash=cleaned.content_hash,
            cleaned_text=cleaned.text,
            title=cleaned.title,
            fetched_with=result.fetched_with,
            http_status=result.status_code,
        )
        session.add(snapshot)
        session.flush()

        # link-graph expansion
        discovery_service.expand_from_page(session, url, cleaned.links, depth)

        snapshot_id = snapshot.id
        page_id = page.id

    from app.workers.tasks.process import process_page

    process_page.delay(page_id, snapshot_id)
    return "crawled"
