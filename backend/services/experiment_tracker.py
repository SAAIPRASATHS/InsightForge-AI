from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from core.config import settings


class ExperimentTracker:
    def log_training(
        self,
        *,
        run_name: str,
        params: dict[str, Any],
        metrics: dict[str, float],
        artifact_dir: Path,
    ) -> Optional[dict[str, Any]]:
        raise NotImplementedError


class NoOpTracker(ExperimentTracker):
    def log_training(
        self,
        *,
        run_name: str,
        params: dict[str, Any],
        metrics: dict[str, float],
        artifact_dir: Path,
    ) -> Optional[dict[str, Any]]:
        return None


class MLflowTracker(ExperimentTracker):
    def __init__(self, *, tracking_uri: str, experiment_name: str):
        import mlflow

        self._mlflow = mlflow
        if tracking_uri:
            self._mlflow.set_tracking_uri(tracking_uri)
        self._mlflow.set_experiment(experiment_name)

    def log_training(
        self,
        *,
        run_name: str,
        params: dict[str, Any],
        metrics: dict[str, float],
        artifact_dir: Path,
    ) -> Optional[dict[str, Any]]:
        with self._mlflow.start_run(run_name=run_name) as run:
            for k, v in (params or {}).items():
                try:
                    self._mlflow.log_param(k, v)
                except Exception:
                    self._mlflow.log_param(k, str(v))

            for k, v in (metrics or {}).items():
                if v is None:
                    continue
                try:
                    self._mlflow.log_metric(k, float(v))
                except Exception:
                    continue

            try:
                self._mlflow.log_artifacts(str(artifact_dir))
            except Exception:
                pass

            return {
                "type": "mlflow",
                "run_id": run.info.run_id,
                "tracking_uri": self._mlflow.get_tracking_uri(),
                "experiment_id": run.info.experiment_id,
            }


def get_experiment_tracker() -> ExperimentTracker:
    if not getattr(settings, "ENABLE_MLFLOW", False):
        return NoOpTracker()

    try:
        return MLflowTracker(
            tracking_uri=getattr(settings, "MLFLOW_TRACKING_URI", ""),
            experiment_name=getattr(settings, "MLFLOW_EXPERIMENT", "InsightForge AI"),
        )
    except Exception:
        return NoOpTracker()
