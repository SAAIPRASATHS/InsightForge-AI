"""
InsightForge AI — ML Service
AutoML pipeline: train multiple models, evaluate, pick best, generate SHAP explanations.
"""
from __future__ import annotations

import os
import time
import pickle
import json
import re
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from typing import Optional, Union, Callable
from pathlib import Path
from loguru import logger

try:
    from sklearn.pipeline import Pipeline
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.model_selection import train_test_split, cross_val_score, RandomizedSearchCV
    from sklearn.preprocessing import LabelEncoder, StandardScaler, OrdinalEncoder
    from sklearn.metrics import (
        accuracy_score, f1_score, precision_score, recall_score,
        r2_score, mean_squared_error, mean_absolute_error,
        silhouette_score
    )
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
    from sklearn.linear_model import LogisticRegression, LinearRegression
    from sklearn.cluster import KMeans
    SKLEARN_AVAILABLE = True
    # Backward compatibility patch for unpickling models created with older/newer sklearn versions
    import sklearn.compose._column_transformer
    if not hasattr(sklearn.compose._column_transformer, '_RemainderColsList'):
        class _RemainderColsList(list):
            pass
        sklearn.compose._column_transformer._RemainderColsList = _RemainderColsList

    import sklearn.impute
    if hasattr(sklearn.impute, "SimpleImputer"):
        # Monkey patch SimpleImputer.__getattr__ for missing internal attributes like _fill_dtype
        _orig_simple_imputer_getattr = getattr(sklearn.impute.SimpleImputer, "__getattr__", None)

        def _patched_simple_imputer_getattr(self, name):
            if name == "_fill_dtype":
                val = getattr(self.statistics_, "dtype", None) if hasattr(self, "statistics_") and self.statistics_ is not None else None
                setattr(self, "_fill_dtype", val)
                return val
            if _orig_simple_imputer_getattr:
                return _orig_simple_imputer_getattr(self, name)
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

        sklearn.impute.SimpleImputer.__getattr__ = _patched_simple_imputer_getattr
except ImportError:
    SKLEARN_AVAILABLE = False
    logger.warning("scikit-learn not available")

try:
    import xgboost as xgb
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False
    logger.warning("XGBoost not available")

try:
    import lightgbm as lgb
    LIGHTGBM_AVAILABLE = True
except ImportError:
    LIGHTGBM_AVAILABLE = False
    logger.warning("LightGBM not available")

try:
    from catboost import CatBoostClassifier, CatBoostRegressor
    CATBOOST_AVAILABLE = True
except ImportError:
    CATBOOST_AVAILABLE = False
    logger.warning("CatBoost not available, skipping.")

try:
    import shap
    SHAP_AVAILABLE = True
except Exception as e:
    SHAP_AVAILABLE = False
    logger.warning(f"SHAP not available ({e}), skipping explainability.")

from core.config import settings
from schemas.artifacts import TrainingArtifactManifest, ArtifactFile
from services.experiment_tracker import get_experiment_tracker


