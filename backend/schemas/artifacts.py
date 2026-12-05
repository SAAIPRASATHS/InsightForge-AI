from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field


class ArtifactFile(BaseModel):
    path: str
    size_bytes: Optional[int] = None


class TrainingArtifactManifest(BaseModel):
    model_config = {"protected_namespaces": ()}
    schema_version: str = "1.0"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    project_id: int
    dataset_id: int
    run_id: str

    model_name: str
    algorithm: str
    task_type: str
    target_column: str
    feature_columns: list[str]

    metrics: dict[str, Any] = Field(default_factory=dict)
    hyperparameters: dict[str, Any] = Field(default_factory=dict)
    files: dict[str, ArtifactFile] = Field(default_factory=dict)
    tracker: Optional[dict[str, Any]] = None
