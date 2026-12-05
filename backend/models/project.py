"""InsightForge AI — Project & Dataset ORM Models"""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Text, Integer, Float, Boolean, DateTime, ForeignKey, JSON, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from core.database import Base


class DatasetStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class ProjectStatus(str, enum.Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    PROCESSING = "processing"


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus), default=ProjectStatus.ACTIVE
    )
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="projects")  # noqa: F821
    datasets: Mapped[list["Dataset"]] = relationship("Dataset", back_populates="project", cascade="all, delete-orphan")
    insights: Mapped[list["Insight"]] = relationship("Insight", back_populates="project", cascade="all, delete-orphan")  # noqa: F821
    ml_models: Mapped[list["MLModel"]] = relationship("MLModel", back_populates="project", cascade="all, delete-orphan")  # noqa: F821
    forecasts: Mapped[list["ForecastResult"]] = relationship("ForecastResult", back_populates="project", cascade="all, delete-orphan")  # noqa: F821
    reports: Mapped[list["Report"]] = relationship("Report", back_populates="project", cascade="all, delete-orphan")  # noqa: F821


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # csv, excel, json, sqlite
    status: Mapped[DatasetStatus] = mapped_column(
        Enum(DatasetStatus), default=DatasetStatus.UPLOADED
    )

    # Dataset metadata (populated after processing)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_info: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # schema info
    sample_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # first 10 rows

    # AI-generated understanding
    ai_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_business_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_target_variables: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    ai_ml_problems: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Health score
    health_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    health_details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # EDA results (stored after pipeline; list of chart specs)
    eda_results: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Descriptive statistics (describe() + skewness, kurtosis, mode)
    descriptive_stats: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="datasets")


class AgentRun(Base):
    """Tracks multi-agent pipeline executions."""
    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending, running, done, error
    progress: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    result_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
