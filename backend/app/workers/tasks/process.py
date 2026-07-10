"""Processing tasks: the filter pipeline between a crawled page and a campaign.

process_page:   clean text -> rule engine -> regex -> detector
                -> DISCARD | DETERMINISTIC ingest | enqueue llm_extract_page
llm_extract_page: budget-gated LLM extraction on the dedicated `llm` queue.
"""
from app.core.db import worker_session
from app.core.logging import get_logger
from app.models import Page, PageSnapshot
from app.services.detector.detector import Decision, detect
from app.services.discovery import service as discovery_service
from app.services.extraction.regex_extractor import build_draft, extract_signals
from app.services.ingest import ingest_extraction
from app.services.llm.router import (
    AllProvidersFailedError,
    BudgetExceededError,
    extract_with_fallback,
)
from app.services.rules.engine import score_page
from app.workers.celery_app import celery_app

log = get_logger(__name__)


@celery_app.task(bind=True, max_retries=2, default_retry_delay=60)
def process_page(self, page_id: int, snapshot_id: int):
    with worker_session() as session:
        page = session.get(Page, page_id)
        snapshot = session.get(PageSnapshot, snapshot_id)
        if page is None or snapshot is None:
            return "missing"

        rule_result = score_page(snapshot.cleaned_text, url=page.url, title=snapshot.title)
        page.rule_score = rule_result.confidence

        signals = extract_signals(snapshot.cleaned_text)
        draft = build_draft(snapshot.cleaned_text, snapshot.title, page.url, signals)
        detection = detect(rule_result, signals, draft)

        log.info(
            "page_detected",
            url=page.url,
            decision=detection.decision.value,
            confidence=round(rule_result.confidence, 3),
            reason=detection.reason,
        )

        if detection.decision == Decision.DISCARD:
            page.status = "irrelevant" if rule_result.confidence < 0.2 else "crawled"
            return "discarded"

        if detection.decision == Decision.DETERMINISTIC:
            platform = discovery_service.ensure_platform(session, page.url)
            campaign = ingest_extraction(
                session,
                platform,
                detection.draft,
                url=page.url,
                page_id=page.id,
                extraction_method="deterministic",
            )
            return "deterministic" if campaign else "rejected"

    # Decision.LLM: hop to the budget/rate-limited llm queue
    keyword_hints = sorted(rule_result.matched_positive, key=rule_result.matched_positive.get,
                           reverse=True)[:10]
    llm_extract_page.delay(page_id, snapshot_id, keyword_hints)
    return "queued_llm"


@celery_app.task(bind=True, max_retries=3, retry_backoff=120, retry_backoff_max=1800)
def llm_extract_page(self, page_id: int, snapshot_id: int, keyword_hints: list[str] | None = None):
    with worker_session() as session:
        page = session.get(Page, page_id)
        snapshot = session.get(PageSnapshot, snapshot_id)
        if page is None or snapshot is None:
            return "missing"

        signals = extract_signals(snapshot.cleaned_text)
        draft = build_draft(snapshot.cleaned_text, snapshot.title, page.url, signals)
        context = {
            "url": page.url,
            "title": snapshot.title,
            "keyword_hints": keyword_hints or [],
            "draft": draft.model_dump(exclude_none=True, mode="json"),
        }

        try:
            extraction, provider = extract_with_fallback(
                snapshot.cleaned_text, context, session=session, page_id=page.id
            )
        except BudgetExceededError:
            # budget resets at midnight; retry a few hours later
            raise self.retry(countdown=4 * 3600, max_retries=2)
        except AllProvidersFailedError as e:
            log.error("llm_all_providers_failed", url=page.url, error=str(e))
            # graceful degradation: fall back to the deterministic draft
            if draft.completeness() >= 0.5:
                draft.confidence = 0.4
                extraction, provider = draft, None
            else:
                return "llm_failed"

        platform = discovery_service.ensure_platform(session, page.url)
        campaign = ingest_extraction(
            session,
            platform,
            extraction,
            url=page.url,
            page_id=page.id,
            extraction_method="llm" if provider else "deterministic",
            llm_provider=provider,
        )
        return "ingested" if campaign else "rejected"
