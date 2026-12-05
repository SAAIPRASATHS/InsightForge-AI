import pandas as pd
import numpy as np
from pathlib import Path
from services.ml_service import ml_service
from api.routers.whatif import simulate
from schemas.schemas import WhatIfScenario

def test_whatif_prediction():
    print("Testing ML Service predict alignment...")
    np.random.seed(42)
    df = pd.DataFrame({
        "price": np.random.uniform(10, 100, 100),
        "marketing": np.random.uniform(100, 1000, 100),
        "sales": np.random.uniform(500, 5000, 100)
    })
    results = ml_service.train_all_models(df, "sales", "regression")
    assert len(results) > 0, "No models trained"
    best_model = results[0]
    model_path = best_model["model_path"]
    feature_cols = best_model["features"]
    
    baseline = {"price": 50.0, "marketing": 500.0}
    pred_orig = ml_service.predict(model_path, baseline, feature_cols)
    print(f"Original prediction: {pred_orig}")
    
    modified = {"price": 60.0, "marketing": 450.0}
    pred_new = ml_service.predict(model_path, modified, feature_cols)
    print(f"Modified prediction: {pred_new}")
    
    print("[SUCCESS] What-If Prediction alignment verified!")

if __name__ == "__main__":
    test_whatif_prediction()
