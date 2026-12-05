"""InsightForge AI — Data Health Score & Agents Status Routers"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Dataset
from services.data_service import storage_service, data_analysis_service
from schemas.schemas import DataHealthScore

router = APIRouter()


@router.get("/{dataset_id}", response_model=DataHealthScore)
async def get_health_score(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get or recompute the data health score for a dataset."""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Return cached if available
    if dataset.health_details:
        return DataHealthScore(**dataset.health_details)

    # Recompute
    df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
    health = data_analysis_service.compute_health_score(df)

    # Cache it
    dataset.health_score = health["overall_score"]
    dataset.health_details = health
    await db.flush()

    return DataHealthScore(**health)
