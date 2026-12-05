"""InsightForge AI — Projects Router"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Project, Dataset, DatasetStatus
from models.insight import Insight
from models.ml_model import MLModel
from models.forecast import ForecastResult, Report

from schemas.schemas import ProjectCreate, ProjectUpdate, ProjectResponse

router = APIRouter()


@router.get("/{project_id}/dashboard")
async def get_project_dashboard(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Aggregate all real project metrics for the dashboard.
    Every number is sourced from the database — zero hardcoded values.
    """
    await _get_project_or_404(project_id, current_user.id, db)

    # ── Real counts from DB ───────────────────────────────────────────────────
    dataset_count = await db.scalar(
        select(func.count()).where(Dataset.project_id == project_id)
    ) or 0
    ready_dataset_count = await db.scalar(
        select(func.count()).where(
            Dataset.project_id == project_id,
            Dataset.status == DatasetStatus.READY
        )
    ) or 0
    insight_count = await db.scalar(
        select(func.count()).where(Insight.project_id == project_id)
    ) or 0
    model_count = await db.scalar(
        select(func.count()).where(MLModel.project_id == project_id)
    ) or 0
    forecast_count = await db.scalar(
        select(func.count()).where(ForecastResult.project_id == project_id)
    ) or 0
    report_count = await db.scalar(
        select(func.count()).where(Report.project_id == project_id)
    ) or 0

    # ── Average health score across ready datasets ────────────────────────────
    health_scores_result = await db.execute(
        select(Dataset.health_score).where(
            Dataset.project_id == project_id,
            Dataset.health_score.isnot(None)
        )
    )
    health_scores = [row[0] for row in health_scores_result.fetchall() if row[0] is not None]
    avg_health_score = round(sum(health_scores) / len(health_scores), 1) if health_scores else None

    # Compute grade from average score
    health_grade = None
    if avg_health_score is not None:
        health_grade = (
            "A" if avg_health_score >= 90 else
            "B" if avg_health_score >= 80 else
            "C" if avg_health_score >= 70 else
            "D" if avg_health_score >= 60 else "F"
        )

    # ── Best ML model ─────────────────────────────────────────────────────────
    best_model_result = await db.execute(
        select(MLModel).where(
            MLModel.project_id == project_id,
            MLModel.is_best == True  # noqa: E712
        ).order_by(MLModel.created_at.desc()).limit(1)
    )
    best_model = best_model_result.scalar_one_or_none()
    best_model_info = None
    if best_model:
        metrics = best_model.metrics or {}
        best_model_info = {
            "algorithm": best_model.algorithm,
            "task_type": best_model.task_type,
            "target_column": best_model.target_column,
            "metrics": metrics,
            "accuracy": metrics.get("accuracy"),
            "f1": metrics.get("f1"),
            "r2": metrics.get("r2"),
            "rmse": metrics.get("rmse"),
            "ai_explanation": best_model.ai_explanation,
        }

    # ── Top insights from DB ──────────────────────────────────────────────────
    top_insights_result = await db.execute(
        select(Insight)
        .where(Insight.project_id == project_id)
        .order_by(Insight.impact_score.desc())
        .limit(6)
    )
    top_insights = [
        {
            "id": i.id,
            "title": i.title,
            "summary": i.summary,
            "insight_type": i.insight_type,
            "severity": i.severity,
            "confidence_score": i.confidence_score,
            "impact_score": i.impact_score,
            "recommendation": i.recommendation,
            "affected_columns": i.affected_columns,
        }
        for i in top_insights_result.scalars().all()
    ]

    # ── Latest forecast ───────────────────────────────────────────────────────
    forecast_result = await db.execute(
        select(ForecastResult)
        .where(ForecastResult.project_id == project_id)
        .order_by(ForecastResult.created_at.desc())
        .limit(1)
    )
    latest_forecast = forecast_result.scalar_one_or_none()
    forecast_info = None
    if latest_forecast and latest_forecast.forecast_data:
        fd = latest_forecast.forecast_data
        forecast_info = {
            "target_column": latest_forecast.target_column,
            "algorithm": latest_forecast.algorithm,
            "periods": latest_forecast.forecast_periods,
            "mae": latest_forecast.mae,
            "rmse": latest_forecast.rmse,
            "mape": latest_forecast.mape,
            "historical_dates": fd.get("historical_dates", []),
            "historical_values": fd.get("historical_values", []),
            "forecast_dates": fd.get("dates", []),
            "forecast_values": fd.get("values", []),
            "forecast_lower": fd.get("lower", []),
            "forecast_upper": fd.get("upper", []),
            "ai_interpretation": latest_forecast.ai_interpretation,
        }

    # ── EDA charts from latest ready dataset ─────────────────────────────────
    latest_ds_result = await db.execute(
        select(Dataset)
        .where(
            Dataset.project_id == project_id,
            Dataset.status == DatasetStatus.READY
        )
        .order_by(Dataset.created_at.desc())
        .limit(1)
    )
    latest_dataset = latest_ds_result.scalar_one_or_none()
    eda_charts = []
    dataset_info = None
    if latest_dataset:
        eda_charts = latest_dataset.eda_results or []
        dataset_info = {
            "id": latest_dataset.id,
            "name": latest_dataset.name,
            "row_count": latest_dataset.row_count,
            "column_count": latest_dataset.column_count,
            "health_score": latest_dataset.health_score,
            "description": latest_dataset.ai_description,
            "business_context": latest_dataset.ai_business_context,
        }

    # ── Anomaly rate from latest dataset's health details ────────────────────
    anomaly_rate = None
    if latest_dataset and latest_dataset.health_details:
        missing_pct = latest_dataset.health_details.get("missing_pct", 0)
        anomaly_rate = round(missing_pct, 2)

    return {
        # Counts — all from DB
        "dataset_count": dataset_count,
        "ready_dataset_count": ready_dataset_count,
        "insight_count": insight_count,
        "model_count": model_count,
        "forecast_count": forecast_count,
        "report_count": report_count,

        # Health — from DB
        "avg_health_score": avg_health_score,
        "health_grade": health_grade,

        # Best model — from DB
        "best_model": best_model_info,

        # Insights — from DB
        "top_insights": top_insights,

        # Forecast — from DB
        "latest_forecast": forecast_info,

        # EDA charts — from DB (computed from real data during pipeline)
        "eda_charts": eda_charts[:4],  # limit for dashboard

        # Latest dataset info
        "latest_dataset": dataset_info,

        # Has data flag
        "has_data": ready_dataset_count > 0,
    }




