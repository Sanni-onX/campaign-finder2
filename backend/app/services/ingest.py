"""Ingest: extraction -> deduped, scored, history-tracked campaign row.

This is the single write path for campaigns. It:
1. finds duplicates (exact + fuzzy)
2. computes ROI, risk, quality
3. inserts or updates, recording diffs in campaign_history
4. refreshes platform intelligence
5. emits notification events (new_campaign / reward_increased / ...)
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.core.metrics import CAMPAIGNS_CREATED, CAMPAIGNS_UPDATED, DEDUP_MERGED
from app.models import Campaign, CampaignHistory, Platform
from app.schemas.extraction import CAMPAIGN_TYPES, CampaignExtraction
from app.services.dedup.dedup import compute_dedup_key, find_duplicate
from app.services.notify.engine import emit
from app.services.platform_intel.service import refresh_platform_stats
from app.services.quality.score import compute_quality_score
from app.services.roi.engine import evaluate

log = get_logger(__name__)


def _valid_type(campaign_type: str | None) -> str:
    return campaign_type if campaign_type in CAMPAIGN_TYPES else "other"


def _apply_extraction(campaign: Campaign, ex: CampaignExtraction) -> None:
    campaign.name = (ex.campaign_name or campaign.name or "Unnamed campaign")[:300]
    campaign.campaign_type = _valid_type(ex.campaign_type)
    campaign.summary = ex.summary or campaign.summary
    campaign.action_required = ex.action_required or campaign.action_required
    campaign.reward_text = ex.reward_text or campaign.reward_text
    campaign.reward_value_usd = ex.reward_value_usd if ex.reward_value_usd is not None else campaign.reward_value_usd
    campaign.reward_currency = ex.reward_currency or campaign.reward_currency
    campaign.reward_type = ex.reward_type or campaign.reward_type
    campaign.deposit_required = ex.deposit_required if ex.deposit_required is not None else campaign.deposit_required
    campaign.deposit_min_usd = ex.deposit_min_usd if ex.deposit_min_usd is not None else campaign.deposit_min_usd
    campaign.minimum_trade_usd = ex.minimum_trade_usd if ex.minimum_trade_usd is not None else campaign.minimum_trade_usd
    campaign.minimum_volume_usd = ex.minimum_volume_usd if ex.minimum_volume_usd is not None else campaign.minimum_volume_usd
    campaign.kyc_required = ex.kyc_required if ex.kyc_required is not None else campaign.kyc_required
    campaign.geo_restrictions = ex.geo_restrictions or campaign.geo_restrictions
    campaign.start_date = ex.start_date or campaign.start_date
    campaign.end_date = ex.end_date or campaign.end_date
    campaign.estimated_time_hours = ex.estimated_time_hours if ex.estimated_time_hours is not None else campaign.estimated_time_hours
    campaign.difficulty = ex.difficulty or campaign.difficulty
    campaign.lockup_days = ex.lockup_days if ex.lockup_days is not None else campaign.lockup_days
    campaign.withdrawal_restrictions = ex.withdrawal_restrictions or campaign.withdrawal_restrictions
    campaign.confidence = max(campaign.confidence or 0.0, ex.confidence)


def _score(campaign: Campaign, ex: CampaignExtraction, platform: Platform) -> None:
    roi = evaluate(ex, platform_risk=platform.risk_score)
    campaign.roi_percent = roi.roi_percent
    campaign.roi_rating = roi.rating
    campaign.estimated_profit_usd = roi.estimated_profit_usd
    campaign.risk_score = roi.risk_score
    campaign.quality_score = compute_quality_score(ex, roi, platform_trust=platform.trust_score)


def _diff_events(session: Session, campaign: Campaign, old: dict) -> list[str]:
    """Compare pre/post values and record history + return event names."""
    events: list[str] = []

    def track(field: str, event: str | None, better) -> None:
        new_value = getattr(campaign, field)
        old_value = old.get(field)
        if new_value is None or old_value is None or new_value == old_value:
            return
        session.add(CampaignHistory(
            campaign_id=campaign.id,
            change_type=event or "updated",
            old_value={field: _json_safe(old_value)},
            new_value={field: _json_safe(new_value)},
        ))
        if event and better(new_value, old_value):
            events.append(event)

    track("reward_value_usd", "reward_increased", lambda n, o: n > o)
    track("deposit_min_usd", "deposit_lowered", lambda n, o: n < o)
    track("end_date", None, lambda n, o: False)
    track("geo_restrictions", "region_added", lambda n, o: len(n) < len(o))
    return events


def _json_safe(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def ingest_extraction(
    session: Session,
    platform: Platform,
    extraction: CampaignExtraction,
    url: str,
    page_id: int | None,
    extraction_method: str,
    llm_provider: str | None = None,
) -> Campaign | None:
    """Returns the campaign row (new or updated), or None if rejected."""
    if extraction.confidence < 0.2:
        log.info("ingest_rejected_low_confidence", url=url, confidence=extraction.confidence)
        return None
    if not (extraction.campaign_name or extraction.reward_text or extraction.reward_value_usd):
        log.info("ingest_rejected_empty", url=url)
        return None

    existing = find_duplicate(session, platform.id, platform.domain, extraction)

    if existing is not None:
        old = {
            "reward_value_usd": existing.reward_value_usd,
            "deposit_min_usd": existing.deposit_min_usd,
            "end_date": existing.end_date,
            "geo_restrictions": existing.geo_restrictions,
        }
        _apply_extraction(existing, extraction)
        _score(existing, extraction, platform)
        existing.last_seen_at = datetime.utcnow()
        if extraction_method == "llm":
            existing.extraction_method = "hybrid" if existing.extraction_method == "deterministic" else "llm"
            existing.llm_provider = llm_provider or existing.llm_provider

        events = _diff_events(session, existing, old)
        DEDUP_MERGED.inc()
        CAMPAIGNS_UPDATED.inc()
        for event in events:
            emit(session, event, existing)
        refresh_platform_stats(session, platform)
        return existing

    campaign = Campaign(
        platform_id=platform.id,
        source_page_id=page_id,
        dedup_key=compute_dedup_key(platform.domain, extraction),
        name=(extraction.campaign_name or "Unnamed campaign")[:300],
        url=url,
        extraction_method=extraction_method,
        llm_provider=llm_provider,
    )
    _apply_extraction(campaign, extraction)
    _score(campaign, extraction, platform)
    session.add(campaign)
    session.flush()  # get campaign.id for history/notifications

    session.add(CampaignHistory(campaign_id=campaign.id, change_type="created",
                                new_value={"name": campaign.name}))
    CAMPAIGNS_CREATED.labels(campaign_type=campaign.campaign_type).inc()
    emit(session, "new_campaign", campaign)
    refresh_platform_stats(session, platform)
    log.info("campaign_created", name=campaign.name, platform=platform.domain,
             method=extraction_method, quality=campaign.quality_score)
    return campaign
