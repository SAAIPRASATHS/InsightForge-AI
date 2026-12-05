"""InsightForge AI — Anomaly Detection Router"""

import asyncio
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Dataset
from services.data_service import storage_service

router = APIRouter()


@router.get("/{dataset_id}")
async def detect_anomalies(
    dataset_id: int,
    method: str = "isolation_forest",
    contamination: float = 0.05,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Detect anomalies in a dataset using Isolation Forest, DBSCAN, or One-Class SVM."""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
    numeric_df = df.select_dtypes(include="number").dropna()

    if numeric_df.empty:
        raise HTTPException(status_code=400, detail="No numeric columns found for anomaly detection")

    anomaly_result = await asyncio.get_event_loop().run_in_executor(
        None,
        lambda: _detect(numeric_df, method, contamination),
    )

    return anomaly_result


def _detect(df: pd.DataFrame, method: str, contamination: float) -> dict:
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler()
    X = scaler.fit_transform(df.fillna(0))

    if method == "isolation_forest":
        from sklearn.ensemble import IsolationForest
        detector = IsolationForest(contamination=contamination, random_state=42)
    elif method == "dbscan":
        from sklearn.cluster import DBSCAN
        detector = DBSCAN(eps=0.5, min_samples=5)
    elif method == "one_class_svm":
        from sklearn.svm import OneClassSVM
        detector = OneClassSVM(nu=contamination)
    else:
        raise ValueError(f"Unknown method: {method}")

    labels = detector.fit_predict(X)
    # DBSCAN labels -1 as noise, IsoForest/OC-SVM labels -1 as anomalies
    anomaly_mask = labels == -1

    anomaly_indices = np.where(anomaly_mask)[0].tolist()
    anomaly_rows = df.iloc[anomaly_indices].to_dict(orient="records")

    return {
        "method": method,
        "total_rows": len(df),
        "anomaly_count": int(anomaly_mask.sum()),
        "anomaly_rate_pct": round(anomaly_mask.mean() * 100, 2),
        "anomaly_row_indices": anomaly_indices[:100],  # Limit response size
        "anomaly_rows": anomaly_rows[:50],
        "columns_used": df.columns.tolist(),
    }
