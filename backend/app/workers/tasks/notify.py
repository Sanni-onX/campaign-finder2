"""Notification tasks: dispatch queue + daily lifecycle sweep."""
from datetime import date, timedelta

from sqlalchemy import select

from app.core.db import worker_session
from app.core.logging import get_logger
from app.models import Campaign, CampaignHistory
from app.services.notify.engine import dispatch_pending, emit
from app.workers.celery_app import celery_app

log = get_logger(__name__)

ENDING_SOON_DAYS = 3


@celery_app.task(bind=True, max_retries=2, default_retry_delay=30)
def dispatch_notifications(self):
    with worker_session() as session:
        sent = dispatch_pending(session)
    return sent


@celery_app.task
def expire_and_alert_ending():
    """Daily sweep: expire past-deadline campaigns; alert on those ending soon."""
    today = date.today()
    soon = today + timedelta(days=ENDING_SOON_DAYS)
    expired = alerted = 0

    with worker_session() as session:
        past = session.scalars(
            select(Campaign).where(Campaign.status == "active", Campaign.end_date < today)
        ).all()
        for campaign in past:
            campaign.status = "expired"
            session.add(CampaignHistory(campaign_id=campaign.id, change_type="expired",
                                        new_value={"end_date": campaign.end_date.isoformat()}))
            expired += 1

        ending = session.scalars(
            select(Campaign).where(
                Campaign.status == "active",
                Campaign.end_date >= today,
                Campaign.end_date <= soon,
            )
        ).all()
        for campaign in ending:
            already = session.scalar(
                select(CampaignHistory.id).where(
                    CampaignHistory.campaign_id == campaign.id,
                    CampaignHistory.change_type == "ending_soon",
                )
            )
            if already:
                continue
            session.add(CampaignHistory(campaign_id=campaign.id, change_type="ending_soon",
                                        new_value={"end_date": campaign.end_date.isoformat()}))
            emit(session, "ending_soon", campaign)
            alerted += 1

    log.info("lifecycle_sweep_done", expired=expired, ending_soon=alerted)
    return {"expired": expired, "ending_soon": alerted}
