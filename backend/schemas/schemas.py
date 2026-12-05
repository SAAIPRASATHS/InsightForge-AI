"""InsightForge AI — Pydantic Schemas"""

from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, EmailStr, Field, field_validator
import re


# ═══════════════════════════════════════════════════════════════════════════════
# AUTH SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    avatar_url: Optional[str] = None
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ═══════════════════════════════════════════════════════════════════════════════
# PROJECT SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    tags: list[str] = []


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    status: str
    tags: list[str]
    owner_id: int
    created_at: datetime
    updated_at: datetime
    dataset_count: int = 0
    insight_count: int = 0

    model_config = {"from_attributes": True}


# ═══════════════════════════════════════════════════════════════════════════════
# DATASET SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class DatasetResponse(BaseModel):
    id: int
    project_id: int
    name: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    status: str
    row_count: Optional[int]
    column_count: Optional[int]
    column_info: Optional[dict]
    ai_description: Optional[str]
    ai_business_context: Optional[str]
    health_score: Optional[float]
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetPreview(BaseModel):
    columns: list[dict]  # [{name, type, dtype, null_count, unique_count, sample_values}]
    rows: list[dict] = []
    sample_rows: list[dict] = []  # Alias for backward compatibility
    row_count: int
    column_count: int
    missing_cells: Optional[int] = 0
    duplicate_rows: Optional[int] = 0
    memory_mb: Optional[float] = 0.0
    file_size_bytes: Optional[int] = 0
    detected_type: Optional[str] = "Tabular Business Dataset"


# ═══════════════════════════════════════════════════════════════════════════════
# INSIGHT SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class InsightResponse(BaseModel):
    id: int
    project_id: int
    dataset_id: int
    agent_name: str
    title: str
    summary: str
    detailed_explanation: Optional[str]
    recommendation: Optional[str]
    insight_type: str
    severity: str
    confidence_score: Optional[float]
    impact_score: Optional[float]
    chart_spec: Optional[dict]
    chart_type: Optional[str]
    affected_columns: Optional[list]
    is_starred: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ═══════════════════════════════════════════════════════════════════════════════
# ML SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class AutoMLRequest(BaseModel):
    dataset_id: int
    target_column: str
    task_type: Optional[str] = None  # auto-detect if None
    feature_columns: Optional[list[str]] = None  # use all if None
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)


class MLModelResponse(BaseModel):
    id: int
    name: str
    algorithm: str
    task_type: str
    target_column: str
    feature_columns: Optional[list[str]] = None
    metrics: Optional[dict]
    feature_importance: Optional[dict]
    is_best: bool
    training_duration_seconds: Optional[float]
    ai_explanation: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class PredictRequest(BaseModel):
    features: dict[str, Any]


class PredictResponse(BaseModel):
    prediction: Any
    model_id: int


# ═══════════════════════════════════════════════════════════════════════════════
# FORECAST SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class ForecastRequest(BaseModel):
    dataset_id: int
    target_column: str
    date_column: str
    periods: int = Field(default=30, ge=1, le=365)
    algorithm: str = "prophet"  # prophet or arima


class ForecastResponse(BaseModel):
    id: int
    target_column: str
    date_column: str
    algorithm: str
    forecast_periods: int
    forecast_data: Optional[dict]
    chart_spec: Optional[dict]
    mae: Optional[float]
    rmse: Optional[float]
    mape: Optional[float]
    ai_interpretation: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ═══════════════════════════════════════════════════════════════════════════════
# CHAT SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class ChatMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[int] = None


class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    chart_spec: Optional[dict]
    sql_query: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ═══════════════════════════════════════════════════════════════════════════════
# WHAT-IF SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class WhatIfScenario(BaseModel):
    dataset_id: int
    model_id: int
    changes: dict[str, Any]  # {"price": 1.1, "marketing_budget": 0.9}  (multipliers or absolutes)
    description: Optional[str] = None


class WhatIfResult(BaseModel):
    scenario: dict
    original_prediction: float
    new_prediction: float
    delta: float
    delta_pct: float
    ai_interpretation: str


# ═══════════════════════════════════════════════════════════════════════════════
# REPORT SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class ReportRequest(BaseModel):
    project_id: int
    title: str = "InsightForge AI Report"
    format: str = "pdf"  # pdf, pptx, docx
    include_insights: bool = True
    include_ml: bool = True
    include_forecast: bool = True
    include_recommendations: bool = True


class ReportResponse(BaseModel):
    id: int
    title: str
    format: str
    status: str
    file_path: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ═══════════════════════════════════════════════════════════════════════════════
# HEALTH SCORE SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class DataHealthScore(BaseModel):
    overall_score: float  # 0-100
    completeness: float
    accuracy: float
    consistency: float
    uniqueness: float
    validity: float
    bias_risk: float
    privacy_risk: float
    grade: str  # A, B, C, D, F
    suggestions: list[str]
    critical_issues: list[str]


# ═══════════════════════════════════════════════════════════════════════════════
# AGENT STATUS SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════
class AgentStatus(BaseModel):
    agent_name: str
    status: str  # pending, running, done, error
    progress: int  # 0-100
    result_summary: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class PipelineStatus(BaseModel):
    dataset_id: int
    agents: list[AgentStatus]
    overall_progress: int
    is_complete: bool
