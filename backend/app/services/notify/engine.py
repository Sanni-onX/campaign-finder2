"""Notification engine.

emit() records notification rows (one per enabled channel) for an event;
dispatch_pending() actually sends them. Splitting record/send keeps event
production transactional with campaign writes and makes delivery retryable.

Events: new_campaign, campaign_updated, ending_soon, reward_increased,
deposit_lowered, region_added.
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import get_logger
from app.core.metrics import NOTIFICATIONS_SENT
from app.models import Campaign, Notification
from app.services.notify import channels

log = get_logger(__name__)

EVENT_TITLES = {
    "new_campaign": "🆕 New campaign",
    "campaign_updated": "✏️ Campaign updated",
    "ending_soon": "⏳ Ending soon",
    "reward_increased": "📈 Reward increased",
    "deposit_lowered": "📉 Deposit lowered",
    "region_added": "🌍 New region supported",
}


def render_message(event_type: str, campaign: Campaign) -> str:
    title = EVENT_TITLES.get(event_type, event_type)
    parts = [f"{title}: {campaign.name}"]
    if campaign.platform and campaign.platform.name:
        parts.append(f"Platform: {campaign.platform.name}")
    if campaign.reward_text:
        parts.append(f"Reward: {campaign.reward_text}")
    if campaign.deposit_min_usd:
        parts.append(f"Min deposit: ${campaign.deposit_min_usd:g}")
    if campaign.roi_rating:
        parts.append(f"ROI: {campaign.roi_rating} ({campaign.roi_percent or 0:g}%)")
    if campaign.quality_score is not None:
        parts.append(f"Quality: {campaign.quality_score:g}/100")
    if campaign.end_date:
        parts.append(f"Ends: {campaign.end_date.isoformat()}")
    parts.append(campaign.url)
    return "\n".join(parts)


def _campaign_payload(event_type: str, campaign: Campaign) -> dict:
    return {
        "event": event_type,
        "campaign_id": str(campaign.id),
        "name": campaign.name,
        "platform": campaign.platform.name if campaign.platform else None,
        "campaign_type": campaign.campaign_type,
        "reward_text": campaign.reward_text,
        "reward_value_usd": campaign.reward_value_usd,
        "deposit_min_usd": campaign.deposit_min_usd,
        "roi_rating": campaign.roi_rating,
        "quality_score": campaign.quality_score,
        "end_date": campaign.end_date.isoformat() if campaign.end_date else None,
        "url": campaign.url,
    }


def enabled_channels() -> list[str]:
    s = get_settings()
    out = []
    if s.telegram_bot_token and s.telegram_chat_id:
        out.append("telegram")
    if s.discord_webhook_url:
        out.append("discord")
    if s.webhook_url_list:
        out.append("webhook")
    return out


def emit(session: Session, event_type: str, campaign: Campaign) -> int:
    """Queue notifications for an event. Quality gate applies to new campaigns
    only - changes to already-notified campaigns always go out."""
    s = get_settings()
    if event_type == "new_campaign" and (campaign.quality_score or 0) < s.notify_min_quality_score:
        return 0

    payload = _campaign_payload(event_type, campaign)
    count = 0
    for channel in enabled_channels():
        session.add(Notification(
            campaign_id=campaign.id,
            event_type=event_type,
            channel=channel,
            payload=payload,
        ))
        count += 1
    return count


def dispatch_pending(session: Session, limit: int = 100) -> int:
    """Send queued notifications. Called by the notify worker."""
    s = get_settings()
    pending = session.scalars(
        select(Notification)
        .where(Notification.status == "pending")
        .order_by(Notification.created_at)
        .limit(limit)
    ).all()

    sent = 0
    for notif in pending:
        campaign = session.get(Campaign, notif.campaign_id) if notif.campaign_id else None
        text = render_message(notif.event_type, campaign) if campaign else str(notif.payload)
        try:
            if notif.channel == "telegram":
                channels.send_telegram(text)
            elif notif.channel == "discord":
                channels.send_discord(text)
            elif notif.channel == "email" and notif.payload.get("to"):
                channels.send_email(text.split("\n", 1)[0], text, notif.payload["to"])
            elif notif.channel == "webhook":
                for url in s.webhook_url_list:
                    channels.send_webhook(url, notif.payload)
            else:
                notif.status = "failed"
                notif.error = f"unknown or unconfigured channel {notif.channel}"
                NOTIFICATIONS_SENT.labels(channel=notif.channel, status="failed").inc()
                continue
            notif.status = "sent"
            notif.sent_at = datetime.utcnow()
            NOTIFICATIONS_SENT.labels(channel=notif.channel, status="sent").inc()
            sent += 1
        except channels.ChannelError as e:
            notif.status = "failed"
            notif.error = str(e)[:500]
            NOTIFICATIONS_SENT.labels(channel=notif.channel, status="failed").inc()
            log.warning("notification_failed", channel=notif.channel, error=str(e))
    return sent
