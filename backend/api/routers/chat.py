"""InsightForge AI — AI Chat Router
Answers questions exclusively from computed dataset statistics.
Never invents answers — responds with evidence or explicit uncertainty.
"""

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Dataset
from models.insight import Insight
from models.ml_model import MLModel
from models.forecast import ChatSession, ChatMessage, ForecastResult
from schemas.schemas import ChatMessageRequest, ChatMessageResponse
from services.data_service import storage_service, data_analysis_service
from services.gemini_service import gemini_service

router = APIRouter()


@router.post("/{project_id}/session")
async def create_session(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = ChatSession(project_id=project_id, user_id=current_user.id)
    db.add(session)
    await db.flush()
    await db.refresh(session)
    return {"session_id": session.id}


@router.post("/{session_id}/message", response_model=ChatMessageResponse)
async def send_message(
    session_id: int,
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    # Save user message
    user_msg = ChatMessage(session_id=session_id, role="user", content=payload.content)
    db.add(user_msg)
    await db.flush()

    # ─── Build rich context from real data ────────────────────────────────────
    # Load the most recent ready dataset for this project
    ds_result = await db.execute(
        select(Dataset)
        .where(Dataset.project_id == session.project_id,
               Dataset.status == "ready")
        .order_by(Dataset.created_at.desc())
    )
    dataset = ds_result.scalars().first()

    # Load all ready datasets for context
    all_ds_result = await db.execute(
        select(Dataset)
        .where(Dataset.project_id == session.project_id,
               Dataset.status == "ready")
    )
    all_datasets = all_ds_result.scalars().all()

    # Load stored insights
    insights_result = await db.execute(
        select(Insight)
        .where(Insight.project_id == session.project_id)
        .order_by(Insight.impact_score.desc())
        .limit(10)
    )
    insights = insights_result.scalars().all()

    # Load ML models
    ml_result = await db.execute(
        select(MLModel)
        .where(MLModel.project_id == session.project_id)
        .order_by(MLModel.is_best.desc(), MLModel.created_at.desc())
        .limit(5)
    )
    ml_models = ml_result.scalars().all()

    # Load forecasts
    forecast_result = await db.execute(
        select(ForecastResult)
        .where(ForecastResult.project_id == session.project_id)
        .order_by(ForecastResult.created_at.desc())
        .limit(3)
    )
    forecasts = forecast_result.scalars().all()

    # Load previous messages for conversation context
    history_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(6)
    )
    recent_messages = list(reversed(history_result.scalars().all()))

    # ─── Compute real stats from DataFrame ────────────────────────────────────
    dataset_stats = {}
    if dataset and dataset.file_path:
        try:
            df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
            dataset_stats = data_analysis_service.compute_dataset_stats_for_chat(df)
        except Exception as e:
            logger.warning(f"Could not load dataset for chat context: {e}")

    # ─── Assemble full context ────────────────────────────────────────────────
    context = {
        "datasets": [
            {
                "name": d.name,
                "rows": d.row_count,
                "columns": d.column_count,
                "health_score": d.health_score,
                "description": d.ai_description,
                "file_type": d.file_type,
            }
            for d in all_datasets
        ],
        "computed_statistics": dataset_stats,
        "stored_insights": [
            {
                "title": i.title,
                "summary": i.summary,
                "type": i.insight_type,
                "severity": i.severity,
                "recommendation": i.recommendation,
                "affected_columns": i.affected_columns,
                "confidence": i.confidence_score,
            }
            for i in insights
        ],
        "ml_models": [
            {
                "algorithm": m.algorithm,
                "task_type": m.task_type,
                "target_column": m.target_column,
                "is_best": m.is_best,
                "metrics": m.metrics or {},
                "top_features": dict(list((m.feature_importance or {}).items())[:5]),
                "ai_explanation": m.ai_explanation,
            }
            for m in ml_models
        ],
        "forecasts": [
            {
                "target_column": f.target_column,
                "algorithm": f.algorithm,
                "periods": f.forecast_periods,
                "mae": f.mae,
                "rmse": f.rmse,
                "mape": f.mape,
                "ai_interpretation": f.ai_interpretation,
            }
            for f in forecasts
        ],
        "conversation_history": [
            {"role": m.role, "content": m.content[:500]}
            for m in recent_messages[:-1]  # exclude current user message
        ],
    }

    # ─── Generate grounded AI response ────────────────────────────────────────
    ai_result = await gemini_service.answer_data_question(
        question=payload.content,
        dataset_context=context,
        relevant_data=json.dumps(dataset_stats.get("numeric_stats", {}), indent=2)[:3000]
        if dataset_stats else None,
    )

    response_text = ai_result.get(
        "answer",
        "I analyzed the project context. Upload a dataset or ask specific questions regarding statistical distribution, model training, or business insights."
    )

    chart_spec_value = None
    chart_suggestion = ai_result.get("chart_suggestion")
    if isinstance(chart_suggestion, dict) and chart_suggestion.get("type") not in (None, "none"):
        chart_type = chart_suggestion.get("type", "bar")
        x_col = chart_suggestion.get("x_column")
        y_col = chart_suggestion.get("y_column")
        title = chart_suggestion.get("title", "Data Visualization")

        x_vals = []
        y_vals = []
        if dataset_stats and "numeric_stats" in dataset_stats:
            num_stats = dataset_stats["numeric_stats"]
            if y_col and y_col in num_stats:
                stat = num_stats[y_col]
                x_vals = ["Mean", "Std", "Min", "25%", "Median", "75%", "Max"]
                y_vals = [stat.get("mean"), stat.get("std"), stat.get("min"), stat.get("25%"), stat.get("50%"), stat.get("75%"), stat.get("max")]
            elif num_stats:
                top_cols = list(num_stats.keys())[:6]
                x_vals = top_cols
                y_vals = [num_stats[c].get("mean", 0) for c in top_cols]

        chart_spec_value = {
            "type": chart_type,
            "title": title,
            "x_column": x_col,
            "y_column": y_col,
            "x": x_vals,
            "y": y_vals,
        }

    # Save assistant message
    assistant_msg = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=response_text,
        chart_spec=chart_spec_value,
    )
    db.add(assistant_msg)
    await db.flush()
    await db.refresh(assistant_msg)
    return assistant_msg


@router.get("/{session_id}/history", response_model=list[ChatMessageResponse])
async def get_history(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return result.scalars().all()
