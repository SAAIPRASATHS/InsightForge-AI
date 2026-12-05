"""InsightForge AI — Forecasting Router
All forecast values are computed from real data. No mock fallbacks.
"""
from __future__ import annotations

import asyncio
try:
    import pandas as pd
    import numpy as np
    FORECASTING_AVAILABLE = True
except ImportError:
    FORECASTING_AVAILABLE = False
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from core.database import get_db
from core.security import get_current_user
from models.user import User
from models.project import Dataset
from models.forecast import ForecastResult
from schemas.schemas import ForecastRequest, ForecastResponse
from services.data_service import storage_service, data_analysis_service
from services.gemini_service import gemini_service

router = APIRouter()


@router.post("/run", status_code=status.HTTP_202_ACCEPTED)
async def run_forecast(
    payload: ForecastRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Dataset).where(Dataset.id == payload.dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    background_tasks.add_task(
        _run_forecast_task,
        dataset_id=payload.dataset_id,
        project_id=dataset.project_id,
        file_path=dataset.file_path,
        file_type=dataset.file_type,
        target_column=payload.target_column,
        date_column=payload.date_column,
        periods=payload.periods,
        algorithm=payload.algorithm,
    )
    return {"message": f"Forecast started using {payload.algorithm}", "dataset_id": payload.dataset_id}


@router.get("/{project_id}", response_model=list[ForecastResponse])
async def get_forecasts(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ForecastResult)
        .where(ForecastResult.project_id == project_id)
        .order_by(ForecastResult.created_at.desc())
    )
    return result.scalars().all()


