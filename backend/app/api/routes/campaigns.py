"""GET /campaigns, GET /campaigns/:id, plus filters/sorting for the dashboard."""
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models import Campaign
from app.schemas.campaign import CampaignDetailOut, CampaignOut, PaginatedCampaigns

router = APIRouter(prefix="/campaigns", tags=["campaigns"])

SORTABLE = {
    "quality_score": Campaign.quality_score,
    "roi_percent": Campaign.roi_percent,
    "end_date": Campaign.end_date,
    "first_seen_at": Campaign.first_seen_at,
    "reward_value_usd": Campaign.reward_value_usd,
    "deposit_min_usd": Campaign.deposit_min_usd,
    "confidence": Campaign.confidence,
}


@router.get("", response_model=PaginatedCampaigns)
async def list_campaigns(
    session: AsyncSession = Depends(get_session),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    status: str = Query("active"),
    campaign_type: str | None = None,
    platform_id: uuid.UUID | None = None,
    country: str | None = Query(None, description="exclude campaigns geo-restricted for this country"),
    kyc_required: bool | None = None,
    deposit_max_usd: float | None = None,
    min_quality: float | None = None,
    min_confidence: float | None = None,
    roi_rating: str | None = None,
    reward_type: str | None = None,
    ending_within_days: int | None = Query(None, ge=1, le=365),
    sort_by: str = Query("quality_score"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
):
    query = select(Campaign)
    if status != "all":
        query = query.where(Campaign.status == status)
    if campaign_type:
        query = query.where(Campaign.campaign_type == campaign_type)
    if platform_id:
        query = query.where(Campaign.platform_id == platform_id)
    if kyc_required is not None:
        query = query.where(Campaign.kyc_required == kyc_required)
    if deposit_max_usd is not None:
        query = query.where(
            (Campaign.deposit_min_usd <= deposit_max_usd) | (Campaign.deposit_min_usd.is_(None))
        )
    if min_quality is not None:
        query = query.where(Campaign.quality_score >= min_quality)
    if min_confidence is not None:
        query = query.where(Campaign.confidence >= min_confidence)
    if roi_rating:
        query = query.where(Campaign.roi_rating == roi_rating)
    if reward_type:
        query = query.where(Campaign.reward_type == reward_type)
    if ending_within_days:
        deadline = date.today() + timedelta(days=ending_within_days)
        query = query.where(Campaign.end_date.isnot(None), Campaign.end_date <= deadline)
    if country:
        query = query.where(~Campaign.geo_restrictions.contains([country]))

    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0

    sort_col = SORTABLE.get(sort_by, Campaign.quality_score)
    order = sort_col.desc().nulls_last() if sort_dir == "desc" else sort_col.asc().nulls_last()
    query = query.order_by(order).offset((page - 1) * page_size).limit(page_size)

    items = (await session.scalars(query)).all()
    return PaginatedCampaigns(
        items=[CampaignOut.model_validate(c) for c in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{campaign_id}", response_model=CampaignDetailOut)
async def get_campaign(campaign_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(404, "campaign not found")
    return CampaignDetailOut.model_validate(campaign)


@router.get("/{campaign_id}/history")
async def get_campaign_history(campaign_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    from app.models import CampaignHistory

    rows = (
        await session.scalars(
            select(CampaignHistory)
            .where(CampaignHistory.campaign_id == campaign_id)
            .order_by(CampaignHistory.created_at.desc())
            .limit(100)
        )
    ).all()
    return [
        {
            "change_type": r.change_type,
            "old_value": r.old_value,
            "new_value": r.new_value,
            "created_at": r.created_at,
        }
        for r in rows
    ]
