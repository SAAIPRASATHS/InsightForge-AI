import pandas as pd
import numpy as np
from pathlib import Path
from services.ml_service import ml_service
from services.data_service import data_analysis_service
from api.routers.reports import _generate_pdf, _generate_pptx, _generate_docx

class DummyObj:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)

def run_tests():
    print("--- 1. Testing AutoML Training & Accuracy ---")
    np.random.seed(42)
    df = pd.DataFrame({
        "feature1": np.random.randn(100),
        "feature2": np.random.randn(100) * 2,
        "feature3": np.random.choice(["A", "B", "C"], 100),
        "target_reg": np.random.randn(100) * 10,
        "target_cls": np.random.choice(["High", "Low"], 100),
    })

    # Train regression
    reg_results = ml_service.train_all_models(df, "target_reg", "regression")
    print(f"Regression models trained: {len(reg_results)}")
    for r in reg_results:
        print(f"  - {r['name']}: R2={r['metrics'].get('r2'):.4f}, MAE={r['metrics'].get('mae'):.4f}")

    # Train classification
    cls_results = ml_service.train_all_models(df, "target_cls", "classification")
    print(f"\nClassification models trained: {len(cls_results)}")
    for r in cls_results:
        print(f"  - {r['name']}: Acc={r['metrics'].get('accuracy'):.4f}, F1={r['metrics'].get('f1'):.4f}")

    print("\n--- 2. Testing Data Health Score ---")
    health = data_analysis_service.compute_health_score(df)
    print(f"Overall Health Score: {health['overall_score']} (Grade {health['grade']})")

    print("\n--- 3. Testing Executive Report Generation ---")
    reports_dir = Path("./test_reports")
    reports_dir.mkdir(exist_ok=True)

    dummy_insights = [
        DummyObj(id=1, title="Revenue Growth", summary="Revenue expanded 15% in Q4.", recommendation="Focus marketing on high-LTV segment", severity="high", confidence_score=0.95),
        DummyObj(id=2, title="Low Churn", summary="Customer churn dropped to 2.1%.", recommendation="Expand loyalty program", severity="medium", confidence_score=0.92)
    ]
    dummy_best_model = DummyObj(id=1, algorithm="LightGBM", task_type=DummyObj(value="classification"), is_best=True, metrics={"accuracy": 0.968, "f1": 0.966}, ai_explanation="LightGBM selected based on superior accuracy.", feature_importance={"feature2": 0.55, "feature1": 0.45}, training_duration_seconds=1.5)
    dummy_ml_models = [dummy_best_model]
    dummy_datasets = [DummyObj(id=1, name="Test Sales Dataset", row_count=100, column_count=5, health_score=94.0, file_type="csv")]

    pdf_path = _generate_pdf(reports_dir, 1, "Test PDF Report", dummy_insights, dummy_ml_models, dummy_best_model, [], dummy_datasets)
    print(f"PDF generated: {pdf_path} ({pdf_path.stat().st_size} bytes)")

    pptx_path = _generate_pptx(reports_dir, 1, "Test PPTX Report", dummy_insights, dummy_ml_models, dummy_best_model, [], dummy_datasets)
    print(f"PPTX generated: {pptx_path} ({pptx_path.stat().st_size} bytes)")

    docx_path = _generate_docx(reports_dir, 1, "Test DOCX Report", dummy_insights, dummy_ml_models, dummy_best_model, [], dummy_datasets)
    print(f"DOCX generated: {docx_path} ({docx_path.stat().st_size} bytes)")

    print("\n[SUCCESS] All Backend Tests Passed!")

if __name__ == "__main__":
    run_tests()
