"""InsightForge AI — What-If Simulator Router"""

import pickle
import numpy as np
import pandas as pd
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.ml_model import MLModel
from models.project import Dataset
from services.data_service import storage_service
from services.ml_service import ml_service
from services.gemini_service import gemini_service
from schemas.schemas import WhatIfScenario, WhatIfResult

router = APIRouter()


@router.post("/simulate", response_model=WhatIfResult)
async def simulate(
    payload: WhatIfScenario,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Simulate business scenario by modifying input features and getting new predictions."""
    model_result = await db.execute(select(MLModel).where(MLModel.id == payload.model_id))
    ml_model_record = model_result.scalar_one_or_none()
    if not ml_model_record:
        raise HTTPException(status_code=404, detail="Model not found")

    ds_result = await db.execute(select(Dataset).where(Dataset.id == payload.dataset_id))
    dataset = ds_result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    import os

    if not ml_model_record.model_path or not os.path.exists(ml_model_record.model_path):
        raise HTTPException(status_code=400, detail="Model file is not available on server")

    try:
        # Load dataset
        df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)

        # Get feature list used during model training
        feature_cols = ml_model_record.feature_columns or [c for c in df.columns if c != ml_model_record.target_column]

        # Calculate statistics for columns present in raw dataset
        raw_stats: dict[str, Any] = {}
        for c in df.columns:
            if c == ml_model_record.target_column:
                continue
            series = df[c].dropna()
            if series.empty:
                raw_stats[c] = 0.0
            elif pd.api.types.is_numeric_dtype(series):
                raw_stats[c] = float(series.median())
            else:
                mode_vals = series.mode()
                raw_stats[c] = str(mode_vals.iloc[0]) if not mode_vals.empty else str(series.iloc[0])

        # Construct representative baseline dictionary for feature_cols
        baseline_dict: dict[str, Any] = {}
        for col in feature_cols:
            if col in raw_stats:
                baseline_dict[col] = raw_stats[col]
            else:
                # Derived column match (e.g. date_year, date_month) or case match
                matched_raw_col = None
                for raw_col in raw_stats:
                    if col.startswith(f"{raw_col}_") or raw_col in col:
                        matched_raw_col = raw_col
                        break

                if matched_raw_col and matched_raw_col in raw_stats:
                    raw_val = raw_stats[matched_raw_col]
                    if col.endswith("_year"):
                        baseline_dict[col] = 2024
                    elif col.endswith("_month"):
                        baseline_dict[col] = 6
                    elif col.endswith("_day"):
                        baseline_dict[col] = 15
                    else:
                        baseline_dict[col] = float(raw_val) if isinstance(raw_val, (int, float)) else 0.0
                else:
                    baseline_dict[col] = 0.0

        # Apply scenario changes
        modified_dict = baseline_dict.copy()
        for key, change in payload.changes.items():
            # If key directly matches a feature_col
            matched_keys = [f for f in feature_cols if f == key or key in f or f in key]
            if not matched_keys:
                matched_keys = [key]

            for mkey in matched_keys:
                current_val = modified_dict.get(mkey, 1.0)
                if isinstance(change, (int, float)) and isinstance(current_val, (int, float)):
                    # Slider multiplier (e.g. 1.15 for +15%, 0.85 for -15%)
                    modified_dict[mkey] = float(current_val) * float(change)
                else:
                    modified_dict[mkey] = change

        # Run inference via ml_service
        raw_orig_pred = ml_service.predict(ml_model_record.model_path, baseline_dict, feature_cols)
        raw_new_pred = ml_service.predict(ml_model_record.model_path, modified_dict, feature_cols)

        # Convert predictions to numeric floats if possible
        try:
            original_pred = float(raw_orig_pred)
            new_pred = float(raw_new_pred)
            delta = new_pred - original_pred
            denom = abs(original_pred) if abs(original_pred) > 1e-6 else 1.0
            delta_pct = (delta / denom) * 100.0
        except (ValueError, TypeError):
            # Classification labels fallback
            original_pred = 0.0
            new_pred = 1.0 if str(raw_orig_pred) != str(raw_new_pred) else 0.0
            delta = new_pred - original_pred
            delta_pct = 100.0 if delta != 0 else 0.0

        # AI interpretation prompt
        changes_summary = ", ".join([f"{k}: {v}x" if isinstance(v, (int, float)) else f"{k}: {v}" for k, v in payload.changes.items()])
        prompt = f"""You are a Strategic Business Analyst for InsightForge AI.
A What-If Simulation scenario was calculated.
Dataset Target Column: '{ml_model_record.target_column}'
Model Algorithm: '{ml_model_record.algorithm}'
Applied Scenario Changes: {changes_summary}

Baseline Prediction: {original_pred:.4f}
Simulated Prediction: {new_pred:.4f}
Delta: {delta:+.4f} ({delta_pct:+.2f}%)

In 2-3 concise sentences, provide executive AI diagnosis explaining what this outcome means for business strategy and what action leadership should take."""

        try:
            ai_interpretation = await gemini_service.generate_text(prompt, temperature=0.3)
        except Exception as gem_err:
            logger.warning(f"What-If AI interpretation failed: {gem_err}")
            ai_interpretation = f"Scenario simulation complete: Baseline prediction changed from {original_pred:.2f} to {new_pred:.2f} ({delta_pct:+.2f}%)."

        return WhatIfResult(
            scenario=payload.changes,
            original_prediction=round(original_pred, 4),
            new_prediction=round(new_pred, 4),
            delta=round(delta, 4),
            delta_pct=round(delta_pct, 2),
            ai_interpretation=ai_interpretation,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"What-If Simulation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Simulation failed: {str(e)}")
