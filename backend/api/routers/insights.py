"""InsightForge AI — Insights, ML, Forecasting, Anomaly, Chat, Risk, WhatIf, Health Score Routers"""

# ─── insights.py ──────────────────────────────────────────────────────────────
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.insight import Insight
from schemas.schemas import InsightResponse

router = APIRouter()


@router.get("/{project_id}", response_model=list[InsightResponse])
async def get_insights(
    project_id: int,
    insight_type: str = None,
    severity: str = None,
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Insight).where(Insight.project_id == project_id)
    if insight_type:
        query = query.where(Insight.insight_type == insight_type)
    if severity:
        query = query.where(Insight.severity == severity)
    query = query.order_by(Insight.impact_score.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{insight_id}/star")
async def toggle_star(
    insight_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Insight).where(Insight.id == insight_id))
    insight = result.scalar_one_or_none()
    if not insight:
        raise HTTPException(status_code=404, detail="Insight not found")
    insight.is_starred = not insight.is_starred
    await db.flush()
    return {"id": insight_id, "is_starred": insight.is_starred}