@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = Project(
        name=payload.name,
        description=payload.description,
        tags=payload.tags,
        owner_id=current_user.id,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return _enrich_project(project, 0, 0)


@router.get("/", response_model=list[ProjectResponse])
async def list_projects(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Project)
        .where(Project.owner_id == current_user.id)
        .order_by(Project.updated_at.desc())
        .offset(skip)
        .limit(limit)
    )
    projects = result.scalars().all()

    enriched = []
    for p in projects:
        ds_count = await db.scalar(select(func.count()).where(Dataset.project_id == p.id))
        in_count = await db.scalar(select(func.count()).where(Insight.project_id == p.id))
        enriched.append(_enrich_project(p, ds_count or 0, in_count or 0))

    return enriched


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project_or_404(project_id, current_user.id, db)
    ds_count = await db.scalar(select(func.count()).where(Dataset.project_id == project_id))
    in_count = await db.scalar(select(func.count()).where(Insight.project_id == project_id))
    return _enrich_project(project, ds_count or 0, in_count or 0)


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project_or_404(project_id, current_user.id, db)
    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description
    if payload.tags is not None:
        project.tags = payload.tags
    await db.commit()
    await db.refresh(project)
    return _enrich_project(project, 0, 0)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project_or_404(project_id, current_user.id, db)
    await db.delete(project)


# ─── Helpers ──────────────────────────────────────────────────────────────────
async def _get_project_or_404(project_id: int, user_id: int, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.owner_id == user_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _enrich_project(project: Project, dataset_count: int, insight_count: int) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status.value if hasattr(project.status, "value") else project.status,
        tags=project.tags or [],
        owner_id=project.owner_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
        dataset_count=dataset_count,
        insight_count=insight_count,
    )
