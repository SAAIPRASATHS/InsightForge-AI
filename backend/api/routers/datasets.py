"""InsightForge AI — Dataset Upload & Ingestion Router"""

import asyncio
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from core.database import get_db
from core.security import get_current_user
from core.config import settings
from models.user import User
from models.project import Project, Dataset, DatasetStatus
from models.insight import Insight, InsightType, InsightSeverity
from schemas.schemas import DatasetResponse, DatasetPreview
from services.data_service import storage_service, data_analysis_service
from services.gemini_service import gemini_service

router = APIRouter()

ALLOWED_TYPES = {
    "text/csv": "csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "excel",
    "application/vnd.ms-excel": "xls",
    "application/json": "json",
    "application/octet-stream": "sqlite",
}

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json", ".db", ".sqlite"}


@router.post("/{project_id}/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    project_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    name: str = Form(default=""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a dataset file (CSV, Excel, JSON, SQLite) and trigger AI pipeline."""

    # Verify project ownership
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate file extension
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {ALLOWED_EXTENSIONS}",
        )

    # Validate file size
    file_content = await file.read()
    if len(file_content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max: {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    # Determine file type
    file_type = ext.lstrip(".")
    if file_type in ("xlsx", "xls"):
        file_type = "excel"
    elif file_type in ("db", "sqlite"):
        file_type = "sqlite"

    # Pre-flight validation: reject empty / malformed / duplicate-column files
    # BEFORE persisting them. Catches bad uploads at the API boundary.
    try:
        validation = storage_service.validate_dataset_file(file_content, file_type, file.filename or "")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    sheets = validation.get("sheets")
    if sheets and len(sheets) > 1:
        logger.info(
            f"Multi-sheet Excel uploaded ({len(sheets)} sheets): {sheets}. "
            "Processing first sheet only."
        )

    # Save file
    file_path = storage_service.save_upload(file_content, file.filename, project_id)
    dataset_name = name or Path(file.filename).stem

    # Create dataset record
    dataset = Dataset(
        project_id=project_id,
        name=dataset_name,
        original_filename=file.filename,
        file_path=file_path,
        file_size_bytes=len(file_content),
        file_type=file_type,
        status=DatasetStatus.PROCESSING,
    )
    db.add(dataset)
    await db.commit()
    await db.refresh(dataset)
    dataset_id = dataset.id

    # Trigger full AI pipeline in background
    background_tasks.add_task(
        run_full_pipeline,
        dataset_id=dataset_id,
        project_id=project_id,
        file_path=file_path,
        file_type=file_type,
        dataset_name=dataset_name,
    )

    return dataset


@router.get("/{project_id}/datasets", response_model=list[DatasetResponse])
async def list_datasets(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Dataset)
        .where(Dataset.project_id == project_id)
        .order_by(Dataset.created_at.desc())
    )
    return result.scalars().all()


@router.get("/dataset/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return dataset


@router.get("/dataset/{dataset_id}/preview", response_model=DatasetPreview)
async def preview_dataset(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a live preview of dataset with column stats, summary metadata, and first 20 records."""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    try:
        df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
        profile = data_analysis_service.profile_dataset(df)
        sample_rows = data_analysis_service.get_sample_data(df, 20)

        columns = []
        for col_name, col_info in profile["columns"].items():
            columns.append({
                "name": col_name,
                "type": col_info["type"],        # "Text", "Integer", "Decimal", "Date", "Boolean", "Category"
                "dtype": col_info["dtype"],      # raw pandas dtype e.g. "object"
                "null_count": col_info["null_count"],
                "null_pct": col_info["null_pct"],
                "unique_count": col_info["unique_count"],
                "sample_values": col_info["sample_values"],
                # Include rich stats if numeric
                "mean": col_info.get("mean"),
                "median": col_info.get("median"),
                "std": col_info.get("std"),
                "min": col_info.get("min"),
                "max": col_info.get("max"),
                "skewness": col_info.get("skewness"),
                "kurtosis": col_info.get("kurtosis"),
                "outlier_count": col_info.get("outlier_count", 0),
                "top_values": col_info.get("top_values"),
            })

        return DatasetPreview(
            columns=columns,
            rows=sample_rows,
            sample_rows=sample_rows,
            row_count=profile["row_count"],
            column_count=profile["column_count"],
            missing_cells=profile["missing_cells"],
            duplicate_rows=profile["duplicate_rows"],
            memory_mb=profile["memory_mb"],
            file_size_bytes=dataset.file_size_bytes or 0,
            detected_type=profile["detected_type"],
        )
    except Exception as e:
        logger.error(f"Failed to preview dataset {dataset_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to parse dataset: {str(e)}")


@router.get("/dataset/{dataset_id}/eda")
async def get_eda_results(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Return stored EDA chart data for a dataset.
    If not yet computed (pipeline still running), compute on demand.
    All chart data is derived from the real DataFrame — zero mock values.
    """
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Return cached EDA if available
    if dataset.eda_results:
        return {
            "dataset_id": dataset_id,
            "charts": dataset.eda_results,
            "descriptive_stats": dataset.descriptive_stats or {},
            "health": dataset.health_details or {},
        }

    # Compute on demand
    try:
        df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
        loop = asyncio.get_running_loop()
        charts = await loop.run_in_executor(
            None, data_analysis_service.generate_eda_charts, df
        )
        desc_stats = await loop.run_in_executor(
            None, data_analysis_service.get_descriptive_stats, df
        )
        health = data_analysis_service.compute_health_score(df)

        # Cache in DB
        dataset.eda_results = charts
        dataset.descriptive_stats = desc_stats
        if not dataset.health_details:
            dataset.health_score = health["overall_score"]
            dataset.health_details = health
        await db.commit()

        return {
            "dataset_id": dataset_id,
            "charts": charts,
            "descriptive_stats": desc_stats,
            "health": health,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"EDA computation failed: {str(e)}")


# ─── Background Pipeline Task ─────────────────────────────────────────────────
async def run_full_pipeline(
    dataset_id: int,
    project_id: int,
    file_path: str,
    file_type: str,
    dataset_name: str,
):
    """Run the full AI pipeline and persist results to DB."""
    from core.database import AsyncSessionLocal
    from agents.orchestrator import run_pipeline
    from datetime import datetime, timezone

    async with AsyncSessionLocal() as db:
        try:
            # Run multi-agent pipeline
            state = await run_pipeline(
                dataset_id=dataset_id,
                project_id=project_id,
                file_path=file_path,
                file_type=file_type,
                dataset_name=dataset_name,
            )

            # Update dataset with results
            result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
            dataset = result.scalar_one_or_none()
            if dataset:
                profile = state.get("profile") or {}
                understanding = state.get("ai_understanding") or {}
                health = state.get("health_score") or {}
                eda_charts = state.get("eda_charts") or []

                dataset.row_count = profile.get("row_count")
                dataset.column_count = profile.get("column_count")
                dataset.column_info = profile.get("columns")
                dataset.ai_description = understanding.get("dataset_purpose")
                dataset.ai_business_context = understanding.get("industry_domain")
                dataset.ai_target_variables = understanding.get("target_variables")
                dataset.ai_ml_problems = understanding.get("ml_problem_types")
                dataset.health_score = health.get("overall_score")
                dataset.health_details = health
                dataset.eda_results = eda_charts
                dataset.descriptive_stats = state.get("descriptive_stats")
                dataset.status = DatasetStatus.READY
                await db.flush()

            # Persist insights
            insights = state.get("insights") or []
            for insight_data in insights:
                insight = Insight(
                    project_id=project_id,
                    dataset_id=dataset_id,
                    agent_name="insight_detective",
                    title=insight_data.get("title", "AI Insight"),
                    summary=insight_data.get("summary", ""),
                    detailed_explanation=insight_data.get("detailed_explanation"),
                    recommendation=insight_data.get("recommendation"),
                    insight_type=insight_data.get("insight_type", "general"),
                    severity=insight_data.get("severity", "medium"),
                    confidence_score=insight_data.get("confidence_score"),
                    impact_score=insight_data.get("impact_score"),
                    chart_type=insight_data.get("chart_type"),
                    affected_columns=insight_data.get("affected_columns"),
                )
                db.add(insight)

            await db.commit()
            logger.info(f"✅ Pipeline results persisted for dataset {dataset_id}")

        except Exception as e:
            logger.error(f"Pipeline failed for dataset {dataset_id}: {e}")
            result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
            dataset = result.scalar_one_or_none()
            if dataset:
                dataset.status = DatasetStatus.ERROR
                await db.commit()
            # Clean up the orphaned uploaded file so bad uploads don't leak disk space.
            try:
                storage_service.delete_file(file_path)
            except Exception as del_err:
                logger.warning(f"Failed to delete orphaned file {file_path}: {del_err}")
