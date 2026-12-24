"""Phase 6 verification tests for RFM scoring, K-Means segmentation, evaluation, and guest handling."""

import io
from pathlib import Path
from typing import Generator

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


def _seed_customer_dataset(client: TestClient) -> tuple[dict, int]:
    """Seed diverse customer RFM profiles plus anonymous/guest and cancelled rows."""
    reg = register_verified_user(
        client,
        full_name="Segmentation Owner",
        email="rfm@stocksense.ai",
        business_name="RFM Retail Co",
        password="Password123",
        accept_terms=True,
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    biz_id = reg.json()["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    rows = []

    def add_tx(inv: str, sku: str, qty: int, price: float, dt: str, cid: str, country: str = "UK"):
        rows.append(
            {
                "InvoiceNo": inv,
                "StockCode": sku,
                "Description": f"Item {sku}",
                "Quantity": str(qty),
                "InvoiceDate": dt,
                "UnitPrice": f"{price:.2f}",
                "CustomerID": cid,
                "Country": country,
            }
        )

    # Group 1: Champions (Very recent 2026-03-28..30, high frequency 4-5, high monetary $800+)
    for i, cid in enumerate(["CHAMP-1", "CHAMP-2", "CHAMP-3"]):
        add_tx(f"INV-C{i}1", "SKU-1", 4, 50.0, "2026-03-05 10:00:00", cid, "UK")
        add_tx(f"INV-C{i}2", "SKU-2", 5, 60.0, "2026-03-15 11:00:00", cid, "UK")
        add_tx(f"INV-C{i}3", "SKU-1", 3, 50.0, "2026-03-22 12:00:00", cid, "UK")
        add_tx(f"INV-C{i}4", "SKU-3", 4, 80.0, "2026-03-29 14:00:00", cid, "UK")

    # Group 2: New / Recent Low-Frequency Buyers (Very recent 2026-03-27..29, freq=1, low-mod spend)
    for i, cid in enumerate(["NEW-1", "NEW-2", "NEW-3"]):
        add_tx(f"INV-N{i}1", "SKU-2", 1, 35.0, "2026-03-28 09:00:00", cid, "Germany")

    # Group 3: At Risk / Dormant Repeat Buyers (Old 2025-10..11, moderate freq=2, solid spend $300)
    for i, cid in enumerate(["RISK-1", "RISK-2", "RISK-3"]):
        add_tx(f"INV-R{i}1", "SKU-1", 3, 50.0, "2025-10-10 10:00:00", cid, "France")
        add_tx(f"INV-R{i}2", "SKU-2", 3, 50.0, "2025-11-05 15:00:00", cid, "France")

    # Group 4: Lost / Old One-Time Low-Spend Buyers (Very old 2025-07, freq=1, $20)
    for i, cid in enumerate(["LOST-1", "LOST-2", "LOST-3"]):
        add_tx(f"INV-L{i}1", "SKU-4", 1, 20.0, "2025-07-01 10:00:00", cid, "Spain")

    # Anonymous / Guest Transactions (missing CustomerID -> MUST be handled separately)
    add_tx("INV-GUEST-1", "SKU-1", 2, 50.0, "2026-03-29 16:00:00", "", "UK")
    add_tx("INV-GUEST-2", "SKU-2", 1, 40.0, "2026-03-30 10:00:00", "", "UK")

    # Cancellation for CHAMP-1 (MUST be excluded from RFM monetary/frequency)
    add_tx("C9991", "SKU-1", -2, 50.0, "2026-03-30 11:00:00", "CHAMP-1", "UK")

    csv_buf = io.StringIO()
    pd.DataFrame(rows).to_csv(csv_buf, index=False)

    up = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("customers.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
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


def test_rfm_kmeans_silhouette_and_anonymous_separation(client: TestClient) -> None:
    """Verify RFM calculations, centroid-interpreted K-Means segments, silhouette, and guest isolation."""
    headers, biz_id = _seed_customer_dataset(client)
    base = f"/api/v1/businesses/{biz_id}/analytics/customers"

    ov_res = client.get(f"{base}/overview?n_clusters=4", headers=headers)
    assert ov_res.status_code == 200
    ov = ov_res.json()

    assert ov["has_data"] is True
    assert ov["has_identified_customers"] is True
    assert str(ov["reference_date"]) == "2026-03-31"

    # 12 identified customers (3 Champ + 3 New + 3 Risk + 3 Lost); GUEST excluded!
    rfm = ov["rfm_overview"]
    assert rfm["identified_customers"] == 12
    # Identified revenue = 3*(970) + 3*(35) + 3*(300) + 3*(20) = 2910 + 105 + 900 + 60 = 3975.0
    assert rfm["identified_revenue"] == 3975.0
    assert rfm["identified_orders"] == 24  # 3*4 + 3*1 + 3*2 + 3*1
    assert rfm["high_value_customers_count"] >= 3

    # Repeat purchase behaviour: 6 repeat buyers (CHAMP + RISK) / 12 = 50.0%
    rep = ov["repeat_behaviour"]
    assert rep["repeat_buyers"] == 6
    assert rep["one_time_buyers"] == 6
    assert rep["repeat_purchase_rate_pct"] == 50.0

    # Anonymous summary tracked separately
    anon = ov["anonymous_summary"]
    assert anon["anonymous_orders"] == 2
    assert anon["anonymous_revenue"] == 140.0
    assert anon["anonymous_transactions"] == 2

    # Model Evaluation includes Silhouette Score
    eval_info = ov["model_evaluation"]
    assert eval_info["selected_k"] == 4
    assert eval_info["silhouette_score"] is not None
    assert eval_info["silhouette_score"] > 0.5

    # Verify interpreted segments reflect real RFM characteristics (Champions vs Lost/At Risk)
    segments = {s["segment_name"]: s for s in ov["segments"]}
    assert "Champions" in segments
    champ_seg = segments["Champions"]
    assert champ_seg["avg_frequency"] == 4.0
    assert champ_seg["avg_monetary"] == 970.0
    assert champ_seg["avg_recency_days"] < 10.0

    # Customer list must never contain 'GUEST'
    list_res = client.get(f"{base}/list?n_clusters=4&limit=50", headers=headers)
    assert list_res.status_code == 200
    cust_ids = {c["customer_id"] for c in list_res.json()["customers"]}
    assert len(cust_ids) == 12
    assert "GUEST" not in cust_ids

    # Search & segment filter
    champ_list = client.get(
        f"{base}/list?n_clusters=4&segment=Champions&search=CHAMP-1", headers=headers
    )
    assert champ_list.status_code == 200
    assert champ_list.json()["total_count"] == 1
    assert champ_list.json()["customers"][0]["monetary"] == 970.0

    # Export CSV download
    export_res = client.get(f"{base}/export?n_clusters=4", headers=headers)
    assert export_res.status_code == 200
    assert "text/csv" in export_res.headers["content-type"]
    csv_text = export_res.text
    assert "customer_id,country,recency_days" in csv_text
    assert "CHAMP-1" in csv_text
    assert "GUEST" not in csv_text


def test_auto_k_selection_empty_business_and_isolation(client: TestClient) -> None:
    """Verify auto-k Silhouette selection, guest-only/empty handling, and tenant isolation."""
    headers, biz_id = _seed_customer_dataset(client)
    auto_res = client.get(
        f"/api/v1/businesses/{biz_id}/analytics/customers/overview",
        headers=headers,
    )
    assert auto_res.status_code == 200
    assert len(auto_res.json()["model_evaluation"]["candidates"]) >= 2

    # Register a fresh empty user/business
    empty_reg = register_verified_user(
        client,
        full_name="Fresh Buyer",
        email="freshbuyer@stocksense.ai",
        business_name="Empty Customer Store",
        password="Password123",
        accept_terms=True,
    ).json()
    empty_headers = {"Authorization": f"Bearer {empty_reg['access_token']}"}
    empty_biz = empty_reg["user"]["businesses"][0]["id"]

    empty_ov = client.get(
        f"/api/v1/businesses/{empty_biz}/analytics/customers/overview",
        headers=empty_headers,
    )
    assert empty_ov.status_code == 200
    assert empty_ov.json()["has_data"] is False
    assert empty_ov.json()["has_identified_customers"] is False
    assert empty_ov.json()["segments"] == []

    # Cross-user access blocked (404)
    cross = client.get(
        f"/api/v1/businesses/{biz_id}/analytics/customers/overview",
        headers=empty_headers,
    )
    assert cross.status_code == 404
