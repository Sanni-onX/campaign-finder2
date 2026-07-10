"""GET /platforms, GET /platforms/:id"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.models import Campaign, Platform
from app.schemas.campaign import CampaignOut, PlatformOut

router = APIRouter(prefix="/platforms", tags=["platforms"])


@router.get("", response_model=list[PlatformOut])
async def list_platforms(
    session: AsyncSession = Depends(get_session),
    industry: str | None = None,
    min_trust: float | None = None,
    has_campaigns: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    query = select(Platform).order_by(Platform.campaign_count.desc(), Platform.trust_score.desc())
    if industry:
        query = query.where(Platform.industry == industry)
    if min_trust is not None:
        query = query.where(Platform.trust_score >= min_trust)
    if has_campaigns:
        query = query.where(Platform.campaign_count > 0)
    platforms = (await session.scalars(query.offset(offset).limit(limit))).all()
    return [PlatformOut.model_validate(p) for p in platforms]


@router.get("/{platform_id}", response_model=PlatformOut)
async def get_platform(platform_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    platform = await session.get(Platform, platform_id)
    if platform is None:
        raise HTTPException(404, "platform not found")
    return PlatformOut.model_validate(platform)


@router.get("/{platform_id}/campaigns", response_model=list[CampaignOut])
async def platform_campaigns(
    platform_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    status: str = "active",
):
    query = select(Campaign).where(Campaign.platform_id == platform_id)
    if status != "all":
        query = query.where(Campaign.status == status)
    campaigns = (await session.scalars(query.order_by(Campaign.quality_score.desc().nulls_last()))).all()
    return [CampaignOut.model_validate(c) for c in campaigns]
