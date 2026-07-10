"""GraphQL API (strawberry) mounted at /graphql - mirrors the core REST reads."""
import uuid
from datetime import date, datetime

import strawberry
from sqlalchemy import select
from strawberry.fastapi import GraphQLRouter
from strawberry.types import Info

from app.core.db import AsyncSessionLocal
from app.models import Campaign as CampaignModel
from app.models import Platform as PlatformModel


@strawberry.type
class Platform:
    id: uuid.UUID
    domain: str
    name: str
    industry: str
    country: str | None
    trust_score: float
    risk_score: float
    campaign_count: int
    avg_reward_usd: float | None


@strawberry.type
class Campaign:
    id: uuid.UUID
    name: str
    campaign_type: str
    summary: str | None
    url: str
    reward_text: str | None
    reward_value_usd: float | None
    deposit_min_usd: float | None
    kyc_required: bool | None
    start_date: date | None
    end_date: date | None
    roi_percent: float | None
    roi_rating: str | None
    quality_score: float | None
    confidence: float
    status: str
    first_seen_at: datetime

    @strawberry.field
    async def platform(self) -> Platform | None:
        async with AsyncSessionLocal() as session:
            campaign = await session.get(CampaignModel, self.id)
            if campaign is None or campaign.platform is None:
                return None
            return _platform(campaign.platform)


def _platform(p: PlatformModel) -> Platform:
    return Platform(
        id=p.id, domain=p.domain, name=p.name, industry=p.industry, country=p.country,
        trust_score=p.trust_score, risk_score=p.risk_score, campaign_count=p.campaign_count,
        avg_reward_usd=p.avg_reward_usd,
    )


def _campaign(c: CampaignModel) -> Campaign:
    return Campaign(
        id=c.id, name=c.name, campaign_type=c.campaign_type, summary=c.summary, url=c.url,
        reward_text=c.reward_text, reward_value_usd=c.reward_value_usd,
        deposit_min_usd=c.deposit_min_usd, kyc_required=c.kyc_required,
        start_date=c.start_date, end_date=c.end_date, roi_percent=c.roi_percent,
        roi_rating=c.roi_rating, quality_score=c.quality_score, confidence=c.confidence,
        status=c.status, first_seen_at=c.first_seen_at,
    )


@strawberry.type
class Query:
    @strawberry.field
    async def campaigns(
        self,
        info: Info,
        status: str = "active",
        campaign_type: str | None = None,
        min_quality: float | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> list[Campaign]:
        async with AsyncSessionLocal() as session:
            query = select(CampaignModel)
            if status != "all":
                query = query.where(CampaignModel.status == status)
            if campaign_type:
                query = query.where(CampaignModel.campaign_type == campaign_type)
            if min_quality is not None:
                query = query.where(CampaignModel.quality_score >= min_quality)
            query = (
                query.order_by(CampaignModel.quality_score.desc().nulls_last())
                .offset(offset)
                .limit(min(limit, 100))
            )
            rows = (await session.scalars(query)).all()
            return [_campaign(c) for c in rows]

    @strawberry.field
    async def campaign(self, info: Info, id: uuid.UUID) -> Campaign | None:
        async with AsyncSessionLocal() as session:
            c = await session.get(CampaignModel, id)
            return _campaign(c) if c else None

    @strawberry.field
    async def platforms(self, info: Info, limit: int = 50) -> list[Platform]:
        async with AsyncSessionLocal() as session:
            rows = (
                await session.scalars(
                    select(PlatformModel)
                    .order_by(PlatformModel.campaign_count.desc())
                    .limit(min(limit, 200))
                )
            ).all()
            return [_platform(p) for p in rows]


schema = strawberry.Schema(query=Query)
graphql_router = GraphQLRouter(schema)
