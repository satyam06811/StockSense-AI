"""Multi-horizon recursive demand forecaster (7, 30, and 60 days) and reliability reporter."""

from datetime import timedelta
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.services.forecasting.data_prep import (
    FEATURE_COLUMNS,
    PreparedForecastData,
    list_forecastable_products,
    prepare_product_forecast_data,
)
from app.services.forecasting.models import EvaluatedModel, train_and_evaluate_models


def _recursive_forecast(
    prepared: PreparedForecastData,
    selected_model: EvaluatedModel,
    max_horizon: int = 60,
) -> List[Dict[str, Any]]:
    """Generate step-by-step recursive forecasts strictly from past actuals & prior forecasts."""
    history_dates = pd.to_datetime(prepared.daily_df["sale_date"]).tolist()
    history_values = prepared.daily_df["units_sold"].astype(float).tolist()
    start_date = history_dates[0]
    last_date = history_dates[-1]

    test_rmse = (
        selected_model.test_metrics.get("rmse")
        if selected_model.test_metrics
        else None
    )
    band_half_width = (1.28 * float(test_rmse)) if test_rmse is not None else 0.0

    predictions: List[Dict[str, Any]] = []
    for step in range(1, max_horizon + 1):
        target_dt = last_date + timedelta(days=step)
        n_hist = len(history_values)

        if selected_model.model_key == "baseline":
            window_vals = history_values[max(0, n_hist - 7) : n_hist]
            pred_val = float(np.mean(window_vals)) if window_vals else 0.0
        else:
            lag_1 = history_values[-1]
            lag_7 = history_values[-7] if n_hist >= 7 else lag_1
            lag_14 = history_values[-14] if n_hist >= 14 else lag_7
            win_7 = history_values[max(0, n_hist - 7) : n_hist]
            win_14 = history_values[max(0, n_hist - 14) : n_hist]
            rolling_mean_7 = float(np.mean(win_7))
            rolling_mean_14 = float(np.mean(win_14))
            rolling_std_7 = float(np.std(win_7, ddof=1)) if len(win_7) >= 2 else 0.0

            dow = int(target_dt.dayofweek)
            is_weekend = 1 if dow >= 5 else 0
            dom = int(target_dt.day)
            month = int(target_dt.month)
            week_of_year = int(target_dt.isocalendar().week)
            day_index = int((target_dt - start_date).days)

            x_row = np.array(
                [
                    [
                        lag_1,
                        lag_7,
                        lag_14,
                        rolling_mean_7,
                        rolling_mean_14,
                        rolling_std_7,
                        dow,
                        is_weekend,
                        dom,
                        month,
                        week_of_year,
                        day_index,
                    ]
                ],
                dtype=float,
            )
            pred_val = float(selected_model.full_estimator.predict(x_row)[0])

        pred_val = round(max(0.0, pred_val), 2)
        history_values.append(pred_val)

        # Widen uncertainty gently across longer multi-step horizons
        horizon_scale = 1.0 + 0.15 * np.sqrt(step / 7.0)
        delta = band_half_width * horizon_scale
        lower = round(max(0.0, pred_val - delta), 2)
        upper = round(pred_val + delta, 2)

        predictions.append(
            {
                "date": target_dt.date(),
                "actual_units": None,
                "backtest_predicted_units": None,
                "predicted_units": pred_val,
                "lower_bound": lower,
                "upper_bound": upper,
                "is_predicted": True,
            }
        )

    return predictions


def _build_limitations(
    prepared: PreparedForecastData,
    selected_model: EvaluatedModel,
    horizon_days: int,
    extra_notes: List[str],
) -> List[str]:
    """Document honest dataset and statistical forecasting limitations."""
    limitations: List[str] = list(extra_notes)
    total_days = len(prepared.daily_df)
    zero_pct = (
        round((prepared.missing_dates_filled / total_days) * 100.0, 1)
        if total_days > 0
        else 0.0
    )

    if prepared.missing_dates_filled > 0:
        limitations.append(
            f"{prepared.missing_dates_filled} calendar days ({zero_pct}%) had zero recorded sales and were filled with 0 units before lag calculation."
        )

    if total_days < 60:
        limitations.append(
            f"Only {total_days} calendar days of history exist; multi-month seasonality cannot be learned reliably from short windows."
        )

    if horizon_days >= 30:
        limitations.append(
            f"Recursive {horizon_days}-day forecasts reuse predicted lags after day 1, so uncertainty compounds over longer horizons."
        )

    limitations.append(
        "Forecasts rely solely on historical ordinary sales (cancellations excluded) and do not account for unrecorded promotions, price changes, or stockouts."
    )
    return limitations


