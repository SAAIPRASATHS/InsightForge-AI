"""InsightForge AI — Agents Status Router"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Dataset, AgentRun
from schemas.schemas import PipelineStatus, AgentStatus

router = APIRouter()

AGENT_NAMES = [
    "data_cleaning",
    "understanding",
    "eda",
    "insight_detective",
    "business_consultant",
    "risk_detection",
]


@router.get("/{dataset_id}/status", response_model=PipelineStatus)
async def get_pipeline_status(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get live status of the multi-agent pipeline for a dataset."""
    ds_result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = ds_result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Build agent statuses based on dataset status
    if dataset.status == "ready":
        agents = [
            AgentStatus(
                agent_name=name,
                status="done",
                progress=100,
                result_summary="Completed",
                started_at=None,
                completed_at=None,
            )
            for name in AGENT_NAMES
        ]
        overall_progress = 100
        is_complete = True
    elif dataset.status == "processing":
        agents = [
            AgentStatus(
                agent_name=name,
                status="running" if i == 0 else "pending",
                progress=50 if i == 0 else 0,
                result_summary=None,
                started_at=None,
                completed_at=None,
            )
            for i, name in enumerate(AGENT_NAMES)
        ]
        overall_progress = 10
        is_complete = False
    elif dataset.status == "error":
        agents = [
            AgentStatus(
                agent_name=name,
                status="error",
                progress=0,
                result_summary="Pipeline failed",
                started_at=None,
                completed_at=None,
            )
            for name in AGENT_NAMES
        ]
        overall_progress = 0
        is_complete = False
    else:
        agents = [
            AgentStatus(
                agent_name=name,
                status="pending",
                progress=0,
                result_summary=None,
                started_at=None,
                completed_at=None,
            )
            for name in AGENT_NAMES
        ]
        overall_progress = 0
        is_complete = False

    return PipelineStatus(
        dataset_id=dataset_id,
        agents=agents,
        overall_progress=overall_progress,
        is_complete=is_complete,
    )
