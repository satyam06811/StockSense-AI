"""Phase 7 verification tests for ML demand forecasting, leakage prevention, and metrics."""

import io
from datetime import date, timedelta
from pathlib import Path
from typing import Generator

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_db
from app.core.config import settings
from app.db.base import Base
from app.main import app
from tests.auth_helpers import register_verified_user
from app.services.forecasting.data_prep import build_features_from_history
from app.services.forecasting.evaluator import compute_regression_metrics


@pytest.fixture()
def temp_storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_STORAGE_DIR", str(upload_dir))
    return upload_dir


@pytest.fixture()
def test_db_session() -> Generator[Session, None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(test_engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(
    test_db_session: Session, temp_storage_dir: Path
) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _seed_forecast_dataset(client: TestClient) -> tuple[dict, int]:
    """Seed SKU-LONG (45 days w/ gaps), SKU-SHORT (18 days), and SKU-TINY (6 days)."""
    reg = register_verified_user(
        client,
        full_name="Forecast Owner",
        email="forecast@stocksense.ai",
        business_name="Forecast Retail Co",
        password="Password123",
        accept_terms=True,
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    biz_id = reg.json()["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    rows = []
    start = date(2026, 1, 1)

    # SKU-LONG: 45-day span with intentional missing days (every 9th day omitted)
    for d_idx in range(45):
        if d_idx in {8, 17, 26, 35}:
            continue
        dt_str = (start + timedelta(days=d_idx)).isoformat() + " 10:00:00"
        qty = 10 + (d_idx % 7) * 2
        rows.append(
            {
                "InvoiceNo": f"INV-L-{d_idx}",
                "StockCode": "SKU-LONG",
                "Description": "Long History Product",
                "Quantity": str(qty),
                "InvoiceDate": dt_str,
                "UnitPrice": "15.00",
                "CustomerID": "C01",
                "Country": "UK",
            }
        )

    # Add a cancellation on SKU-LONG that must NEVER inflate daily demand
    rows.append(
        {
            "InvoiceNo": "C-LONG-99",
            "StockCode": "SKU-LONG",
            "Description": "Long History Product",
            "Quantity": "-50",
            "InvoiceDate": "2026-02-10 12:00:00",
            "UnitPrice": "15.00",
            "CustomerID": "C01",
            "Country": "UK",
        }
    )

    # SKU-SHORT: 18-day span (enough for RF/Baseline, too short for XGBoost)
    for d_idx in range(18):
        dt_str = (start + timedelta(days=d_idx)).isoformat() + " 11:00:00"
        rows.append(
            {
                "InvoiceNo": f"INV-S-{d_idx}",
                "StockCode": "SKU-SHORT",
                "Description": "Short History Product",
                "Quantity": str(5 + (d_idx % 3)),
                "InvoiceDate": dt_str,
                "UnitPrice": "20.00",
                "CustomerID": "C02",
                "Country": "UK",
            }
        )

    # SKU-TINY: 6-day span (insufficient for ML evaluation)
    for d_idx in range(6):
        dt_str = (start + timedelta(days=d_idx)).isoformat() + " 12:00:00"
        rows.append(
            {
                "InvoiceNo": f"INV-T-{d_idx}",
                "StockCode": "SKU-TINY",
                "Description": "Tiny History Product",
                "Quantity": "4",
                "InvoiceDate": dt_str,
                "UnitPrice": "12.00",
                "CustomerID": "C03",
                "Country": "UK",
            }
        )

    csv_buf = io.StringIO()
    pd.DataFrame(rows).to_csv(csv_buf, index=False)

    up = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("forecast_data.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
    )
    assert up.status_code == 201
    upload_id = up.json()["upload_id"]

    an = client.post(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/analyze",
        headers=headers,
        json={"mapping": up.json()["suggested_mapping"]},
    )
    assert an.status_code == 200

    cl = client.post(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/clean",
        headers=headers,
        json=an.json()["quality_report"]["recommended_decisions"],
    )
    assert cl.status_code == 200
    return headers, biz_id


def test_causal_features_have_zero_target_leakage_and_safe_mape() -> None:
    """Verify rolling/lag features strictly exclude y[t] and MAPE handles zeros safely."""
    dates = pd.date_range("2026-01-01", periods=10, freq="D")
    daily = pd.DataFrame(
        {"sale_date": dates, "units_sold": [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]}
    )
    feat = build_features_from_history(daily, start_date=dates[0])

    # At index 7 (value 80), lag_1 must be 70, rolling_mean_7 must be mean(10..70)=40
    assert feat.loc[7, "lag_1"] == 70.0
    assert feat.loc[7, "lag_7"] == 10.0
    assert feat.loc[7, "rolling_mean_7"] == 40.0

    # Safe MAPE when all actuals are 0 -> None
    zero_metrics = compute_regression_metrics(np.array([0.0, 0.0]), np.array([1.0, 2.0]))
    assert zero_metrics["mape_pct"] is None
    assert "zero" in zero_metrics["mape_note"].lower()

    # Mixed zeros & non-zeros -> computes over non-zero days only
    mixed_metrics = compute_regression_metrics(
        np.array([0.0, 10.0, 20.0]), np.array([2.0, 12.0, 18.0])
    )
    # Non-zero errors: |10-12|/10 = 0.20, |20-18|/20 = 0.10 -> mean = 15.0%
    assert mixed_metrics["mape_pct"] == 15.0


def test_ml_forecasting_chronological_splits_models_and_horizons(
    client: TestClient,
) -> None:
    """Verify 45-day SKU trains Baseline/RF/XGBoost chronologically and forecasts 7/30/60d."""
    headers, biz_id = _seed_forecast_dataset(client)
    base = f"/api/v1/businesses/{biz_id}/forecasting"

    prod_res = client.get(f"{base}/products", headers=headers)
    assert prod_res.status_code == 200
    products = {p["stock_code"]: p for p in prod_res.json()["products"]}
    assert products["SKU-LONG"]["ml_suitable"] is True
    assert products["SKU-LONG"]["xgboost_suitable"] is True
    assert products["SKU-SHORT"]["ml_suitable"] is True
    assert products["SKU-SHORT"]["xgboost_suitable"] is False
    assert products["SKU-TINY"]["ml_suitable"] is False

    # 1. Full ML forecast on SKU-LONG for 30-day horizon
    pred_res = client.get(
        f"{base}/predict?stock_code=SKU-LONG&horizon_days=30&model_choice=auto",
        headers=headers,
    )
    assert pred_res.status_code == 200
    data = pred_res.json()
    assert data["has_data"] is True
    assert data["is_sufficient_for_ml"] is True

    # Missing dates filled & strict chronological ordering
    split = data["split_info"]
    assert split["total_daily_observations"] == 45
    assert split["missing_dates_filled"] == 4
    assert split["train_start"] <= split["train_end"]
    assert split["train_end"] < split["validation_start"]
    assert split["validation_end"] < split["test_start"]

    # All 3 models evaluated
    models = {m["model_key"]: m for m in data["model_comparison"]}
    assert models["baseline"]["status"] == "evaluated"
    assert models["random_forest"]["status"] == "evaluated"
    assert models["xgboost"]["status"] == "evaluated"
    assert models["xgboost"]["test_metrics"]["mae"] is not None
    assert models["xgboost"]["test_metrics"]["rmse"] is not None

    # 7, 30, 60 day summaries present & monotonically non-decreasing
    horizons = {h["horizon_days"]: h for h in data["horizon_summaries"]}
    assert set(horizons.keys()) == {7, 30, 60}
    assert (
        horizons[7]["total_predicted_units"]
        <= horizons[30]["total_predicted_units"]
        <= horizons[60]["total_predicted_units"]
    )

    # Historical vs predicted clearly separated
    hist_pts = [p for p in data["series"] if not p["is_predicted"]]
    fut_pts = [p for p in data["series"] if p["is_predicted"]]
    assert len(hist_pts) == 45
    assert len(fut_pts) == 30
    assert all(p["actual_units"] is not None and p["predicted_units"] is None for p in hist_pts)
    assert all(p["actual_units"] is None and p["predicted_units"] >= 0 for p in fut_pts)
    assert hist_pts[-1]["date"] < fut_pts[0]["date"]
    assert len(data["limitations"]) >= 2


def test_xgboost_conditional_skip_insufficient_sku_and_isolation(
    client: TestClient,
) -> None:
    """Verify XGBoost skips unsuitable short data, tiny SKUs withhold forecasts, and isolation."""
    headers, biz_id = _seed_forecast_dataset(client)
    base = f"/api/v1/businesses/{biz_id}/forecasting"

    # SKU-SHORT: XGBoost must be skipped cleanly while RF & Baseline evaluate
    short_res = client.get(
        f"{base}/predict?stock_code=SKU-SHORT&horizon_days=7", headers=headers
    )
    assert short_res.status_code == 200
    short_models = {m["model_key"]: m for m in short_res.json()["model_comparison"]}
    assert short_models["baseline"]["status"] == "evaluated"
    assert short_models["random_forest"]["status"] == "evaluated"
    assert short_models["xgboost"]["status"] == "skipped"
    assert "suitability" in short_models["xgboost"]["skip_reason"].lower()

    # SKU-TINY: Insufficient data -> ML withheld honestly
    tiny_res = client.get(
        f"{base}/predict?stock_code=SKU-TINY&horizon_days=60", headers=headers
    )
    assert tiny_res.status_code == 200
    assert tiny_res.json()["is_sufficient_for_ml"] is False
    assert tiny_res.json()["horizon_summaries"] == []

    # Cross-user tenant isolation blocked (404)
    other_reg = register_verified_user(
        client,
        full_name="Other User",
        email="otherforecast@stocksense.ai",
        business_name="Other Store",
        password="Password123",
        accept_terms=True,
    ).json()
    other_headers = {"Authorization": f"Bearer {other_reg['access_token']}"}
    cross = client.get(f"{base}/products", headers=other_headers)
    assert cross.status_code == 404
