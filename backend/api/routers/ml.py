"""InsightForge AI — AutoML Router (with real-time WebSocket training)"""

import asyncio
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from core.database import get_db
from core.security import get_current_user
from core.training_bus import training_bus, EVENT_COMPLETE, EVENT_ERROR
from models.user import User
from models.project import Dataset
from models.ml_model import MLModel, MLTaskType
from schemas.schemas import AutoMLRequest, MLModelResponse, PredictRequest, PredictResponse
from services.data_service import storage_service
import os
from services.ml_service import ml_service
from services.gemini_service import gemini_service

router = APIRouter()


# ─── REST: Trigger Training (background) ─────────────────────────────────────
@router.post("/train", status_code=status.HTTP_202_ACCEPTED)
async def train_models(
    payload: AutoMLRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger AutoML pipeline for a dataset. Returns run_id for WS subscription."""
    result = await db.execute(select(Dataset).where(Dataset.id == payload.dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    try:
        df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
        if payload.target_column in df.columns:
            series = df[payload.target_column].dropna()
            is_text = series.dtype == object or str(series.dtype).startswith("cat")
            is_unique_id = is_text and series.nunique() > 0.8 * len(series) and len(series) > 10
            is_email_or_id = any(kw in payload.target_column.lower() for kw in ["email", "_id", "uuid", "phone"])

            if is_unique_id or (is_text and is_email_or_id):
                raise HTTPException(
                    status_code=400,
                    detail=f"Target column '{payload.target_column}' is a unique text/email identifier. "
                           "Please select a numeric or categorical business column (e.g. Sales, Profit, Status)."
                )
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"Validation check on dataset {payload.dataset_id} skipped: {e}")

    training_run_id = uuid.uuid4().hex

    background_tasks.add_task(
        run_automl,
        dataset_id=payload.dataset_id,
        project_id=dataset.project_id,
        file_path=dataset.file_path,
        file_type=dataset.file_type,
        target_column=payload.target_column,
        task_type=payload.task_type,
        feature_columns=payload.feature_columns,
        test_size=payload.test_size,
        training_run_id=training_run_id,
    )

    return {
        "message": "AutoML training started",
        "dataset_id": payload.dataset_id,
        "run_id": training_run_id,
    }


# ─── WebSocket: Live Training Progress ───────────────────────────────────────
@router.websocket("/ws/train/{run_id}")
async def ws_training_progress(websocket: WebSocket, run_id: str):
    """
    WebSocket endpoint for real-time training progress.
    Client subscribes to a run_id returned from POST /ml/train.
    Emits JSON events: training_started | model_begin | model_done | model_error | training_complete | training_error
    """
    await websocket.accept()
    logger.info(f"[WS] Client connected for run_id={run_id}")

    queue = training_bus.subscribe(run_id)
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=180.0)
                await websocket.send_text(json.dumps(event))

                # Close gracefully once training finishes or errors out
                if event.get("event") in (EVENT_COMPLETE, EVENT_ERROR):
                    await asyncio.sleep(0.5)
                    break

            except asyncio.TimeoutError:
                # Send heartbeat ping so the connection stays alive
                try:
                    await websocket.send_text(json.dumps({"event": "heartbeat"}))
                except Exception:
                    break

    except WebSocketDisconnect:
        logger.info(f"[WS] Client disconnected for run_id={run_id}")
    except Exception as e:
        logger.error(f"[WS] Error for run_id={run_id}: {e}")
    finally:
        training_bus.unsubscribe(run_id, queue)
        logger.info(f"[WS] Cleaned up subscription for run_id={run_id}")


# ─── REST: Leaderboard ────────────────────────────────────────────────────────
@router.get("/{project_id}/leaderboard", response_model=list[MLModelResponse])
async def get_leaderboard(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get ML model leaderboard for a project."""
    result = await db.execute(
        select(MLModel)
        .where(MLModel.project_id == project_id)
        .order_by(MLModel.is_best.desc(), MLModel.created_at.desc())
    )
    return result.scalars().all()


# ─── REST: SHAP Explanation ───────────────────────────────────────────────────
@router.get("/model/{model_id}/shap")
async def get_shap_explanation(
    model_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get SHAP feature importance explanation for a model."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return {
        "model_id": model_id,
        "algorithm": model.algorithm,
        "feature_importance": model.feature_importance or {},
        "shap_summary": model.shap_summary_chart,
        "ai_explanation": model.ai_explanation,
    }


# ─── REST: Real-time Predict ──────────────────────────────────────────────────
@router.post("/predict/{model_id}", response_model=PredictResponse)
async def predict_realtime(
    model_id: int,
    payload: PredictRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run real-time inference on a single record using the specified ML model."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model_record = result.scalar_one_or_none()
    if not model_record:
        raise HTTPException(status_code=404, detail="Model not found")

    if not model_record.model_path or not os.path.exists(model_record.model_path):
        raise HTTPException(status_code=400, detail="Model file is not available")

    try:
        prediction = await asyncio.get_running_loop().run_in_executor(
            None,
            lambda: ml_service.predict(model_record.model_path, payload.features, model_record.feature_columns)
        )
        return PredictResponse(prediction=prediction, model_id=model_id)
    except Exception as e:
        logger.error(f"Real-time prediction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


# ─── Background Task: AutoML Worker ──────────────────────────────────────────
async def run_automl(
    dataset_id: int,
    project_id: int,
    file_path: str,
    file_type: str,
    target_column: str,
    task_type: str | None,
    feature_columns: list | None,
    test_size: float,
    training_run_id: str,
):
    """Background AutoML training task — emits real-time events via training_bus."""
    from core.database import AsyncSessionLocal

    # Capture the running event loop so thread-safe callbacks can schedule onto it
    loop = asyncio.get_event_loop()

    def emit(event: dict):
        training_bus.emit_threadsafe(training_run_id, event, loop)

    async with AsyncSessionLocal() as db:
        try:
            df = storage_service.load_dataframe(file_path, file_type)

            # Auto-detect target column if invalid
            actual_target = target_column
            if actual_target not in df.columns:
                valid_cols = [c for c in df.columns if not c.lower().endswith("id")]
                actual_target = valid_cols[-1] if valid_cols else df.columns[-1]
                logger.warning(f"Requested target '{target_column}' not in dataset. Falling back to '{actual_target}'")

            # Auto-detect task type if not specified
            detected_task = task_type or ml_service.detect_task_type(df, actual_target)
            logger.info(f"AutoML: task_type={detected_task}, target={actual_target}, run_id={training_run_id}")

            # Train all models — progress_callback fires emit() per model
            results = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: ml_service.train_all_models(
                    df,
                    actual_target,
                    detected_task,
                    feature_columns,
                    test_size,
                    project_id=project_id,
                    dataset_id=dataset_id,
                    run_id=training_run_id,
                    progress_callback=emit,
                ),
            )

            # Persist each model result
            for i, res in enumerate(results):
                ai_explanation = None
                if res.get("is_best"):
                    try:
                        ai_explanation = await gemini_service.explain_ml_model(
                            model_info={"name": res["name"], "task": detected_task, "target": target_column},
                            metrics=res.get("metrics", {}),
                            feature_importance=res.get("feature_importance", {}),
                        )
                    except Exception as e:
                        logger.warning(f"Failed to generate AI explanation for model {res['name']}: {e}")
                        ai_explanation = "Explanation unavailable due to API rate limits or error."

                ml_model = MLModel(
                    project_id=project_id,
                    dataset_id=dataset_id,
                    name=res["name"],
                    algorithm=res["algorithm"],
                    task_type=detected_task,
                    target_column=actual_target,
                    feature_columns=res.get("features", []),
                    model_path=res.get("model_path"),
                    is_best=res.get("is_best", False),
                    metrics=res.get("metrics"),
                    feature_importance=res.get("feature_importance"),
                    shap_values_path=res.get("shap_values_path"),
                    hyperparameters={
                        "model": res.get("hyperparameters") or {},
                        "artifacts": res.get("artifact_manifest"),
                    },
                    ai_explanation=ai_explanation,
                    training_duration_seconds=res.get("training_duration_seconds"),
                )
                db.add(ml_model)

            await db.commit()
            logger.info(f"✅ AutoML complete: {len(results)} models trained for dataset {dataset_id}")

        except Exception as e:
            logger.error(f"AutoML failed for dataset {dataset_id}: {e}")
            # Notify WebSocket clients about the failure
            training_bus.emit_threadsafe(
                training_run_id,
                {"event": "training_error", "error": str(e)},
                loop,
            )
            await db.rollback()
