"""InsightForge AI — ML Model ORM"""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Text, Integer, Float, DateTime, ForeignKey, JSON, Enum, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from core.database import Base


class MLTaskType(str, enum.Enum):
    REGRESSION = "regression"
    CLASSIFICATION = "classification"
    CLUSTERING = "clustering"


class MLModel(Base):
    __tablename__ = "ml_models"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(100), nullable=False)  # xgboost, random_forest, etc.
    task_type: Mapped[MLTaskType] = mapped_column(Enum(MLTaskType))
    target_column: Mapped[str] = mapped_column(String(255), nullable=False)
    feature_columns: Mapped[list] = mapped_column(JSON, default=list)

    # Model file
    model_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    is_best: Mapped[bool] = mapped_column(Boolean, default=False)

    # Performance metrics
    metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # e.g. {"accuracy": 0.92, "f1": 0.91, "r2": null, "rmse": null, "cv_scores": [...]}

    # Explainability
    feature_importance: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    shap_values_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    shap_summary_chart: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Plotly spec

    # Hyperparameters
    hyperparameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # AI explanation
    ai_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    training_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="ml_models")  # noqa: F821
