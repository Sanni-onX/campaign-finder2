"""Platform intelligence: rolling per-platform stats and trust scoring.

Trust grows slowly with observed, consistent campaign activity and decays
with negative feedback (scam reports). Bounded [0.05, 0.95] so no platform is
ever fully trusted or fully condemned automatically.
"""
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Campaign, Feedback, Platform


def refresh_platform_stats(session: Session, platform: Platform) -> None:
    stats = session.execute(
        select(
            func.count(Campaign.id),
            func.avg(Campaign.reward_value_usd),
            func.min(Campaign.first_seen_at),
        ).where(Campaign.platform_id == platform.id)
    ).one()
    count, avg_reward, first_campaign_at = stats

    platform.campaign_count = count or 0
    platform.avg_reward_usd = round(float(avg_reward), 2) if avg_reward is not None else None

    if first_campaign_at and count:
        months = max((datetime.utcnow() - first_campaign_at.replace(tzinfo=None)).days / 30.0, 1.0)
        platform.campaign_frequency_per_month = round(count / months, 2)

    scam_reports = session.scalar(
        select(func.count(Feedback.id))
        .join(Campaign, Feedback.campaign_id == Campaign.id)
        .where(Campaign.platform_id == platform.id, Feedback.kind == "scam")
    ) or 0

    # trust: base 0.5, +0.02 per campaign up to +0.3, -0.1 per scam report
    trust = 0.5 + min(platform.campaign_count * 0.02, 0.3) - scam_reports * 0.1
    platform.trust_score = round(max(0.05, min(0.95, trust)), 3)
    platform.risk_score = round(1.0 - platform.trust_score, 3)

    # popularity: recent activity share (campaigns in the last 30 days)
    recent = session.scalar(
        select(func.count(Campaign.id)).where(
            Campaign.platform_id == platform.id,
            Campaign.first_seen_at >= datetime.utcnow() - timedelta(days=30),
        )
    ) or 0
    platform.popularity = round(min(recent / 10.0, 1.0), 3)