def _assess_reliability(
    prepared: PreparedForecastData, selected_model: EvaluatedModel
) -> str:
    """Assess reliability strictly from held-out test RMSE relative to mean demand."""
    mean_demand = float(prepared.daily_df["units_sold"].mean())
    test_rmse = (
        selected_model.test_metrics.get("rmse")
        if selected_model.test_metrics
        else None
    )
    total_days = len(prepared.daily_df)

    if test_rmse is None or mean_demand <= 0:
        return "Unverified — insufficient test variance to assess accuracy."
    ratio = test_rmse / mean_demand
    if total_days >= 45 and ratio <= 0.55:
        return f"Moderate-to-Good Fit (Test RMSE {test_rmse:.2f} vs mean {mean_demand:.2f} units/day)"
    if ratio <= 1.0:
        return f"Moderate Uncertainty (Test RMSE {test_rmse:.2f} vs mean {mean_demand:.2f} units/day)"
    return f"High Uncertainty / Intermittent Demand (Test RMSE {test_rmse:.2f} exceeds mean {mean_demand:.2f} units/day)"


def get_forecast_products(db: Session, business_id: int) -> Dict[str, Any]:
    """Return catalog of products available for forecasting."""
    products = list_forecastable_products(db, business_id)
    return {
        "business_id": business_id,
        "has_data": len(products) > 0,
        "products": products,
    }