@router.get("/detect/{dataset_id}")
async def detect_time_series(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Auto-detect time-series columns and candidate targets in a dataset."""
    result = await db.execute(select(Dataset).where(Dataset.id == dataset_id))
    dataset = result.scalar_one_or_none()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    df = storage_service.load_dataframe(dataset.file_path, dataset.file_type)
    dt_cols = data_analysis_service.detect_time_series_columns(df)
    numeric_cols = df.select_dtypes(include="number").columns.tolist()

    return {
        "has_time_series": len(dt_cols) > 0,
        "date_columns": dt_cols,
        "numeric_targets": numeric_cols,
    }


async def _run_forecast_task(
    dataset_id: int,
    project_id: int,
    file_path: str,
    file_type: str,
    target_column: str,
    date_column: str,
    periods: int,
    algorithm: str,
):
    from core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            df = storage_service.load_dataframe(file_path, file_type)

            # Parse and sort date column
            df[date_column] = pd.to_datetime(df[date_column], errors="coerce")
            df = df.dropna(subset=[date_column, target_column])
            df = df.sort_values(date_column)

            if len(df) < 10:
                logger.warning(f"Too few rows ({len(df)}) for forecasting dataset {dataset_id}")
                return

            forecast_data = {}
            mae, rmse, mape = None, None, None

            if algorithm == "prophet":
                loop = asyncio.get_running_loop()
                result = await loop.run_in_executor(
                    None,
                    lambda: _prophet_forecast(df, date_column, target_column, periods),
                )
                forecast_data, mae, rmse, mape = result
            else:
                loop = asyncio.get_running_loop()
                forecast_data = await loop.run_in_executor(
                    None,
                    lambda: _arima_forecast(df, date_column, target_column, periods),
                )

            # Build real statistics summary for Gemini — computed from actual data
            target_series = df[target_column]
            real_stats = {
                "target_column": target_column,
                "algorithm": algorithm,
                "periods_forecasted": periods,
                "historical_rows": int(len(df)),
                "historical_mean": round(float(target_series.mean()), 2),
                "historical_std": round(float(target_series.std()), 2),
                "historical_min": round(float(target_series.min()), 2),
                "historical_max": round(float(target_series.max()), 2),
                "date_range": {
                    "start": df[date_column].min().strftime("%Y-%m-%d"),
                    "end": df[date_column].max().strftime("%Y-%m-%d"),
                },
                "forecast_values": forecast_data.get("values", [])[:5],
                "mae": round(mae, 4) if mae is not None else None,
                "rmse": round(rmse, 4) if rmse is not None else None,
                "mape": round(mape, 4) if mape is not None else None,
            }

            # AI interpretation based only on real computed facts
            ai_text = await gemini_service.interpret_forecast(
                forecast_data=real_stats,
                target_column=target_column,
            )

            forecast_record = ForecastResult(
                project_id=project_id,
                dataset_id=dataset_id,
                target_column=target_column,
                date_column=date_column,
                algorithm=algorithm,
                forecast_periods=periods,
                forecast_data=forecast_data,
                mae=mae,
                rmse=rmse,
                mape=mape,
                ai_interpretation=ai_text,
            )
            db.add(forecast_record)
            await db.commit()
            logger.info(f"✅ Forecast complete for dataset {dataset_id}")

        except Exception as e:
            logger.error(f"Forecast failed: {e}")
            await db.rollback()


def _prophet_forecast(df: pd.DataFrame, date_col: str, target_col: str, periods: int) -> tuple:
    """Run Facebook Prophet forecast. Returns (forecast_data, mae, rmse, mape)."""
    try:
        from prophet import Prophet

        prophet_df = df[[date_col, target_col]].rename(columns={date_col: "ds", target_col: "y"})
        prophet_df["ds"] = pd.to_datetime(prophet_df["ds"])

        model = Prophet(yearly_seasonality=True, weekly_seasonality=True, daily_seasonality=False)
        model.fit(prophet_df)

        future = model.make_future_dataframe(periods=periods)
        forecast = model.predict(future)

        # Separate historical actuals from forecast window
        hist_len = len(prophet_df)
        hist_dates = prophet_df["ds"].dt.strftime("%Y-%m-%d").tolist()
        hist_values = prophet_df["y"].tolist()

        # Forecast window (future periods only)
        future_forecast = forecast.tail(periods)
        forecast_dates = future_forecast["ds"].dt.strftime("%Y-%m-%d").tolist()
        forecast_values = [round(float(v), 4) for v in future_forecast["yhat"].tolist()]
        forecast_lower = [round(float(v), 4) for v in future_forecast["yhat_lower"].tolist()]
        forecast_upper = [round(float(v), 4) for v in future_forecast["yhat_upper"].tolist()]

        # In-sample metrics
        in_sample = forecast.iloc[:hist_len].copy()
        in_sample = in_sample.set_index("ds").join(prophet_df.set_index("ds")).dropna()
        if len(in_sample) > 0:
            errors = in_sample["y"] - in_sample["yhat"]
            mae = float(np.mean(np.abs(errors)))
            rmse = float(np.sqrt(np.mean(errors ** 2)))
            mape = float(np.mean(np.abs(errors / (in_sample["y"] + 1e-10))) * 100)
        else:
            mae, rmse, mape = None, None, None

        result = {
            "historical_dates": hist_dates,
            "historical_values": [round(float(v), 4) for v in hist_values],
            "dates": forecast_dates,
            "values": forecast_values,
            "lower": forecast_lower,
            "upper": forecast_upper,
            "algorithm": "prophet",
        }
        return result, mae, rmse, mape

    except ImportError:
        logger.warning("Prophet not available, falling back to ARIMA/moving average")
        result = _arima_forecast(df, date_col, target_col, periods)
        return result, None, None, None


def _arima_forecast(df: pd.DataFrame, date_col: str, target_col: str, periods: int) -> dict:
    """ARIMA or moving-average fallback forecast. All values from real data."""
    try:
        from statsmodels.tsa.arima.model import ARIMA

        series = df[target_col].values
        hist_dates = df[date_col].dt.strftime("%Y-%m-%d").tolist()
        hist_values = [round(float(v), 4) for v in series.tolist()]

        # Fit ARIMA(1,1,1) with convergence guard
        model = ARIMA(series, order=(1, 1, 1))
        fit = model.fit(method_kwargs={"warn_convergence": False})
        forecast_obj = fit.forecast(steps=periods)
        conf_int = fit.get_forecast(steps=periods).conf_int()

        # Generate future date labels
        last_date = df[date_col].iloc[-1]
        freq = pd.infer_freq(df[date_col]) or "D"
        future_dates = pd.date_range(start=last_date, periods=periods + 1, freq=freq)[1:]
        forecast_dates = future_dates.strftime("%Y-%m-%d").tolist()

        return {
            "historical_dates": hist_dates,
            "historical_values": hist_values,
            "dates": forecast_dates,
            "values": [round(float(v), 4) for v in forecast_obj.tolist()],
            "lower": [round(float(v), 4) for v in conf_int.iloc[:, 0].tolist()],
            "upper": [round(float(v), 4) for v in conf_int.iloc[:, 1].tolist()],
            "algorithm": "arima",
        }

    except Exception as e:
        logger.warning(f"ARIMA failed ({e}), using moving average")
        return _moving_average_forecast(df, date_col, target_col, periods)


def _moving_average_forecast(df: pd.DataFrame, date_col: str, target_col: str, periods: int) -> dict:
    """Simple moving average forecast — all values from real data."""
    series = df[target_col].values
    hist_dates = df[date_col].dt.strftime("%Y-%m-%d").tolist()
    hist_values = [round(float(v), 4) for v in series.tolist()]

    window = min(30, len(series))
    recent = series[-window:]
    avg = float(np.mean(recent))

    # Linear trend from last window
    x = np.arange(window)
    slope = float(np.polyfit(x, recent, 1)[0]) if window > 1 else 0.0
    std = float(np.std(recent))

    forecast_values = [round(avg + slope * (i + 1), 4) for i in range(periods)]
    upper = [round(v + 1.96 * std, 4) for v in forecast_values]
    lower = [round(v - 1.96 * std, 4) for v in forecast_values]

    last_date = df[date_col].iloc[-1]
    try:
        freq = pd.infer_freq(df[date_col]) or "D"
        future_dates = pd.date_range(start=last_date, periods=periods + 1, freq=freq)[1:]
        forecast_dates = future_dates.strftime("%Y-%m-%d").tolist()
    except Exception:
        forecast_dates = [f"T+{i + 1}" for i in range(periods)]

    return {
        "historical_dates": hist_dates,
        "historical_values": hist_values,
        "dates": forecast_dates,
        "values": forecast_values,
        "lower": lower,
        "upper": upper,
        "algorithm": "moving_average",
    }
