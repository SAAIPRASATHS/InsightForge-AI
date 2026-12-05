"""InsightForge AI — Insight ORM Model"""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Text, Integer, Float, DateTime, ForeignKey, JSON, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from core.database import Base


class InsightType(str, enum.Enum):
    TREND = "trend"
    ANOMALY = "anomaly"
    CORRELATION = "correlation"
    OPPORTUNITY = "opportunity"
    RISK = "risk"
    SEASONALITY = "seasonality"
    CUSTOMER_BEHAVIOR = "customer_behavior"
    REVENUE_LEAK = "revenue_leak"
    FORECAST = "forecast"
    GENERAL = "general"


class InsightSeverity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Insight(Base):
    __tablename__ = "insights"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Content
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Classification
    insight_type: Mapped[InsightType] = mapped_column(
        Enum(InsightType), default=InsightType.GENERAL
    )
    severity: Mapped[InsightSeverity] = mapped_column(
        Enum(InsightSeverity), default=InsightSeverity.MEDIUM
    )
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0.0-1.0
    impact_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0.0-1.0

    # Visualization data (Plotly JSON)
    chart_spec: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    chart_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Supporting data
    affected_columns: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    supporting_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    is_starred: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="insights")  # noqa: F821