class MLService:
    """AutoML service: detects task type, trains models, evaluates, returns leaderboard."""

    def __init__(self):
        self.model_dir = Path(settings.ML_MODEL_DIR)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.tracker = get_experiment_tracker()

    def _slug(self, value: str) -> str:
        value = value.strip().lower()
        value = re.sub(r"[^a-z0-9]+", "_", value)
        value = value.strip("_")
        return value or "model"

    def _jsonable(self, value):
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            return {str(k): self._jsonable(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [self._jsonable(v) for v in value]
        return str(value)

    def detect_task_type(self, df: pd.DataFrame, target_column: str) -> str:
        """Automatically detect if target is regression, classification, or clustering."""
        if target_column not in df.columns:
            return "clustering"

        target = df[target_column].dropna()

        if target.dtype == object or str(target.dtype).startswith("cat"):
            return "classification"

        n_unique = target.nunique()
        n_total = len(target)
        if n_unique <= 20 and n_unique / n_total < 0.05:
            return "classification"

        return "regression"

    def preprocess(
        self,
        df: pd.DataFrame,
        target_column: str,
        feature_columns: Optional[list[str]] = None,
        task_type: Optional[str] = None,
    ) -> tuple:
        """Prepare features and target for ML training by identifying types."""
        df = df.copy()

        # Validate target_column exists in df
        if target_column not in df.columns:
            valid_targets = [c for c in df.columns if not c.lower().endswith("id")]
            if valid_targets:
                target_column = valid_targets[-1]
                logger.warning(f"Target column not found in dataset. Falling back to '{target_column}'")
            else:
                target_column = df.columns[-1]

        if feature_columns:
            features = [c for c in feature_columns if c in df.columns and c != target_column]
        else:
            candidate_features = []
            for c in df.columns:
                if c == target_column:
                    continue
                c_lower = c.lower()
                if c_lower.endswith("_id") or c_lower == "id" or "email" in c_lower or "uuid" in c_lower or "phone" in c_lower:
                    continue
                if (df[c].dtype == object or str(df[c].dtype).startswith("cat")) and df[c].nunique() > 0.85 * len(df) and len(df) > 10:
                    continue
                candidate_features.append(c)
            features = candidate_features if candidate_features else [c for c in df.columns if c != target_column]

        df = df.dropna(subset=[target_column])

        X = df[features].copy()
        y = df[target_column].copy()

        # Preprocess features: datetimes and booleans
        for col in list(X.columns):
            if pd.api.types.is_datetime64_any_dtype(X[col]):
                X[f"{col}_year"] = X[col].dt.year
                X[f"{col}_month"] = X[col].dt.month
                X[f"{col}_day"] = X[col].dt.day
                X = X.drop(columns=[col])
            elif X[col].dtype == object or str(X[col].dtype).startswith("cat"):
                try:
                    dt_series = pd.to_datetime(X[col], errors='coerce', format='mixed')
                    if dt_series.notna().sum() > 0.8 * len(dt_series):
                        X[f"{col}_year"] = dt_series.dt.year
                        X[f"{col}_month"] = dt_series.dt.month
                        X[f"{col}_day"] = dt_series.dt.day
                        X = X.drop(columns=[col])
                except Exception:
                    pass
            elif X[col].dtype == bool:
                X[col] = X[col].astype(int)

        numeric_features = X.select_dtypes(include=["number"]).columns.tolist()
        categorical_features = X.select_dtypes(include=["object", "category"]).columns.tolist()

        label_encoder = None
        if task_type == "classification" or y.dtype == object or str(y.dtype).startswith("cat"):
            label_encoder = LabelEncoder()
            y = label_encoder.fit_transform(y.astype(str))

        return X, y, target_column, features, numeric_features, categorical_features, label_encoder

    def train_all_models(
        self,
        df: pd.DataFrame,
        target_column: str,
        task_type: str,
        feature_columns: Optional[list[str]] = None,
        test_size: float = 0.2,
        *,
        project_id: Optional[int] = None,
        dataset_id: Optional[int] = None,
        run_id: Optional[str] = None,
        artifact_root: Optional[str] = None,
        progress_callback: Optional[Callable[[dict], None]] = None,
    ) -> list[dict]:
        """Train all models inside a stateful Pipeline and return leaderboard results."""
        if task_type == "clustering" or (target_column not in df.columns and task_type != "classification" and task_type != "regression"):
            features = feature_columns or [c for c in df.columns if not c.lower().endswith("id")]
            return self._run_clustering(df[features], features)

        X, y, target_column, features, numeric_features, categorical_features, label_encoder = self.preprocess(
            df, target_column, feature_columns, task_type=task_type
        )

        if len(X) < 4:
            logger.warning("Dataset contains too few samples for ML training.")
            return []

        # Stratified split for classification if sufficient class samples exist
        stratify = None
        if task_type == "classification" and len(np.unique(y)) > 1:
            class_counts = pd.Series(y).value_counts()
            if class_counts.min() >= 2:
                stratify = y

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42, stratify=stratify
        )

        # Dynamic ColumnTransformer construction
        transformers = []
        if numeric_features:
            numeric_transformer = Pipeline(steps=[
                ('imputer', SimpleImputer(strategy='median')),
                ('scaler', StandardScaler())
            ])
            transformers.append(('num', numeric_transformer, numeric_features))

        if categorical_features:
            categorical_transformer = Pipeline(steps=[
                ('imputer', SimpleImputer(strategy='constant', fill_value='missing')),
                ('encoder', OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1))
            ])
            transformers.append(('cat', categorical_transformer, categorical_features))

        if not transformers:
            all_cols = X.columns.tolist()
            categorical_transformer = Pipeline(steps=[
                ('imputer', SimpleImputer(strategy='constant', fill_value='missing')),
                ('encoder', OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1))
            ])
            transformers.append(('cat', categorical_transformer, all_cols))
            transformed_features = all_cols
        else:
            transformed_features = numeric_features + categorical_features

        preprocessor = ColumnTransformer(transformers=transformers)

        results = []

        if task_type == "regression":
            models = self._get_regression_models()
            metric_fn = self._evaluate_regression
        elif task_type == "classification":
            models = self._get_classification_models()
            metric_fn = self._evaluate_classification
        else:
            return self._run_clustering(X, features)

        total_models = len(models)
        if progress_callback:
            progress_callback({
                "event": "training_started",
                "total_models": total_models,
                "task_type": task_type,
                "target_column": target_column,
            })

        # Safe CV folds calculation
        if task_type == "classification":
            min_samples = pd.Series(y).value_counts().min() if len(y) > 0 else 0
            n_splits = min(5, len(y), min_samples)
        else:
            n_splits = min(5, len(y))

        for model_idx, (name, model_info) in enumerate(models.items()):
            if progress_callback:
                progress_callback({
                    "event": "model_begin",
                    "model_name": name,
                    "model_index": model_idx,
                    "total_models": total_models,
                })
            try:
                start = time.time()
                best_params = None

                if isinstance(model_info, tuple):
                    base_model, param_grid = model_info
                    pipeline = Pipeline(steps=[('preprocessor', preprocessor), ('model', base_model)])

                    if param_grid:
                        prefixed_grid = {f"model__{k}": v for k, v in param_grid.items()}
                        cv_folds = max(2, min(5, n_splits)) if n_splits >= 2 else None
                        if cv_folds:
                            scoring = "r2" if task_type == "regression" else "f1_weighted"
                            search = RandomizedSearchCV(
                                pipeline, param_distributions=prefixed_grid,
                                n_iter=min(15, max(5, len(param_grid) * 2)), cv=cv_folds, scoring=scoring, random_state=42, n_jobs=1
                            )
                            search.fit(X_train, y_train)
                            model = search.best_estimator_
                            best_params = self._jsonable(search.best_params_) if hasattr(search, "best_params_") else None
                        else:
                            pipeline.fit(X_train, y_train)
                            model = pipeline
                    else:
                        model = pipeline
                        model.fit(X_train, y_train)
                else:
                    pipeline = Pipeline(steps=[('preprocessor', preprocessor), ('model', model_info)])
                    model = pipeline
                    model.fit(X_train, y_train)

                duration = time.time() - start
                metrics = metric_fn(model, X_test, y_test)

                # Cross-validation calculation
                if n_splits >= 2:
                    try:
                        cv_scoring = "r2" if task_type == "regression" else "accuracy"
                        cv_scores = cross_val_score(model, X, y, cv=n_splits, scoring=cv_scoring, n_jobs=1)
                        metrics["cv_mean"] = float(np.mean(cv_scores))
                    except Exception:
                        metrics["cv_mean"] = float(metrics.get("accuracy", metrics.get("r2", 0.0)))
                else:
                    metrics["cv_mean"] = float(metrics.get("accuracy", metrics.get("r2", 0.0)))

                feature_imp = self._get_feature_importance(model, transformed_features)
                model.label_encoder_ = label_encoder

                safe_target_name = "".join(c for c in str(target_column) if c.isalnum() or c in "_-")
                resolved_run_id = run_id or "default"
                base_dir = Path(artifact_root) if artifact_root else self.model_dir
                if project_id is not None and dataset_id is not None:
                    base_dir = base_dir / str(project_id) / str(dataset_id) / resolved_run_id
                model_dir = base_dir / self._slug(f"{name}_{safe_target_name}")
                model_dir.mkdir(parents=True, exist_ok=True)

                model_path = model_dir / "model.pkl"
                with open(model_path, "wb") as f:
                    pickle.dump(model, f)

                shap_values_path = None
                shap_values = self.compute_shap(model, X_test)
                if shap_values:
                    shap_values_path = model_dir / "shap_values.json"
                    with open(shap_values_path, "w", encoding="utf-8") as f:
                        json.dump(shap_values, f)

                hyperparameters = {}
                try:
                    if best_params:
                        hyperparameters = best_params
                    else:
                        base_model = model.named_steps["model"] if isinstance(model, Pipeline) else model
                        if hasattr(base_model, "get_params"):
                            hyperparameters = self._jsonable(base_model.get_params())
                except Exception:
                    hyperparameters = {}

                manifest = TrainingArtifactManifest(
                    project_id=int(project_id) if project_id is not None else -1,
                    dataset_id=int(dataset_id) if dataset_id is not None else -1,
                    run_id=str(resolved_run_id),
                    model_name=str(name),
                    algorithm=str(name),
                    task_type=str(task_type),
                    target_column=str(target_column),
                    feature_columns=[str(c) for c in transformed_features],
                    metrics=self._jsonable(metrics) or {},
                    hyperparameters=hyperparameters or {},
                    files={
                        "model": ArtifactFile(path=str(model_path), size_bytes=os.path.getsize(model_path)),
                        **(
                            {"shap_values": ArtifactFile(path=str(shap_values_path), size_bytes=os.path.getsize(shap_values_path))}
                            if shap_values_path
                            else {}
                        ),
                    },
                )

                tracker_meta = self.tracker.log_training(
                    run_name=f"{project_id}:{dataset_id}:{resolved_run_id}:{self._slug(name)}",
                    params=manifest.hyperparameters,
                    metrics={k: v for k, v in metrics.items() if isinstance(v, (int, float))},
                    artifact_dir=model_dir,
                )
                if tracker_meta:
                    manifest.tracker = tracker_meta

                manifest_path = model_dir / "manifest.json"
                with open(manifest_path, "w", encoding="utf-8") as f:
                    json.dump(manifest.model_dump(mode="json"), f)

                result_entry = {
                    "name": name,
                    "algorithm": name,
                    "model_path": str(model_path),
                    "metrics": metrics,
                    "feature_importance": feature_imp,
                    "training_duration_seconds": duration,
                    "features": transformed_features,
                    "hyperparameters": manifest.hyperparameters,
                    "artifact_manifest": manifest.model_dump(mode="json"),
                    "shap_values_path": str(shap_values_path) if shap_values_path else None,
                }
                results.append(result_entry)
                logger.info(f"[ML] Trained {name} — score: {metrics.get('cv_mean', 'N/A'):.4f}")

                if progress_callback:
                    progress_callback({
                        "event": "model_done",
                        "model_name": name,
                        "model_index": model_idx,
                        "total_models": total_models,
                        "metrics": self._jsonable(metrics),
                        "feature_importance": self._jsonable(
                            dict(list(feature_imp.items())[:8]) if feature_imp else {}
                        ),
                        "training_duration_seconds": round(duration, 2),
                        "completed": model_idx + 1,
                    })

            except Exception as e:
                logger.error(f"[ML] Failed to train {name}: {e}")
                if progress_callback:
                    progress_callback({
                        "event": "model_error",
                        "model_name": name,
                        "model_index": model_idx,
                        "total_models": total_models,
                        "error": str(e),
                    })

        if task_type == "regression":
            results.sort(key=lambda r: r["metrics"].get("r2", -999), reverse=True)
        else:
            results.sort(key=lambda r: r["metrics"].get("f1", 0), reverse=True)

        if results:
            results[0]["is_best"] = True

        if progress_callback:
            best = results[0] if results else {}
            progress_callback({
                "event": "training_complete",
                "total_models": total_models,
                "trained": len(results),
                "best_model": best.get("name"),
                "best_metrics": self._jsonable(best.get("metrics", {})),
            })

        return results

    def _get_regression_models(self) -> dict:
        models = {
            "Random Forest": (RandomForestRegressor(random_state=42, n_jobs=-1), {
                "n_estimators": [100, 200, 300, 500],
                "max_depth": [None, 10, 20, 30, 50],
                "min_samples_split": [2, 5, 10],
                "min_samples_leaf": [1, 2, 4],
                "max_features": ["sqrt", "log2", None],
            }),
            "Linear Regression": (LinearRegression(), {}),
        }
        if XGBOOST_AVAILABLE:
            models["XGBoost"] = (xgb.XGBRegressor(random_state=42, verbosity=0), {
                "n_estimators": [100, 200, 300, 500],
                "max_depth": [3, 5, 7, 9, 12],
                "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
                "subsample": [0.7, 0.8, 0.9, 1.0],
                "colsample_bytree": [0.7, 0.8, 0.9, 1.0],
                "reg_alpha": [0, 0.01, 0.1],
                "reg_lambda": [1, 1.5, 2],
            })
        if LIGHTGBM_AVAILABLE:
            models["LightGBM"] = (lgb.LGBMRegressor(random_state=42, verbose=-1), {
                "n_estimators": [100, 200, 300, 500],
                "num_leaves": [31, 50, 80, 120],
                "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
                "feature_fraction": [0.7, 0.8, 0.9, 1.0],
                "bagging_fraction": [0.7, 0.8, 0.9, 1.0],
                "bagging_freq": [0, 5],
                "min_child_samples": [5, 10, 20],
            })
        if CATBOOST_AVAILABLE:
            models["CatBoost"] = (CatBoostRegressor(random_state=42, verbose=0), {
                "iterations": [100, 200, 300, 500],
                "depth": [4, 6, 8, 10],
                "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
                "l2_leaf_reg": [1, 3, 5, 7],
            })
        return models

    def _get_classification_models(self) -> dict:
        models = {
            "Random Forest": (RandomForestClassifier(random_state=42, n_jobs=-1, class_weight="balanced"), {
                "n_estimators": [100, 200, 300, 500],
                "max_depth": [None, 10, 20, 30, 50],
                "min_samples_split": [2, 5, 10],
                "min_samples_leaf": [1, 2, 4],
                "max_features": ["sqrt", "log2", None],
            }),
            "Logistic Regression": (LogisticRegression(max_iter=5000, random_state=42, class_weight="balanced"), {
                "C": [0.001, 0.01, 0.1, 1.0, 10.0, 100.0],
                "solver": ["lbfgs", "liblinear", "saga"],
                "penalty": ["l2"],
            }),
        }
        if XGBOOST_AVAILABLE:
            models["XGBoost"] = (xgb.XGBClassifier(random_state=42, verbosity=0, eval_metric="logloss"), {
                "n_estimators": [100, 200, 300, 500],
                "max_depth": [3, 5, 7, 9, 12],
                "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
                "subsample": [0.7, 0.8, 0.9, 1.0],
                "colsample_bytree": [0.7, 0.8, 0.9, 1.0],
                "scale_pos_weight": [1, 2, 5],
                "reg_alpha": [0, 0.01, 0.1],
                "reg_lambda": [1, 1.5, 2],
            })
        if LIGHTGBM_AVAILABLE:
            models["LightGBM"] = (lgb.LGBMClassifier(random_state=42, verbose=-1, is_unbalance=True), {
                "n_estimators": [100, 200, 300, 500],
                "num_leaves": [31, 50, 80, 120],
                "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
                "feature_fraction": [0.7, 0.8, 0.9, 1.0],
                "bagging_fraction": [0.7, 0.8, 0.9, 1.0],
                "bagging_freq": [0, 5],
                "min_child_samples": [5, 10, 20],
            })
        if CATBOOST_AVAILABLE:
            models["CatBoost"] = (CatBoostClassifier(random_state=42, verbose=0, auto_class_weights="Balanced"), {
                "iterations": [100, 200, 300, 500],
                "depth": [4, 6, 8, 10],
                "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
                "l2_leaf_reg": [1, 3, 5, 7],
            })
        return models

    def _evaluate_regression(self, model, X_test, y_test) -> dict:
        y_pred = model.predict(X_test)
        return {
            "r2": float(r2_score(y_test, y_pred)),
            "mae": float(mean_absolute_error(y_test, y_pred)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, y_pred))),
        }

    def _evaluate_classification(self, model, X_test, y_test) -> dict:
        y_pred = model.predict(X_test)
        avg = "weighted"
        return {
            "accuracy": float(accuracy_score(y_test, y_pred)),
            "f1": float(f1_score(y_test, y_pred, average=avg, zero_division=0)),
            "precision": float(precision_score(y_test, y_pred, average=avg, zero_division=0)),
            "recall": float(recall_score(y_test, y_pred, average=avg, zero_division=0)),
        }

    def _run_clustering(self, X: pd.DataFrame, features: list[str]) -> list[dict]:
        """K-Means clustering with silhouette score."""
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X.select_dtypes(include=["number"]).fillna(0))

        results = []
        for k in [3, 4, 5]:
            model = KMeans(n_clusters=k, random_state=42, n_init=10)
            labels = model.fit_predict(X_scaled)
            score = float(silhouette_score(X_scaled, labels))
            results.append({
                "name": f"KMeans (k={k})",
                "algorithm": "kmeans",
                "metrics": {"silhouette_score": score, "n_clusters": k},
                "feature_importance": {},
                "training_duration_seconds": 0.0,
                "is_best": False,
            })

        results.sort(key=lambda r: r["metrics"]["silhouette_score"], reverse=True)
        if results:
            results[0]["is_best"] = True
        return results

    def _get_feature_importance(self, model, features: list[str]) -> dict:
        """Extract feature importance from tree-based models inside Pipeline."""
        try:
            base_model = model.named_steps['model'] if isinstance(model, Pipeline) else model
            if hasattr(base_model, "feature_importances_"):
                importances = base_model.feature_importances_
                fi = dict(zip(features, importances.tolist()))
                return dict(sorted(fi.items(), key=lambda x: x[1], reverse=True))
            elif hasattr(base_model, "coef_"):
                coef = np.abs(base_model.coef_).flatten()
                if len(coef) == len(features):
                    fi = dict(zip(features, coef.tolist()))
                    return dict(sorted(fi.items(), key=lambda x: x[1], reverse=True))
        except Exception as e:
            logger.warning(f"Feature importance extraction failed: {e}")
        return {}

    def compute_shap(self, model, X_test: pd.DataFrame) -> Optional[dict]:
        """Compute SHAP values and return summary data."""
        if not SHAP_AVAILABLE:
            return None
        try:
            if isinstance(model, Pipeline):
                base_model = model.named_steps['model']
                X_eval = model.named_steps['preprocessor'].transform(X_test[:100])
            else:
                base_model = model
                X_eval = X_test[:100]

            if hasattr(base_model, "feature_importances_"):
                explainer = shap.TreeExplainer(base_model)
            else:
                explainer = shap.LinearExplainer(base_model, X_eval)

            shap_values = explainer.shap_values(X_eval)
            if isinstance(shap_values, list):
                shap_values = shap_values[1]

            mean_shap = np.abs(shap_values).mean(axis=0)
            shap_dict = dict(zip(X_test.columns.tolist(), mean_shap.tolist()))
            return dict(sorted(shap_dict.items(), key=lambda x: x[1], reverse=True))
        except Exception as e:
            logger.warning(f"SHAP computation failed: {e}")
            return None

    def predict(self, model_path: str, data: dict, features: Optional[list] = None) -> Union[float, str]:
        """Run real-time inference on a dictionary of features with robust feature alignment."""
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model file not found at path: {model_path}")

        with open(model_path, "rb") as f:
            model = pickle.load(f)

        def _fix_imputers(obj):
            if type(obj).__name__ == "SimpleImputer":
                if not hasattr(obj, "_fill_dtype"):
                    setattr(obj, "_fill_dtype", getattr(obj.statistics_, "dtype", None) if hasattr(obj, "statistics_") and obj.statistics_ is not None else None)
            if hasattr(obj, "named_steps"):
                for step in obj.named_steps.values():
                    _fix_imputers(step)
            if hasattr(obj, "transformers_"):
                for item in obj.transformers_:
                    if isinstance(item, tuple) and len(item) >= 2:
                        _fix_imputers(item[1])
            if hasattr(obj, "steps"):
                for item in obj.steps:
                    if isinstance(item, tuple) and len(item) >= 2:
                        _fix_imputers(item[1])

        try:
            _fix_imputers(model)
        except Exception:
            pass
        
        df = pd.DataFrame([data])

        # Determine target feature columns expected by the model
        target_features = features
        if not target_features:
            if hasattr(model, "feature_names_in_"):
                target_features = list(model.feature_names_in_)
            elif hasattr(model, "named_steps") and "preprocessor" in model.named_steps:
                preproc = model.named_steps["preprocessor"]
                if hasattr(preproc, "feature_names_in_"):
                    target_features = list(preproc.feature_names_in_)

        if target_features:
            for col in target_features:
                if col not in df.columns:
                    # Look for case-insensitive match or substring match in input data
                    found = False
                    for dcol, dval in data.items():
                        if col.lower() == str(dcol).lower() or col.lower() in str(dcol).lower():
                            df[col] = dval
                            found = True
                            break
                    if not found:
                        # Default numeric feature to 0.0 or categorical to empty string
                        df[col] = 0.0

            df = df[target_features]
            
        pred = model.predict(df)[0]
        
        if hasattr(model, "label_encoder_") and model.label_encoder_ is not None:
            try:
                pred = model.label_encoder_.inverse_transform([pred])[0]
            except Exception:
                pass
            
        if isinstance(pred, (np.floating, float)):
            return float(pred)
        elif isinstance(pred, (np.integer, int)):
            return int(pred)
        return str(pred)


ml_service = MLService()
