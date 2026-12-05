"""Tests for the anomaly detection router's core detection logic."""

import numpy as np
import pandas as pd
import pytest

from api.routers.anomalies import _detect


def _make_df() -> pd.DataFrame:
    """Synthetic dataset with clear outliers injected."""
    rng = np.random.default_rng(42)
    n = 200
    df = pd.DataFrame({
        "sales": rng.normal(1000, 100, n),
        "profit": rng.normal(200, 30, n),
        "quantity": rng.integers(1, 20, n),
    })
    # Inject obvious outliers
    df.loc[0, "sales"] = 1_000_000
    df.loc[1, "profit"] = -50_000
    return df


def test_isolation_forest_returns_anomalies():
    df = _make_df()
    result = _detect(df, method="isolation_forest", contamination=0.05)

    assert result["method"] == "isolation_forest"
    assert result["total_rows"] == len(df)
    assert 0 <= result["anomaly_count"] <= len(df)
    assert set(result["columns_used"]) == {"sales", "profit", "quantity"}
    assert len(result["anomaly_row_indices"]) == result["anomaly_count"]
    assert len(result["anomaly_rows"]) == min(result["anomaly_count"], 50)


def test_anomaly_scores_are_present_and_numeric():
    df = _make_df()
    result = _detect(df, method="isolation_forest", contamination=0.05)

    scores = result["anomaly_scores"]
    assert all(isinstance(v, float) for v in scores.values())
    # Every reported anomalous index should have a score
    for idx in result["anomaly_row_indices"][:100]:
        assert str(idx) in scores


def test_feature_contributions_explain_anomalies():
    df = _make_df()
    result = _detect(df, method="isolation_forest", contamination=0.05)

    if result["anomaly_count"] == 0:
        pytest.skip("No anomalies detected — cannot assert contributions")

    contribs = result["feature_contributions"]
    # At least one anomalous row should have a feature contribution dict
    assert contribs
    for row_idx, feat_dict in contribs.items():
        assert isinstance(feat_dict, dict)
        # Each contributing feature must be a real column
        for col in feat_dict:
            assert col in df.columns
        # z-score deviations (absolute) should be non-negative numbers
        assert all(isinstance(v, float) and v >= 0 for v in feat_dict.values())


def test_feature_anomaly_counts_cover_used_columns():
    df = _make_df()
    result = _detect(df, method="isolation_forest", contamination=0.05)

    counts = result["feature_anomaly_counts"]
    for col in df.columns:
        assert col in counts
        assert isinstance(counts[col], int) and counts[col] >= 0


def test_invalid_method_raises():
    df = _make_df()
    with pytest.raises(ValueError):
        _detect(df, method="kmeans", contamination=0.05)


def test_dbscan_method_runs():
    df = _make_df()
    result = _detect(df, method="dbscan", contamination=0.05)
    assert result["method"] == "dbscan"
    assert "anomaly_scores" in result
    assert "feature_contributions" in result


def test_one_class_svm_method_runs():
    df = _make_df()
    result = _detect(df, method="one_class_svm", contamination=0.05)
    assert result["method"] == "one_class_svm"
    assert result["anomaly_count"] >= 0
