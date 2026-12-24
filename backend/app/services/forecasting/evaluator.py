"""Time-series regression evaluation metrics (MAE, RMSE, and safe MAPE)."""

from typing import Any, Dict

import numpy as np
from sklearn.metrics import mean_absolute_error, root_mean_squared_error


def compute_regression_metrics(
    y_true: np.ndarray, y_pred: np.ndarray
) -> Dict[str, Any]:
    """Calculate MAE, RMSE, and conditional MAPE handling zero-sale days safely."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.maximum(0.0, np.asarray(y_pred, dtype=float))

    if len(y_t) == 0:
        return {
            "mae": None,
            "rmse": None,
            "mape_pct": None,
            "mape_note": "No observations in split.",
        }

    mae = round(float(mean_absolute_error(y_t, y_p)), 3)
    rmse = round(float(root_mean_squared_error(y_t, y_p)), 3)

    non_zero_mask = y_t > 0
    non_zero_count = int(non_zero_mask.sum())
    zero_count = int(len(y_t) - non_zero_count)

    if non_zero_count == 0:
        mape_pct = None
        mape_note = "MAPE undefined: all actual values in this split are zero (0)."
    else:
        mape_val = (
            np.mean(
                np.abs((y_t[non_zero_mask] - y_p[non_zero_mask]) / y_t[non_zero_mask])
            )
            * 100.0
        )
        mape_pct = round(float(mape_val), 2)
        if zero_count > 0:
            mape_note = (
                f"Computed across {non_zero_count} non-zero sale days "
                f"({zero_count} zero-sale days excluded to avoid division by zero)."
            )
        else:
            mape_note = f"Computed across all {non_zero_count} days in split."

    return {
        "mae": mae,
        "rmse": rmse,
        "mape_pct": mape_pct,
        "mape_note": mape_note,
    }