def run_product_demand_forecast(
    db: Session,
    business_id: int,
    stock_code: str,
    horizon_days: int = 30,
    model_choice: str = "auto",
) -> Dict[str, Any]:
    """Prepare time series, evaluate models chronologically, and forecast future demand."""
    prepared = prepare_product_forecast_data(db, business_id, stock_code)

    if prepared.daily_df.empty:
        return {
            "business_id": business_id,
            "stock_code": stock_code,
            "description": prepared.description,
            "has_data": False,
            "is_sufficient_for_ml": False,
            "selected_horizon_days": horizon_days,
            "selected_model_key": None,
            "selected_model_name": None,
            "reliability_assessment": "No historical sales data available.",
            "split_info": None,
            "model_comparison": [],
            "horizon_summaries": [],
            "series": [],
            "limitations": [
                "No verified ordinary sales records exist for the selected product."
            ],
        }

    # Build actual historical series (show last 120 days max for chart clarity)
    hist_tail = prepared.daily_df.tail(120).copy()

    if not prepared.is_sufficient_for_ml:
        historical_points = [
            {
                "date": pd.to_datetime(r["sale_date"]).date(),
                "actual_units": round(float(r["units_sold"]), 2),
                "backtest_predicted_units": None,
                "predicted_units": None,
                "lower_bound": None,
                "upper_bound": None,
                "is_predicted": False,
            }
            for _, r in hist_tail.iterrows()
        ]
        return {
            "business_id": business_id,
            "stock_code": stock_code,
            "description": prepared.description,
            "has_data": True,
            "is_sufficient_for_ml": False,
            "selected_horizon_days": horizon_days,
            "selected_model_key": None,
            "selected_model_name": None,
            "reliability_assessment": "Insufficient History for ML Evaluation",
            "split_info": {
                "total_daily_observations": int(len(prepared.daily_df)),
                "missing_dates_filled": prepared.missing_dates_filled,
                "feature_rows_usable": int(len(prepared.feature_df)),
                "train_rows": int(len(prepared.train_df)),
                "validation_rows": 0,
                "test_rows": 0,
                "features_used": FEATURE_COLUMNS,
            },
            "model_comparison": [],
            "horizon_summaries": [],
            "series": historical_points,
            "limitations": [
                prepared.insufficiency_reason
                or "Insufficient historical data to evaluate forecasting models.",
                "Forecasts are intentionally withheld because accuracy cannot be evaluated without chronological validation/test splits.",
            ],
        }

    evaluated = train_and_evaluate_models(prepared)
    valid_models = [m for m in evaluated if m.status == "evaluated" and m.test_metrics]

    best_model = min(
        valid_models,
        key=lambda m: (
            m.test_metrics["rmse"] if m.test_metrics["rmse"] is not None else float("inf"),
            m.test_metrics["mae"] if m.test_metrics["mae"] is not None else float("inf"),
        ),
    )

    extra_notes: List[str] = []
    if model_choice == "auto":
        selected_model = best_model
    else:
        matched = next((m for m in valid_models if m.model_key == model_choice), None)
        if matched is not None:
            selected_model = matched
        else:
            selected_model = best_model
            extra_notes.append(
                f"Requested model '{model_choice}' was skipped or unavailable; fell back to best evaluated model ({best_model.model_name})."
            )

    # Map held-out test split predictions onto dates for visual actual vs. backtest comparison
    test_dates = pd.to_datetime(prepared.test_df["sale_date"]).dt.date.tolist()
    test_pred_map = {}
    if selected_model.test_predictions is not None:
        for dt, pred in zip(test_dates, selected_model.test_predictions):
            test_pred_map[dt] = round(max(0.0, float(pred)), 2)

    historical_points = []
    for _, r in hist_tail.iterrows():
        dt_val = pd.to_datetime(r["sale_date"]).date()
        historical_points.append(
            {
                "date": dt_val,
                "actual_units": round(float(r["units_sold"]), 2),
                "backtest_predicted_units": test_pred_map.get(dt_val),
                "predicted_units": None,
                "lower_bound": None,
                "upper_bound": None,
                "is_predicted": False,
            }
        )

    # Always generate up to 60 days so 7d, 30d, and 60d summaries are real and consistent
    future_60 = _recursive_forecast(prepared, selected_model, max_horizon=60)
    horizon_summaries = []
    for h in (7, 30, 60):
        slice_h = future_60[:h]
        total_u = round(sum(p["predicted_units"] for p in slice_h), 2)
        avg_u = round(total_u / h, 2)
        peak_pt = max(slice_h, key=lambda p: p["predicted_units"])
        horizon_summaries.append(
            {
                "horizon_days": h,
                "total_predicted_units": total_u,
                "avg_daily_units": avg_u,
                "peak_day": peak_pt["date"],
                "peak_day_units": peak_pt["predicted_units"],
            }
        )

    comparison_entries = [
        {
            "model_key": m.model_key,
            "model_name": m.model_name,
            "status": m.status,
            "is_best_model": m.model_key == best_model.model_key,
            "is_selected_for_forecast": m.model_key == selected_model.model_key,
            "skip_reason": m.skip_reason,
            "validation_metrics": m.validation_metrics,
            "test_metrics": m.test_metrics,
        }
        for m in evaluated
    ]

    split_info = {
        "total_daily_observations": int(len(prepared.daily_df)),
        "missing_dates_filled": prepared.missing_dates_filled,
        "feature_rows_usable": int(len(prepared.feature_df)),
        "train_rows": int(len(prepared.train_df)),
        "validation_rows": int(len(prepared.val_df)),
        "test_rows": int(len(prepared.test_df)),
        "train_start": pd.to_datetime(prepared.train_df["sale_date"].min()).date(),
        "train_end": pd.to_datetime(prepared.train_df["sale_date"].max()).date(),
        "validation_start": pd.to_datetime(prepared.val_df["sale_date"].min()).date(),
        "validation_end": pd.to_datetime(prepared.val_df["sale_date"].max()).date(),
        "test_start": pd.to_datetime(prepared.test_df["sale_date"].min()).date(),
        "test_end": pd.to_datetime(prepared.test_df["sale_date"].max()).date(),
        "features_used": FEATURE_COLUMNS,
    }

    return {
        "business_id": business_id,
        "stock_code": stock_code,
        "description": prepared.description,
        "has_data": True,
        "is_sufficient_for_ml": True,
        "selected_horizon_days": horizon_days,
        "selected_model_key": selected_model.model_key,
        "selected_model_name": selected_model.model_name,
        "reliability_assessment": _assess_reliability(prepared, selected_model),
        "split_info": split_info,
        "model_comparison": comparison_entries,
        "horizon_summaries": horizon_summaries,
        "series": historical_points + future_60[:horizon_days],
        "limitations": _build_limitations(
            prepared, selected_model, horizon_days, extra_notes
        ),
    }
