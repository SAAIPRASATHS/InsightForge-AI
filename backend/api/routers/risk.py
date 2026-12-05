"""InsightForge AI — Risk Radar Router"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Project, Dataset
from models.insight import Insight
from services.gemini_service import gemini_service

router = APIRouter()


@router.get("/{project_id}")
async def get_risk_radar(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get comprehensive risk assessment for a project."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Get insights for context
    insights_result = await db.execute(
        select(Insight).where(Insight.project_id == project_id).limit(20)
    )
    insights = insights_result.scalars().all()

    dataset_result = await db.execute(
        select(Dataset).where(Dataset.project_id == project_id)
    )
    datasets = dataset_result.scalars().all()

    stats = {
        "project_name": project.name,
        "dataset_count": len(datasets),
        "total_rows": sum(d.row_count or 0 for d in datasets),
        "health_scores": [d.health_score for d in datasets if d.health_score],
        "insights": [
            {"title": i.title, "type": i.insight_type, "severity": i.severity}
            for i in insights
        ],
    }

    risk_assessment = await gemini_service.generate_risk_assessment(stats)
    return risk_assessment
