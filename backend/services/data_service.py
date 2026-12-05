"""
InsightForge AI — Data Analysis & Storage Services
All metrics computed exclusively from the uploaded DataFrame. No hardcoded values.
"""
from __future__ import annotations

import os
import re
import uuid
import shutil
import json
from pathlib import Path
from typing import Optional
from loguru import logger
from core.config import settings

try:
    import numpy as np
    import pandas as pd
    DATA_DEPS_AVAILABLE = True
except ImportError:
    DATA_DEPS_AVAILABLE = False
    logger.warning("numpy/pandas not installed — data analysis features unavailable")


class StorageService:
    """Manages file uploads and storage."""

    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.reports_dir = Path(settings.REPORTS_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def save_upload(self, file_content: bytes, original_filename: str, project_id: int) -> str:
        """Save uploaded file, return storage path."""
        project_dir = self.upload_dir / str(project_id)
        project_dir.mkdir(parents=True, exist_ok=True)
        unique_id = uuid.uuid4().hex[:8]
        filename = f"{unique_id}_{original_filename}"
        file_path = project_dir / filename
        file_path.write_bytes(file_content)
        logger.info(f"Saved upload: {file_path}")
        return str(file_path)

    def delete_file(self, file_path: str) -> None:
        path = Path(file_path)
        if path.exists():
            path.unlink()
            logger.info(f"Deleted file: {file_path}")

    def validate_dataset_file(
        self,
        file_content: bytes,
        file_type: str,
        filename: str = "",
    ) -> dict:
        """
        Pre-flight validation of an uploaded dataset *before* it is persisted.

        Returns a dict with shape info (rows, columns, sheet names for Excel).
        Raises ValueError with a user-facing message for any of:
          - empty file (0 bytes)
          - unparseable content for the declared type
          - duplicate column names (after stripping whitespace)
          - no data rows (headers only / blank lines)
        """
        if not file_content or len(file_content) == 0:
            raise ValueError("Uploaded file is empty (0 bytes).")

        if not DATA_DEPS_AVAILABLE:
            raise ValueError("Data analysis dependencies (pandas) are not available.")

        import io

        ftype = file_type.lower()
        try:
            if ftype == "csv":
                df = pd.read_csv(io.BytesIO(file_content), low_memory=False)
                # pandas silently mangles duplicate headers ("a", "a" -> "a", "a.1"),
                # so read the raw header row separately to detect true duplicates.
                header_row = pd.read_csv(
                    io.BytesIO(file_content), header=None, nrows=1, low_memory=False
                )
                raw_headers = header_row.iloc[0].tolist() if len(header_row) else []
                sheets = None
            elif ftype in ("excel", "xlsx", "xls"):
                engine = "openpyxl" if ftype in ("excel", "xlsx") else "xlrd"
                xls = pd.ExcelFile(io.BytesIO(file_content), engine=engine)
                sheets = xls.sheet_names
                df = pd.read_excel(xls, sheet_name=0)
                header_row = pd.read_excel(xls, sheet_name=0, header=None, nrows=1)
                raw_headers = header_row.iloc[0].tolist() if len(header_row) else []
            elif ftype == "json":
                df = pd.read_json(io.BytesIO(file_content))
                raw_headers = list(df.columns)
                sheets = None
            elif ftype == "sqlite":
                # SQLite validation requires a real file path; defer to load_dataframe.
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
                    tmp.write(file_content)
                    tmp_path = tmp.name
                try:
                    df = self._load_sqlite(Path(tmp_path))
                finally:
                    Path(tmp_path).unlink(missing_ok=True)
                raw_headers = list(df.columns)
                sheets = None
            else:
                raise ValueError(f"Unsupported file type for validation: {file_type}")
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(
                f"Could not parse {filename or 'file'} as {ftype}: {str(e)}"
            )

        if df is None or len(df.columns) == 0:
            raise ValueError("File contains no columns.")

        # Normalize column names and detect duplicates from the raw header row
        cols = [str(c).strip() for c in raw_headers]
        seen = set()
        duplicates = []
        for c in cols:
            if c in seen:
                duplicates.append(c)
            seen.add(c)
        if duplicates:
            raise ValueError(
                f"Duplicate column name(s) detected: {sorted(set(duplicates))}. "
                "Each column must have a unique name."
            )

        # Drop fully-empty rows (mirrors load_dataframe) before checking row count
        df = df.dropna(how="all")
        if len(df) == 0:
            raise ValueError(
                "File contains a header but no usable data rows "
                "(all rows are blank or entirely missing values)."
            )

        result = {
            "rows": int(len(df)),
            "columns": int(len(cols)),
            "column_names": cols,
        }
        if sheets is not None:
            result["sheets"] = sheets
        return result

    def load_dataframe(self, file_path: str, file_type: str) -> pd.DataFrame:
        """Load a dataset file into a pandas DataFrame with robust parsing."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        loaders = {
            "csv": lambda p: pd.read_csv(p, low_memory=False),
            "excel": lambda p: pd.read_excel(p, engine="openpyxl"),
            "xlsx": lambda p: pd.read_excel(p, engine="openpyxl"),
            "xls": lambda p: pd.read_excel(p, engine="xlrd"),
            "json": lambda p: pd.read_json(p),
            "sqlite": lambda p: self._load_sqlite(p),
        }

        loader = loaders.get(file_type.lower())
        if not loader:
            raise ValueError(f"Unsupported file type: {file_type}")

        try:
            df = loader(path)
        except Exception as e:
            # Fallback for CSV encodings/delimiters
            if file_type.lower() in ("csv", "txt"):
                for encoding in ["utf-8-sig", "latin-1", "cp1252", "iso-8859-1"]:
                    for sep in [None, ",", ";", "\t", "|"]:
                        try:
                            df = pd.read_csv(path, encoding=encoding, sep=sep, engine="python")
                            if len(df.columns) > 1 or len(df) > 0:
                                break
                        except Exception:
                            continue
                    else:
                        continue
                    break
                else:
                    raise ValueError(f"Failed to parse CSV file: {str(e)}")
            else:
                raise ValueError(f"Failed to parse dataset file: {str(e)}")

        # Strip whitespace from column names
        df.columns = [str(c).strip() for c in df.columns]

        # Drop rows that are completely empty / all NaN
        df = df.dropna(how="all").reset_index(drop=True)

        logger.debug(
            f"Loaded {path.name}: shape={df.shape}, "
            f"columns={list(df.columns)}, dtypes={dict(df.dtypes)}"
        )

        if len(df) == 0:
            raise ValueError("Uploaded dataset contains no valid data rows (file is empty or contains only blank lines/headers).")

        logger.info(f"Loaded DataFrame: {df.shape[0]} rows × {df.shape[1]} cols from {path.name}")
        return df

    def _load_sqlite(self, path: Path) -> pd.DataFrame:
        import sqlite3
        conn = sqlite3.connect(path)
        tables = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table'", conn)
        if len(tables) > 0:
            table_name = tables.iloc[0]["name"]
            df = pd.read_sql(f"SELECT * FROM {table_name}", conn)
            conn.close()
            return df
        conn.close()
        raise ValueError("No tables found in SQLite database.")


def detect_column_type(series: pd.Series, col_name: str) -> str:
    """
    Robust data type detection:
    Returns one of: 'Text', 'Integer', 'Decimal', 'Date', 'Boolean', 'Category'
    Never classifies Order ID, Customer Name, City, Country, State, Postal Code, etc. as FLOAT64!
    """
    col_str = str(col_name).lower().strip()
    non_null = series.dropna()

    if len(non_null) == 0:
        return "Text"

    # Explicit text / ID / location keywords
    text_keywords = [
        "id", "name", "city", "state", "country", "region", "postal", "zip",
        "code", "address", "email", "phone", "url", "segment", "status", "sku",
        "customer", "order", "ship", "category", "sub-category", "mode"
    ]
    is_text_field = any(re.search(rf"\b{kw}\b", col_str) or kw in col_str for kw in text_keywords)
    is_date_field = any(kw in col_str for kw in ["date", "time", "day", "year", "month", "timestamp", "created", "updated"])
    is_numeric_metric = any(kw in col_str for kw in ["sales", "profit", "discount", "quantity", "qty", "price", "cost", "amount", "revenue", "balance", "total", "margin", "tax", "score", "rate"])

    # 1. Boolean check
    if pd.api.types.is_bool_dtype(series):
        return "Boolean"
    if non_null.dtype == object or str(non_null.dtype).startswith("cat"):
        unique_vals = set(non_null.astype(str).str.lower().str.strip().unique())
        if unique_vals.issubset({"true", "false", "yes", "no", "0", "1", "y", "n", "t", "f"}) and len(unique_vals) <= 2:
            return "Boolean"

    # 2. Date / Datetime check
    if pd.api.types.is_datetime64_any_dtype(series):
        return "Date"

    if non_null.dtype == object or str(non_null.dtype).startswith("cat") or is_date_field:
        sample_str = non_null.head(50).astype(str)
        date_pattern_count = sum(
            1 for v in sample_str if re.search(r"\d{1,4}[\/\-\.]\d{1,2}[\/\-\.]\d{1,4}", v)
        )
        if (date_pattern_count / len(sample_str) > 0.4) or (is_date_field and not is_numeric_metric):
            try:
                parsed = pd.to_datetime(sample_str, errors="coerce")
                if parsed.notna().sum() / len(sample_str) > 0.6:
                    return "Date"
            except Exception:
                pass

    # 3. ID / Name / City / Country explicitly override FLOAT64/numeric if it's text or category
    if is_text_field and not is_date_field and not is_numeric_metric:
        n_unique = series.nunique()
        if n_unique <= 40 and (n_unique / max(len(series), 1) < 0.25):
            return "Category"
        return "Text"

    # 4. Integer vs Decimal for numeric dtypes
    if pd.api.types.is_integer_dtype(series):
        return "Integer"

    if pd.api.types.is_float_dtype(series):
        try:
            finite = non_null[np.isfinite(non_null)]
            if len(finite) > 0 and (finite % 1 == 0).all():
                return "Integer"
        except Exception:
            pass
        return "Decimal"

    # 5. String object columns containing numbers
    if non_null.dtype == object:
        try:
            num_coerced = pd.to_numeric(non_null, errors="coerce")
            if num_coerced.notna().sum() / len(non_null) > 0.85:
                valid_nums = num_coerced.dropna()
                if (valid_nums % 1 == 0).all():
                    return "Integer"
                return "Decimal"
        except Exception:
            pass

    # 6. Categorical vs Text for string columns
    n_unique = series.nunique()
    if n_unique <= 40 and (n_unique / max(len(series), 1) < 0.25):
        return "Category"

    return "Text"


def detect_dataset_domain(df: pd.DataFrame) -> str:
    """Detect high-level business domain of dataset."""
    cols_str = " ".join([str(c).lower() for c in df.columns])

    if any(k in cols_str for k in ["order id", "sales", "profit", "customer", "quantity", "discount", "ship"]):
        return "Retail Sales Dataset"
    elif any(k in cols_str for k in ["churn", "subscription", "arr", "mrr", "tenure", "plan"]):
        return "SaaS & Subscription Dataset"
    elif any(k in cols_str for k in ["balance", "transaction", "amount", "credit", "account"]):
        return "Financial Dataset"
    elif any(k in cols_str for k in ["employee", "salary", "department", "hired", "attrition"]):
        return "HR Analytics Dataset"
    elif any(k in cols_str for k in ["patient", "diagnosis", "hospital", "doctor", "treatment"]):
        return "Healthcare Dataset"
    return "Tabular Business Dataset"


class DataAnalysisService:
    """In-depth dataset analysis: profiling, health scoring, EDA metrics."""

    def profile_dataset(self, df: pd.DataFrame) -> dict:
        """Generate comprehensive column-level dataset profile."""
        total_cells = max(len(df) * len(df.columns), 1)
        null_cells = int(df.isna().sum().sum())

        profile = {
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "missing_cells": null_cells,
            "missing_pct": round(null_cells / total_cells * 100, 2),
            "memory_mb": round(df.memory_usage(deep=True).sum() / 1024 / 1024, 2),
            "duplicate_rows": int(df.duplicated().sum()),
            "detected_type": detect_dataset_domain(df),
            "columns": {},
        }

        for col in df.columns:
            series = df[col]
            detected_type = detect_column_type(series, str(col))

            col_profile = {
                "dtype": str(series.dtype),
                "type": detected_type,
                "null_count": int(series.isna().sum()),
                "null_pct": round(series.isna().mean() * 100, 2),
                "unique_count": int(series.nunique()),
                "unique_pct": round(series.nunique() / max(len(df), 1) * 100, 2),
                "sample_values": [str(v) for v in series.dropna().head(5).tolist()],
            }

            if detected_type in ("Decimal", "Integer") or pd.api.types.is_numeric_dtype(series):
                clean = pd.to_numeric(series, errors="coerce").dropna() if series.dtype == object else series.dropna()
                if len(clean) > 0:
                    col_profile.update({
                        "min": self._safe_float(clean.min()),
                        "max": self._safe_float(clean.max()),
                        "mean": self._safe_float(clean.mean()),
                        "median": self._safe_float(clean.median()),
                        "std": self._safe_float(clean.std()),
                        "q25": self._safe_float(clean.quantile(0.25)),
                        "q75": self._safe_float(clean.quantile(0.75)),
                        "skewness": self._safe_float(clean.skew()),
                        "kurtosis": self._safe_float(clean.kurt()),
                        "outlier_count": int(self._count_outliers_iqr(clean)),
                        "sum": self._safe_float(clean.sum()),
                    })
            elif detected_type == "Date" or pd.api.types.is_datetime64_any_dtype(series):
                try:
                    dt_series = pd.to_datetime(series, errors="coerce").dropna()
                    if len(dt_series) > 0:
                        col_profile.update({
                            "min_date": str(dt_series.min()),
                            "max_date": str(dt_series.max()),
                        })
                except Exception:
                    pass
            else:
                value_counts = series.value_counts().head(10)
                col_profile["top_values"] = {str(k): int(v) for k, v in value_counts.items()}
                col_profile["mode"] = str(series.mode().iloc[0]) if len(series.mode()) > 0 else None

            profile["columns"][col] = col_profile

        return profile

    def get_descriptive_stats(self, df: pd.DataFrame) -> dict:
        """Return pandas describe() output plus skewness, kurtosis, mode for all numeric cols."""
        numeric = df.select_dtypes(include="number")
        if numeric.empty:
            return {}
        stats = {}
        for col in numeric.columns:
            s = numeric[col].dropna()
            if len(s) == 0:
                continue
            stats[col] = {
                "count": int(s.count()),
                "mean": self._safe_float(s.mean()),
                "std": self._safe_float(s.std()),
                "min": self._safe_float(s.min()),
                "q25": self._safe_float(s.quantile(0.25)),
                "median": self._safe_float(s.median()),
                "q75": self._safe_float(s.quantile(0.75)),
                "max": self._safe_float(s.max()),
                "variance": self._safe_float(s.var()),
                "skewness": self._safe_float(s.skew()),
                "kurtosis": self._safe_float(s.kurt()),
                "mode": self._safe_float(s.mode().iloc[0]) if len(s.mode()) > 0 else None,
                "null_count": int(numeric[col].isna().sum()),
                "outliers_iqr": int(self._count_outliers_iqr(s)),
                "outliers_zscore": int(self._count_outliers_zscore(s)),
            }
        return stats

    # ─── Health Score ─────────────────────────────────────────────────────────

    def compute_health_score(self, df: pd.DataFrame) -> dict:
        """
        Compute a real data quality health score (0–100) across six dimensions.
        Every sub-score is derived from actual DataFrame computations.
        """
        n_rows = max(len(df), 1)
        n_cols = max(len(df.columns), 1)

        # ── 1. COMPLETENESS ──────────────────────────────────────────────────
        # Proportion of non-null values across the entire dataset
        total_cells = n_rows * n_cols
        null_cells = int(df.isna().sum().sum())
        missing_pct = null_cells / total_cells * 100
        completeness = max(0.0, 100.0 - missing_pct)

        empty_rows = int(df.isna().all(axis=1).sum())
        empty_cols = int(df.isna().all(axis=0).sum())

        # ── 2. UNIQUENESS ────────────────────────────────────────────────────
        dup_rows = int(df.duplicated().sum())
        dup_ratio = dup_rows / n_rows
        uniqueness = max(0.0, (1.0 - dup_ratio) * 100)

        # Detect duplicate IDs (first int/float column with "id" in name)
        dup_id_cols = []
        for col in df.columns:
            if "id" in col.lower() and pd.api.types.is_numeric_dtype(df[col]):
                if df[col].duplicated().any():
                    dup_id_cols.append(col)

        # ── 3. ACCURACY ──────────────────────────────────────────────────────
        accuracy_issues = []
        accuracy_deductions = 0.0

        # Email format validation
        email_cols = [c for c in df.columns if "email" in c.lower() or "mail" in c.lower()]
        email_issue_count = 0
        for col in email_cols:
            invalid = df[col].dropna().apply(lambda x: not bool(re.match(
                r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", str(x)
            ))).sum()
            if invalid > 0:
                email_issue_count += int(invalid)
                accuracy_issues.append(f"{col}: {invalid} invalid email format(s)")
        if email_issue_count > 0:
            accuracy_deductions += min(20, email_issue_count / n_rows * 100)

        # Phone format validation
        phone_cols = [c for c in df.columns if any(k in c.lower() for k in ["phone", "mobile", "tel"])]
        phone_issue_count = 0
        for col in phone_cols:
            invalid = df[col].dropna().apply(lambda x: not bool(re.match(
                r"^[\+\d\s\-\(\)]{7,20}$", str(x)
            ))).sum()
            if invalid > 0:
                phone_issue_count += int(invalid)
                accuracy_issues.append(f"{col}: {invalid} invalid phone format(s)")
        if phone_issue_count > 0:
            accuracy_deductions += min(15, phone_issue_count / n_rows * 100)

        # Impossible numeric values: negative where likely not allowed
        possibly_non_negative = [
            c for c in df.select_dtypes(include="number").columns
            if any(k in c.lower() for k in ["age", "price", "cost", "revenue", "sales",
                                              "quantity", "qty", "amount", "count", "total"])
        ]
        neg_col_count = 0
        for col in possibly_non_negative:
            neg_count = int((df[col] < 0).sum())
            if neg_count > 0:
                neg_col_count += 1
                accuracy_issues.append(f"{col}: {neg_count} negative value(s) in non-negative field")
        if neg_col_count > 0:
            accuracy_deductions += min(15, neg_col_count / n_cols * 100)

        # Z-score outlier penalty (>3 SD)
        outlier_cols = 0
        for col in df.select_dtypes(include="number").columns:
            if self._count_outliers_zscore(df[col]) > 0.1 * n_rows:
                outlier_cols += 1
        if outlier_cols > 0:
            accuracy_deductions += min(25, outlier_cols / n_cols * 100)

        accuracy = max(0.0, 100.0 - accuracy_deductions)

        # ── 4. CONSISTENCY ───────────────────────────────────────────────────
        consistency_issues = []
        consistency_deductions = 0.0

        for col in df.select_dtypes(include="object").columns:
            non_null = df[col].dropna()
            if len(non_null) == 0:
                continue

            # Mixed capitalization (e.g. "USA" vs "usa" vs "Usa")
            str_vals = non_null.astype(str)
            lower_vals = str_vals.str.lower().unique()
            actual_vals = str_vals.unique()
            if len(actual_vals) > len(lower_vals):
                consistency_issues.append(f"{col}: mixed capitalization detected")
                consistency_deductions += 5.0

            # Category inconsistencies: same value with different surrounding spaces
            stripped = str_vals.str.strip()
            if (stripped != str_vals).any():
                consistency_issues.append(f"{col}: leading/trailing whitespace in values")
                consistency_deductions += 3.0

        # Mixed date formats in date-like string columns
        date_like_cols = [c for c in df.select_dtypes(include="object").columns
                          if any(k in c.lower() for k in ["date", "time", "day", "month", "year"])]
        for col in date_like_cols:
            sample = df[col].dropna().head(50).astype(str)
            formats_seen = set()
            for val in sample:
                if re.match(r"\d{4}-\d{2}-\d{2}", val):
                    formats_seen.add("YYYY-MM-DD")
                elif re.match(r"\d{2}/\d{2}/\d{4}", val):
                    formats_seen.add("DD/MM/YYYY")
                elif re.match(r"\d{2}-\d{2}-\d{4}", val):
                    formats_seen.add("DD-MM-YYYY")
                elif re.match(r"\d{1,2}/\d{1,2}/\d{2,4}", val):
                    formats_seen.add("M/D/YY")
            if len(formats_seen) > 1:
                consistency_issues.append(f"{col}: mixed date formats {formats_seen}")
                consistency_deductions += 10.0

        consistency = max(0.0, 100.0 - min(consistency_deductions, 50.0))

        # ── 5. VALIDITY ──────────────────────────────────────────────────────
        validity_issues = []
        validity_deductions = 0.0

        # Datatype mismatches: object columns that should be numeric
        for col in df.select_dtypes(include="object").columns:
            non_null = df[col].dropna()
            if len(non_null) == 0:
                continue
            try:
                converted = pd.to_numeric(non_null, errors="raise")
                # Column is stored as object but contains only numbers
                validity_issues.append(f"{col}: stored as text but contains numeric data (dtype mismatch)")
                validity_deductions += 5.0
            except (ValueError, TypeError):
                pass

        # Invalid ranges: check for values > 3 IQR beyond whiskers
        for col in df.select_dtypes(include="number").columns:
            iqr_outliers = self._count_outliers_iqr(df[col])
            zscore_outliers = self._count_outliers_zscore(df[col])
            if iqr_outliers > 0 or zscore_outliers > 0:
                max_outliers = max(iqr_outliers, zscore_outliers)
                if max_outliers / n_rows > 0.05:
                    validity_issues.append(f"{col}: {max_outliers} values outside valid range (IQR/Z-score)")
                    validity_deductions += min(10.0, max_outliers / n_rows * 20)

        validity = max(0.0, 100.0 - min(validity_deductions, 50.0))

        # ── BIAS & PRIVACY ────────────────────────────────────────────────────
        sensitive_cols = [c for c in df.columns if any(
            kw in c.lower() for kw in ["gender", "race", "age", "ethnicity", "religion", "nationality"]
        )]
        bias_risk = min(100.0, len(sensitive_cols) * 20.0)

        pii_cols = [c for c in df.columns if any(
            kw in c.lower() for kw in ["email", "phone", "ssn", "passport", "address",
                                        "zip", "ip", "social_security", "credit_card"]
        )]
        privacy_risk = min(100.0, len(pii_cols) * 25.0)

        # ── OVERALL SCORE ─────────────────────────────────────────────────────
        # Weighted average of the five real quality dimensions
        overall = (
            completeness * 0.30 +
            uniqueness   * 0.20 +
            accuracy     * 0.20 +
            consistency  * 0.15 +
            validity     * 0.15
        )
        overall = round(min(100.0, max(0.0, overall)), 1)

        grade = (
            "A" if overall >= 90 else
            "B" if overall >= 80 else
            "C" if overall >= 70 else
            "D" if overall >= 60 else "F"
        )

        # ── SUGGESTIONS ───────────────────────────────────────────────────────
        suggestions = []
        if completeness < 90:
            suggestions.append(
                f"Fix missing values — {100 - completeness:.1f}% of cells are null "
                f"({null_cells:,} cells across {n_cols} columns)"
            )
        if empty_rows > 0:
            suggestions.append(f"Remove {empty_rows} completely empty rows")
        if empty_cols > 0:
            suggestions.append(f"Remove {empty_cols} completely empty columns")
        if uniqueness < 95:
            suggestions.append(
                f"Remove duplicate rows — {dup_rows} duplicates "
                f"({100 - uniqueness:.1f}% of data)"
            )
        if dup_id_cols:
            suggestions.append(f"Deduplicate ID columns: {', '.join(dup_id_cols)}")
        suggestions.extend(accuracy_issues[:3])
        suggestions.extend(consistency_issues[:3])
        suggestions.extend(validity_issues[:2])
        if privacy_risk > 0:
            suggestions.append(f"Consider masking PII columns: {', '.join(pii_cols)}")

        critical_issues = []
        if completeness < 70:
            critical_issues.append(f"CRITICAL: {100 - completeness:.1f}% missing data — dataset is severely incomplete")
        if uniqueness < 80:
            critical_issues.append(f"CRITICAL: {100 - uniqueness:.1f}% duplicate rows — data integrity compromised")
        if accuracy < 60:
            critical_issues.append("CRITICAL: Severe accuracy issues detected in numeric or formatted columns")

        return {
            "overall_score": overall,
            "completeness": round(completeness, 1),
            "accuracy": round(accuracy, 1),
            "consistency": round(consistency, 1),
            "uniqueness": round(uniqueness, 1),
            "validity": round(validity, 1),
            "bias_risk": round(bias_risk, 1),
            "privacy_risk": round(privacy_risk, 1),
            "grade": grade,
            "missing_cells": null_cells,
            "missing_pct": round(missing_pct, 2),
            "duplicate_rows": dup_rows,
            "empty_rows": empty_rows,
            "empty_cols": empty_cols,
            "suggestions": suggestions[:10],
            "critical_issues": critical_issues,
            "accuracy_issues": accuracy_issues[:5],
            "consistency_issues": consistency_issues[:5],
            "validity_issues": validity_issues[:5],
        }

    # ─── EDA ──────────────────────────────────────────────────────────────────

    def get_correlation_matrix(self, df: pd.DataFrame) -> dict:
        """Compute Pearson correlation matrix for numeric columns."""
        numeric_df = df.select_dtypes(include="number")
        if numeric_df.empty:
            return {}
        corr = numeric_df.corr().round(3)
        # Replace NaN with None for JSON serialisation
        return {k: {ik: (iv if not (isinstance(iv, float) and np.isnan(iv)) else None)
                    for ik, iv in v.items()}
                for k, v in corr.to_dict().items()}

    def get_distribution_data(self, series: pd.Series, n_bins: int = 30) -> dict:
        """Compute histogram bin data for a numeric series."""
        clean = series.dropna()
        if len(clean) == 0:
            return {}
        counts, edges = np.histogram(clean, bins=min(n_bins, len(clean.unique())))
        return {
            "bin_edges": [round(float(e), 4) for e in edges.tolist()],
            "counts": counts.tolist(),
            "values": clean.tolist()[:2000],  # capped for payload size
        }

    def generate_eda_charts(self, df: pd.DataFrame) -> list:
        """
        Generate real EDA chart data from the DataFrame.
        Returns chart specs ready for Plotly rendering.
        No random values — all data from the DataFrame.
        """
        charts = []

        # ── Correlation heatmap ───────────────────────────────────────────────
        corr_matrix = self.get_correlation_matrix(df)
        if corr_matrix:
            cols = list(corr_matrix.keys())
            z_vals = [[corr_matrix[c1].get(c2) for c2 in cols] for c1 in cols]
            charts.append({
                "type": "heatmap",
                "title": "Correlation Matrix",
                "data": {
                    "x": cols,
                    "y": cols,
                    "z": z_vals,
                },
                "columns": cols,
                "ai_explanation": (
                    f"Pearson correlation across {len(cols)} numeric features. "
                    f"Values near ±1 indicate strong linear relationships."
                ),
            })

        # ── Histograms for numeric columns ────────────────────────────────────
        numeric_cols = df.select_dtypes(include="number").columns.tolist()[:8]
        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) == 0:
                continue
            dist = self.get_distribution_data(series)
            skew_val = series.skew()
            skew_label = (
                "right-skewed" if skew_val > 0.5 else
                "left-skewed" if skew_val < -0.5 else
                "approximately normal"
            )
            charts.append({
                "type": "histogram",
                "title": f"Distribution of {col}",
                "column": col,
                "data": {
                    **dist,
                    "mean": float(series.mean()),
                    "median": float(series.median()),
                    "std": float(series.std()),
                    "skewness": round(float(skew_val), 3),
                    "kurtosis": round(float(series.kurt()), 3),
                },
                "ai_explanation": (
                    f"'{col}' is {skew_label} with mean={series.mean():.2f}, "
                    f"median={series.median():.2f}, std={series.std():.2f}."
                ),
            })

        # ── Bar charts for categorical columns ────────────────────────────────
        cat_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()[:5]
        for col in cat_cols:
            vc = df[col].value_counts().head(15)
            if len(vc) == 0:
                continue
            charts.append({
                "type": "bar",
                "title": f"Category Distribution — {col}",
                "column": col,
                "data": {
                    "categories": vc.index.tolist(),
                    "counts": vc.values.tolist(),
                },
                "ai_explanation": (
                    f"'{col}' has {df[col].nunique()} unique values. "
                    f"Top value: '{vc.index[0]}' appears {vc.iloc[0]:,} times "
                    f"({vc.iloc[0] / len(df) * 100:.1f}% of rows)."
                ),
            })

        # ── Box plots for numeric columns ─────────────────────────────────────
        for col in numeric_cols[:6]:
            series = df[col].dropna()
            if len(series) == 0:
                continue
            q1 = float(series.quantile(0.25))
            q3 = float(series.quantile(0.75))
            iqr = q3 - q1
            outliers = series[
                (series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)
            ].tolist()[:100]
            outlier_count = self._count_outliers_iqr(series)
            charts.append({
                "type": "box",
                "title": f"Box Plot — {col}",
                "column": col,
                "data": {
                    "min": float(series.min()),
                    "q1": q1,
                    "median": float(series.median()),
                    "q3": q3,
                    "max": float(series.max()),
                    "mean": float(series.mean()),
                    "outliers": outliers,
                    "outlier_count": int(outlier_count),
                },
                "ai_explanation": (
                    f"'{col}' box plot. "
                    f"{'⚠ ' + str(outlier_count) + ' IQR outlier(s) detected.' if outlier_count > 0 else 'No significant IQR outliers.'}"
                ),
            })

        # ── Time-series line chart ────────────────────────────────────────────
        dt_cols = self.detect_time_series_columns(df)
        if dt_cols and numeric_cols:
            dt_col = dt_cols[0]
            num_col = numeric_cols[0]
            try:
                ts_df = df[[dt_col, num_col]].copy()
                ts_df[dt_col] = pd.to_datetime(ts_df[dt_col], errors="coerce")
                ts_df = ts_df.dropna().sort_values(dt_col)
                if len(ts_df) > 0:
                    charts.append({
                        "type": "line",
                        "title": f"{num_col} Over Time",
                        "column": num_col,
                        "date_column": dt_col,
                        "data": {
                            "dates": ts_df[dt_col].dt.strftime("%Y-%m-%d").tolist()[:500],
                            "values": ts_df[num_col].tolist()[:500],
                        },
                        "ai_explanation": (
                            f"Time-series view of '{num_col}' from "
                            f"{ts_df[dt_col].min().strftime('%Y-%m-%d')} to "
                            f"{ts_df[dt_col].max().strftime('%Y-%m-%d')}."
                        ),
                    })
            except Exception:
                pass

        return charts

    def detect_time_series_columns(self, df: pd.DataFrame) -> list[str]:
        """Detect which columns are date/time columns."""
        dt_cols = []
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                dt_cols.append(col)
            elif df[col].dtype == object:
                try:
                    parsed = pd.to_datetime(df[col].dropna().head(20), errors="raise")
                    dt_cols.append(col)
                except (ValueError, TypeError):
                    pass
        return dt_cols

    def get_sample_data(self, df: pd.DataFrame, n: int = 20) -> list[dict]:
        """Get first N (default 20) rows as a list of dicts with clean formatting."""
        sample = df.head(n).copy()
        records = sample.to_dict(orient="records")
        clean_records = []
        for row in records:
            clean_row = {}
            for k, v in row.items():
                if pd.isna(v) or v is None or str(v).lower() in ("nan", "nat", "<na>"):
                    clean_row[str(k)] = ""
                elif isinstance(v, (pd.Timestamp, np.datetime64)):
                    clean_row[str(k)] = str(v)[:10] if hasattr(v, "strftime") else str(v)
                elif isinstance(v, float) and v.is_integer():
                    clean_row[str(k)] = int(v)
                else:
                    clean_row[str(k)] = v
            clean_records.append(clean_row)
        return clean_records

    def compute_dataset_stats_for_chat(self, df: pd.DataFrame) -> dict:
        """
        Compute rich statistics from the DataFrame for the chatbot's context.
        Returns facts only — no fabrication possible from this data.
        """
        stats = {
            "shape": {"rows": int(len(df)), "columns": int(len(df.columns))},
            "columns": list(df.columns),
            "dtypes": {col: str(df[col].dtype) for col in df.columns},
            "missing_summary": {
                col: {"count": int(df[col].isna().sum()), "pct": round(df[col].isna().mean() * 100, 2)}
                for col in df.columns if df[col].isna().sum() > 0
            },
            "numeric_stats": {},
            "categorical_stats": {},
            "sample_rows": self.get_sample_data(df, 5),
        }

        # Real numeric statistics
        for col in df.select_dtypes(include="number").columns:
            s = df[col].dropna()
            if len(s) == 0:
                continue
            stats["numeric_stats"][col] = {
                "mean": self._safe_float(s.mean()),
                "median": self._safe_float(s.median()),
                "std": self._safe_float(s.std()),
                "min": self._safe_float(s.min()),
                "max": self._safe_float(s.max()),
                "sum": self._safe_float(s.sum()),
                "q25": self._safe_float(s.quantile(0.25)),
                "q75": self._safe_float(s.quantile(0.75)),
                "skewness": self._safe_float(s.skew()),
                "null_count": int(df[col].isna().sum()),
                "outliers_iqr": int(self._count_outliers_iqr(s)),
            }

        # Real categorical statistics
        for col in df.select_dtypes(include=["object", "category"]).columns:
            vc = df[col].value_counts().head(10)
            stats["categorical_stats"][col] = {
                "unique_count": int(df[col].nunique()),
                "top_values": {str(k): int(v) for k, v in vc.items()},
                "null_count": int(df[col].isna().sum()),
                "mode": str(df[col].mode().iloc[0]) if len(df[col].mode()) > 0 else None,
            }

        # Correlations (top pairs only)
        corr_data = self.get_correlation_matrix(df)
        top_corrs = []
        seen = set()
        for c1, row in corr_data.items():
            for c2, val in row.items():
                if c1 != c2 and val is not None and abs(val) > 0.5:
                    pair = tuple(sorted([c1, c2]))
                    if pair not in seen:
                        seen.add(pair)
                        top_corrs.append({"col1": c1, "col2": c2, "correlation": round(val, 3)})
        stats["top_correlations"] = sorted(top_corrs, key=lambda x: abs(x["correlation"]), reverse=True)[:10]

        return stats

    # ─── Private helpers ──────────────────────────────────────────────────────

    def _count_outliers_iqr(self, series: pd.Series) -> int:
        """IQR-based outlier count (1.5×IQR rule)."""
        clean = series.dropna()
        if len(clean) < 4:
            return 0
        q1 = clean.quantile(0.25)
        q3 = clean.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            return 0
        return int(((clean < q1 - 1.5 * iqr) | (clean > q3 + 1.5 * iqr)).sum())

    def _count_outliers_zscore(self, series: pd.Series, threshold: float = 3.0) -> int:
        """Z-score based outlier count (|z| > threshold)."""
        clean = series.dropna()
        if len(clean) < 4:
            return 0
        mean = clean.mean()
        std = clean.std()
        if std == 0:
            return 0
        z_scores = np.abs((clean - mean) / std)
        return int((z_scores > threshold).sum())

    def _safe_float(self, val) -> Optional[float]:
        try:
            if val is None or (isinstance(val, float) and np.isnan(val)):
                return None
            return round(float(val), 4)
        except (TypeError, ValueError):
            return None


storage_service = StorageService()
data_analysis_service = DataAnalysisService()
