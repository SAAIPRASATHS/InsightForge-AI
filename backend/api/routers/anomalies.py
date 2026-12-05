"""InsightForge AI — Anomaly Detection Router

Detects outliers in numeric columns and explains *why* each detected row is
anomalous by scoring the per-feature deviation from the column median.
"""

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

    anomaly_result = await asyncio.get_running_loop().run_in_executor(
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
        # Lower score_samples = more anomalous (opposite of decision_function)
        raw_scores = detector.fit_predict(X)
        anomaly_scores = detector.score_samples(X)
    elif method == "dbscan":
        from sklearn.cluster import DBSCAN
        detector = DBSCAN(eps=0.5, min_samples=5)
        raw_scores = detector.fit_predict(X)
        anomaly_scores = _dbscan_anomaly_scores(X, raw_scores)
    elif method == "one_class_svm":
        from sklearn.svm import OneClassSVM
        detector = OneClassSVM(nu=contamination)
        raw_scores = detector.fit_predict(X)
        # Higher decision_function = more normal; invert so lower = more anomalous
        anomaly_scores = -detector.decision_function(X)
    else:
        raise ValueError(f"Unknown method: {method}")

    # DBSCAN labels -1 as noise, IsoForest/OC-SVM labels -1 as anomalies
    anomaly_mask = raw_scores == -1
    anomaly_indices = np.where(anomaly_mask)[0].tolist()

    # Rank anomalies by their anomaly score (most anomalous first)
    if len(anomaly_indices) > 0:
        ranked = sorted(
            anomaly_indices,
            key=lambda i: anomaly_scores[i],
        )
        anomaly_indices_ranked = ranked
    else:
        anomaly_indices_ranked = []

    # Per-row feature contribution: which features deviate most from the median
    feature_contributions = _feature_contributions(df, anomaly_indices_ranked)

    # Per-column anomaly frequency (how many anomalies each feature drives)
    feature_anomaly_counts = {col: 0 for col in df.columns}
    for contrib in feature_contributions.values():
        for col in contrib:
            feature_anomaly_counts[col] = feature_anomaly_counts.get(col, 0) + 1

    anomaly_rows = df.iloc[anomaly_indices_ranked].to_dict(orient="records")

    return {
        "method": method,
        "total_rows": len(df),
        "anomaly_count": int(anomaly_mask.sum()),
        "anomaly_rate_pct": round(anomaly_mask.mean() * 100, 2),
        "anomaly_row_indices": anomaly_indices_ranked[:100],
        "anomaly_rows": anomaly_rows[:50],
        "anomaly_scores": {
            str(i): round(float(anomaly_scores[i]), 4)
            for i in anomaly_indices_ranked[:100]
        },
        "feature_contributions": feature_contributions,
        "feature_anomaly_counts": feature_anomaly_counts,
        "columns_used": df.columns.tolist(),
    }


def _dbscan_anomaly_scores(X: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Produce an anomaly score for DBSCAN (noise points get the lowest scores)."""
    from sklearn.metrics import pairwise_distances

    n = len(labels)
    scores = np.zeros(n)
    noise = labels == -1

    if noise.sum() > 0 and (~noise).sum() > 0:
        # Distance from each noise point to the nearest non-noise point
        cluster_pts = X[~noise]
        dists = pairwise_distances(X[noise], cluster_pts)
        min_dists = dists.min(axis=1)
        # Invert: larger distance = more anomalous = lower score
        max_dist = min_dists.max() if min_dists.max() > 0 else 1.0
        scores[noise] = -(min_dists / max_dist)
    else:
        scores[noise] = -1.0

    return scores


def _feature_contributions(
    df: pd.DataFrame,
    anomaly_indices: list[int],
    top_k: int = 3,
) -> dict:
    """
    For each anomalous row, return the top_k features whose z-scored deviation
    from the column median is largest — i.e. the features that make this row
    stand out.
    """
    if not anomaly_indices:
        return {}

    medians = df.median(numeric_only=True)
    stds = df.std(numeric_only=True).replace(0, np.nan)

    contributions: dict = {}
    for idx in anomaly_indices:
        row = df.iloc[idx]
        z_scores = (row[medians.index] - medians) / stds
        z_scores = z_scores.abs().dropna()
        top_features = z_scores.sort_values(ascending=False).head(top_k)
        contributions[str(idx)] = {
            str(col): round(float(val), 3)
            for col, val in top_features.items()
        }

    return contributions
