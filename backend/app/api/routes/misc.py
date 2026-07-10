"""GET /search, GET /stats, POST /feedback, GET /feed.rss"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models import Campaign, Feedback, LLMUsage, Page, Platform
from app.schemas.campaign import CampaignOut, FeedbackIn, StatsOut

router = APIRouter(tags=["misc"])


@router.get("/search", response_model=list[CampaignOut])
async def search(
    q: str = Query(..., min_length=2, max_length=120),
    limit: int = Query(25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """Trigram/ILIKE search across campaign names, summaries and platform names."""
    pattern = f"%{q}%"
    query = (
        select(Campaign)
        .join(Platform, Campaign.platform_id == Platform.id)
        .where(
            or_(
                Campaign.name.ilike(pattern),
                Campaign.summary.ilike(pattern),
                Platform.name.ilike(pattern),
                Platform.domain.ilike(pattern),
            )
        )
        .order_by(Campaign.quality_score.desc().nulls_last())
        .limit(limit)
    )
    campaigns = (await session.scalars(query)).all()
    return [CampaignOut.model_validate(c) for c in campaigns]


@router.get("/stats", response_model=StatsOut)
async def stats(session: AsyncSession = Depends(get_session)):
    now = datetime.utcnow()
    total = await session.scalar(select(func.count(Campaign.id))) or 0
    active = await session.scalar(
        select(func.count(Campaign.id)).where(Campaign.status == "active")
    ) or 0
    platforms = await session.scalar(select(func.count(Platform.id))) or 0

    by_type_rows = await session.execute(
        select(Campaign.campaign_type, func.count(Campaign.id))
        .where(Campaign.status == "active")
        .group_by(Campaign.campaign_type)
    )
    by_rating_rows = await session.execute(
        select(Campaign.roi_rating, func.count(Campaign.id))
        .where(Campaign.status == "active", Campaign.roi_rating.isnot(None))
        .group_by(Campaign.roi_rating)
    )
    new_week = await session.scalar(
        select(func.count(Campaign.id)).where(Campaign.first_seen_at >= now - timedelta(days=7))
    ) or 0
    ending = await session.scalar(
        select(func.count(Campaign.id)).where(
            Campaign.status == "active",
            Campaign.end_date.isnot(None),
            Campaign.end_date <= (now + timedelta(days=7)).date(),
        )
    ) or 0
    avg_quality = await session.scalar(
        select(func.avg(Campaign.quality_score)).where(Campaign.status == "active")
    )
    llm_cost = await session.scalar(
        select(func.coalesce(func.sum(LLMUsage.cost_usd), 0.0)).where(
            LLMUsage.created_at >= now - timedelta(days=30)
        )
    ) or 0.0
    crawled_24h = await session.scalar(
        select(func.count(Page.id)).where(Page.last_crawled_at >= now - timedelta(hours=24))
    ) or 0

    return StatsOut(
        total_campaigns=total,
        active_campaigns=active,
        total_platforms=platforms,
        campaigns_by_type=dict(by_type_rows.all()),
        campaigns_by_rating=dict(by_rating_rows.all()),
        new_last_7_days=new_week,
        ending_soon_7_days=ending,
        avg_quality_score=round(float(avg_quality), 1) if avg_quality is not None else None,
        llm_cost_last_30_days=round(float(llm_cost), 4),
        pages_crawled_last_24h=crawled_24h,
    )


@router.post("/feedback", status_code=201)
async def submit_feedback(body: FeedbackIn, session: AsyncSession = Depends(get_session)):
    session.add(Feedback(campaign_id=body.campaign_id, kind=body.kind, comment=body.comment))
    await session.commit()
    return {"status": "recorded"}


@router.get("/feed.rss")
async def rss_feed(session: AsyncSession = Depends(get_session)):
    """RSS notification channel: latest high-quality active campaigns."""
    campaigns = (
        await session.scalars(
            select(Campaign)
            .where(Campaign.status == "active")
            .order_by(Campaign.first_seen_at.desc())
            .limit(50)
        )
    ).all()

    def escape(text: str) -> str:
        return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    items = []
    for c in campaigns:
        desc = escape(
            f"{c.summary or ''} Reward: {c.reward_text or 'n/a'}. "
            f"Quality: {c.quality_score or 'n/a'}/100. ROI: {c.roi_rating or 'n/a'}."
        )
        items.append(
            f"<item><title>{escape(c.name)}</title><link>{escape(c.url)}</link>"
            f"<guid isPermaLink=\"false\">{c.id}</guid>"
            f"<pubDate>{c.first_seen_at.strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate>"
            f"<description>{desc}</description></item>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
        "<title>Campaign Intelligence Feed</title>"
        "<link>http://localhost:8000/feed.rss</link>"
        "<description>Newly discovered promotional campaigns</description>"
        + "".join(items)
        + "</channel></rss>"
    )
    return Response(content=xml, media_type="application/rss+xml")
