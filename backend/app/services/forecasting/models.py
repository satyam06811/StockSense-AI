"""Forecasting model implementations: Baseline, Random Forest, and conditional XGBoost."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from app.services.forecasting.data_prep import FEATURE_COLUMNS, PreparedForecastData
from app.services.forecasting.evaluator import compute_regression_metrics

try:
    from xgboost import XGBRegressor

    XGBOOST_AVAILABLE = True
except ImportError:
    XGBRegressor = None
    XGBOOST_AVAILABLE = False


@dataclass
class EvaluatedModel:
    """Holds validation/test metrics, test predictions, and refitted full-history model."""

    model_key: str
    model_name: str
    status: str  # "evaluated" | "skipped"
    skip_reason: Optional[str]
    validation_metrics: Optional[Dict[str, Any]]
    test_metrics: Optional[Dict[str, Any]]
    test_predictions: Optional[np.ndarray]
    full_estimator: Any


def _predict_baseline_series(df_split: pd.DataFrame) -> np.ndarray:
    """Baseline prediction using strictly causal trailing 7-day average."""
    return np.maximum(0.0, df_split["rolling_mean_7"].to_numpy(dtype=float))


def _evaluate_baseline(prepared: PreparedForecastData) -> EvaluatedModel:
    """Evaluate 7-day trailing moving-average baseline on val and test splits."""
    val_pred = _predict_baseline_series(prepared.val_df)
    test_pred = _predict_baseline_series(prepared.test_df)

    val_metrics = compute_regression_metrics(
        prepared.val_df["units_sold"].to_numpy(dtype=float), val_pred
    )
    test_metrics = compute_regression_metrics(
        prepared.test_df["units_sold"].to_numpy(dtype=float), test_pred
    )

    return EvaluatedModel(
        model_key="baseline",
        model_name="7-Day Moving Average Baseline",
        status="evaluated",
        skip_reason=None,
        validation_metrics=val_metrics,
        test_metrics=test_metrics,
        test_predictions=test_pred,
        full_estimator="baseline_ma7",
    )


def _evaluate_random_forest(prepared: PreparedForecastData) -> EvaluatedModel:
    """Tune Random Forest on chronological validation split, then test on held-out split."""
    X_train = prepared.train_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_train = prepared.train_df["units_sold"].to_numpy(dtype=float)
    X_val = prepared.val_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_val = prepared.val_df["units_sold"].to_numpy(dtype=float)
    X_test = prepared.test_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_test = prepared.test_df["units_sold"].to_numpy(dtype=float)

    best_params = {"max_depth": 6, "min_samples_leaf": 2}
    best_val_rmse = float("inf")
    best_val_metrics = None

    for max_depth in (4, 8, None):
        for min_leaf in (1, 2):
            rf = RandomForestRegressor(
                n_estimators=120,
                max_depth=max_depth,
                min_samples_leaf=min_leaf,
                random_state=42,
                n_jobs=1,
            )
            rf.fit(X_train, y_train)
            val_pred = np.maximum(0.0, rf.predict(X_val))
            metrics = compute_regression_metrics(y_val, val_pred)
            if metrics["rmse"] is not None and metrics["rmse"] < best_val_rmse:
                best_val_rmse = metrics["rmse"]
                best_params = {"max_depth": max_depth, "min_samples_leaf": min_leaf}
                best_val_metrics = metrics

    # Refit on train + val to evaluate strictly on unseen chronological test split
    train_val_df = pd.concat([prepared.train_df, prepared.val_df], ignore_index=True)
    X_tv = train_val_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_tv = train_val_df["units_sold"].to_numpy(dtype=float)

    rf_test = RandomForestRegressor(
        n_estimators=150,
        max_depth=best_params["max_depth"],
        min_samples_leaf=best_params["min_samples_leaf"],
        random_state=42,
        n_jobs=1,
    )
    rf_test.fit(X_tv, y_tv)
    test_pred = np.maximum(0.0, rf_test.predict(X_test))
    test_metrics = compute_regression_metrics(y_test, test_pred)

    # Refit on full feature history for forward forecasting
    X_full = prepared.feature_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_full = prepared.feature_df["units_sold"].to_numpy(dtype=float)
    rf_full = RandomForestRegressor(
        n_estimators=150,
        max_depth=best_params["max_depth"],
        min_samples_leaf=best_params["min_samples_leaf"],
        random_state=42,
        n_jobs=1,
    )
    rf_full.fit(X_full, y_full)

    return EvaluatedModel(
        model_key="random_forest",
        model_name="Random Forest Regressor",
        status="evaluated",
        skip_reason=None,
        validation_metrics=best_val_metrics,
        test_metrics=test_metrics,
        test_predictions=test_pred,
        full_estimator=rf_full,
    )


def _evaluate_xgboost(prepared: PreparedForecastData) -> EvaluatedModel:
    """Conditionally train & evaluate XGBoost only when installed and dataset is suitable."""
    if not XGBOOST_AVAILABLE or XGBRegressor is None:
        return EvaluatedModel(
            model_key="xgboost",
            model_name="XGBoost Regressor",
            status="skipped",
            skip_reason="xgboost library is not available in the current environment.",
            validation_metrics=None,
            test_metrics=None,
            test_predictions=None,
            full_estimator=None,
        )

    if not prepared.xgboost_suitable:
        return EvaluatedModel(
            model_key="xgboost",
            model_name="XGBoost Regressor",
            status="skipped",
            skip_reason=(
                "Dataset does not meet XGBoost suitability criteria "
                "(requires >= 28 calendar days, >= 15 training rows, >= 5 non-zero days, and positive variance)."
            ),
            validation_metrics=None,
            test_metrics=None,
            test_predictions=None,
            full_estimator=None,
        )

    X_train = prepared.train_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_train = prepared.train_df["units_sold"].to_numpy(dtype=float)
    X_val = prepared.val_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_val = prepared.val_df["units_sold"].to_numpy(dtype=float)
    X_test = prepared.test_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_test = prepared.test_df["units_sold"].to_numpy(dtype=float)

    best_depth = 3
    best_val_rmse = float("inf")
    best_val_metrics = None

    for depth in (3, 5):
        model = XGBRegressor(
            n_estimators=120,
            learning_rate=0.06,
            max_depth=depth,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=42,
            n_jobs=1,
            objective="reg:squarederror",
        )
        model.fit(X_train, y_train)
        val_pred = np.maximum(0.0, model.predict(X_val))
        metrics = compute_regression_metrics(y_val, val_pred)
        if metrics["rmse"] is not None and metrics["rmse"] < best_val_rmse:
            best_val_rmse = metrics["rmse"]
            best_depth = depth
            best_val_metrics = metrics

    train_val_df = pd.concat([prepared.train_df, prepared.val_df], ignore_index=True)
    X_tv = train_val_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_tv = train_val_df["units_sold"].to_numpy(dtype=float)

    xgb_test = XGBRegressor(
        n_estimators=150,
        learning_rate=0.06,
        max_depth=best_depth,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=1,
        objective="reg:squarederror",
    )
    xgb_test.fit(X_tv, y_tv)
    test_pred = np.maximum(0.0, xgb_test.predict(X_test))
    test_metrics = compute_regression_metrics(y_test, test_pred)

    X_full = prepared.feature_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_full = prepared.feature_df["units_sold"].to_numpy(dtype=float)
    xgb_full = XGBRegressor(
        n_estimators=150,
        learning_rate=0.06,
        max_depth=best_depth,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=1,
        objective="reg:squarederror",
    )
    xgb_full.fit(X_full, y_full)

    return EvaluatedModel(
        model_key="xgboost",
        model_name="XGBoost Regressor",
        status="evaluated",
        skip_reason=None,
        validation_metrics=best_val_metrics,
        test_metrics=test_metrics,
        test_predictions=test_pred,
        full_estimator=xgb_full,
    )


def train_and_evaluate_models(
    prepared: PreparedForecastData,
) -> List[EvaluatedModel]:
    """Train and evaluate Baseline, Random Forest, and conditional XGBoost chronologically."""
    return [
        _evaluate_baseline(prepared),
        _evaluate_random_forest(prepared),
        _evaluate_xgboost(prepared),
    ]
