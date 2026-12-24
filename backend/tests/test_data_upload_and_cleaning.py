"""Phase 3 verification tests for CSV/Excel upload, data quality, cleaning, and isolation."""

import io
from pathlib import Path
from typing import Generator

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.deps import get_db
from app.core.config import settings
from app.db.base import Base
from app.main import app
from tests.auth_helpers import register_verified_user
from app.models.sale import Sale
from app.models.upload_data import CleanedTransaction, RawTransaction
from app.services.data_processing import file_loader


@pytest.fixture()
def temp_storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate uploaded files per test run."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_STORAGE_DIR", str(upload_dir))
    return upload_dir


@pytest.fixture()
def test_db_session() -> Generator[Session, None, None]:
    """Provide an isolated SQLite in-memory database with FK enforcement."""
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
    """Return FastAPI TestClient backed by isolated DB and storage."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register_user(client: TestClient, email: str, business_name: str) -> dict:
    res = register_verified_user(
        client,
        full_name=f"Owner of {business_name}",
        email=email,
        business_name=business_name,
        password="Password123",
        accept_terms=True,
    )
    assert res.status_code == 201
    return res.json()


def _sample_retail_rows() -> list[dict]:
    """Realistic retail rows exercising every cleaning rule."""
    return [
        # 1. Valid ordinary sale
        {
            "OrderID": "INV-1001",
            "SKU": "SKU-A1",
            "ProductName": " Wireless   Mouse ",
            "Qty": "3",
            "OrderDate": "2026-02-10 10:15:00",
            "Price": "24.50",
            "CustomerID": "CUST-01",
            "Country": "United Kingdom",
        },
        # 2. Exact duplicate of Row 1
        {
            "OrderID": "INV-1001",
            "SKU": "SKU-A1",
            "ProductName": "Wireless Mouse",
            "Qty": "3",
            "OrderDate": "2026-02-10 10:15:00",
            "Price": "24.50",
            "CustomerID": "CUST-01",
            "Country": "United Kingdom",
        },
        # 3. Valid ordinary sale with missing CustomerID (guest POS order)
        {
            "OrderID": "INV-1002",
            "SKU": "SKU-B2",
            "ProductName": "USB-C Hub",
            "Qty": "2",
            "OrderDate": "2026-02-10 11:00:00",
            "Price": "35.00",
            "CustomerID": "",
            "Country": "Germany",
        },
        # 4. Cancellation invoice (C-prefix)
        {
            "OrderID": "C1001",
            "SKU": "SKU-A1",
            "ProductName": "Wireless Mouse",
            "Qty": "-1",
            "OrderDate": "2026-02-10 12:30:00",
            "Price": "24.50",
            "CustomerID": "CUST-01",
            "Country": "United Kingdom",
        },
        # 5. Negative quantity on non-cancellation invoice (must be quarantined)
        {
            "OrderID": "INV-1003",
            "SKU": "SKU-C3",
            "ProductName": "Mechanical Keyboard",
            "Qty": "-2",
            "OrderDate": "2026-02-10 13:00:00",
            "Price": "79.99",
            "CustomerID": "CUST-02",
            "Country": "France",
        },
        # 6. Negative unit price (must be quarantined)
        {
            "OrderID": "INV-1004",
            "SKU": "SKU-D4",
            "ProductName": "Manual Fee Adjustment",
            "Qty": "1",
            "OrderDate": "2026-02-10 14:00:00",
            "Price": "-10.00",
            "CustomerID": "CUST-02",
            "Country": "France",
        },
        # 7. Zero unit price + missing Description
        {
            "OrderID": "INV-1005",
            "SKU": "SKU-E5",
            "ProductName": "",
            "Qty": "1",
            "OrderDate": "2026-02-10 15:00:00",
            "Price": "0",
            "CustomerID": "CUST-03",
            "Country": "Spain",
        },
        # 8. Invalid date
        {
            "OrderID": "INV-1006",
            "SKU": "SKU-F6",
            "ProductName": "Laptop Stand",
            "Qty": "1",
            "OrderDate": "not-a-date",
            "Price": "45.00",
            "CustomerID": "CUST-04",
            "Country": "Italy",
        },
    ]


def test_phase3_tables_compile_for_mysql() -> None:
    """Verify raw_transactions and cleaned_transactions compile cleanly in MySQL dialect."""
    mysql_dialect = mysql.dialect()
    for table_name in ("upload_history", "raw_transactions", "cleaned_transactions"):
        assert table_name in Base.metadata.tables
        ddl = str(
            CreateTable(Base.metadata.tables[table_name]).compile(dialect=mysql_dialect)
        )
        assert f"CREATE TABLE {table_name}" in ddl


def test_csv_upload_quality_cleaning_and_audit_preservation(
    client: TestClient, test_db_session: Session
) -> None:
    """End-to-end CSV workflow preserving raw rows and separating anomalies."""
    auth = _register_user(client, "csv@retail.com", "CSV Retail Store")
    token = auth["access_token"]
    biz_id = auth["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    csv_buf = io.StringIO()
    pd.DataFrame(_sample_retail_rows()).to_csv(csv_buf, index=False)
    csv_bytes = csv_buf.getvalue().encode("utf-8")

    # 1. Upload & preview
    up_res = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("retail_feb.csv", csv_bytes, "text/csv")},
    )
    assert up_res.status_code == 201
    up_data = up_res.json()
    upload_id = up_data["upload_id"]
    assert up_data["total_rows"] == 8
    assert up_data["upload_status"] == "uploaded"
    # Verify smart auto-mapping mapped aliased headers
    assert up_data["suggested_mapping"]["InvoiceNo"] == "OrderID"
    assert up_data["suggested_mapping"]["StockCode"] == "SKU"
    assert up_data["suggested_mapping"]["Quantity"] == "Qty"
    assert up_data["suggested_mapping"]["UnitPrice"] == "Price"

    # 2. Analyze quality report
    an_res = client.post(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/analyze",
        headers=headers,
        json={"mapping": up_data["suggested_mapping"]},
    )
    assert an_res.status_code == 200
    qr = an_res.json()["quality_report"]
    assert qr["total_rows"] == 8
    assert qr["duplicate_records"]["count"] == 1
    assert qr["cancellation_invoices"]["count"] == 1
    assert qr["invalid_quantities"]["negative_non_cancellation_count"] == 1
    assert qr["invalid_prices"]["negative_price_count"] == 1
    assert qr["invalid_prices"]["zero_price_count"] == 1
    assert qr["invalid_dates"]["count"] == 1
    assert qr["missing_customer_id"]["count"] == 1
    assert qr["usable_ordinary_sales_rows"] == 2  # Row 1 + Row 3 (guest order)

    # 3. Execute cleaning with reviewed decisions
    clean_res = client.post(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/clean",
        headers=headers,
        json=qr["recommended_decisions"],
    )
    assert clean_res.status_code == 200
    clean_data = clean_res.json()
    summary = clean_data["summary"]
    assert summary["total_rows"] == 8
    assert summary["ordinary_sales_rows"] == 2
    assert summary["cancellation_rows"] == 1
    assert summary["duplicate_rows"] == 1
    assert summary["quarantined_rows"] == 4
    assert summary["missing_customer_rows"] == 1
    assert len(clean_data["cleaning_log"]) >= 5

    # Verify zero silent deletion: raw_transactions == 8 and cleaned_transactions == 8
    raw_count = len(
        test_db_session.scalars(
            select(RawTransaction).where(RawTransaction.upload_id == upload_id)
        ).all()
    )
    cleaned_rows = test_db_session.scalars(
        select(CleanedTransaction).where(CleanedTransaction.upload_id == upload_id)
    ).all()
    assert raw_count == 8
    assert len(cleaned_rows) == 8

    # Verify guest sale preserved and cancellation never added to core Sales table
    core_sales = test_db_session.scalars(
        select(Sale).where(Sale.business_id == biz_id)
    ).all()
    sale_invoices = {s.invoice_number for s in core_sales}
    assert sale_invoices == {"INV-1001", "INV-1002"}
    assert "C1001" not in sale_invoices

    # 4. Paginated records endpoints (raw vs cleaned + status filter)
    raw_rec = client.get(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/records?dataset=raw",
        headers=headers,
    )
    assert raw_rec.status_code == 200
    assert raw_rec.json()["total_count"] == 8

    cancel_rec = client.get(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/records?dataset=cleaned&record_status=cancellation",
        headers=headers,
    )
    assert cancel_rec.status_code == 200
    assert cancel_rec.json()["total_count"] == 1
    assert cancel_rec.json()["records"][0]["InvoiceNo"] == "C1001"

    # 5. History & original file download
    hist_res = client.get(f"/api/v1/businesses/{biz_id}/uploads", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1
    assert hist_res.json()[0]["upload_status"] == "completed"

    dl_res = client.get(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/download-original",
        headers=headers,
    )
    assert dl_res.status_code == 200
    assert dl_res.content == csv_bytes


def test_xlsx_and_xls_upload_support_and_validation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify XLSX parsing via openpyxl, XLS dispatch via xlrd, and bad file rejection."""
    auth = _register_user(client, "excel@retail.com", "Excel Mart")
    token = auth["access_token"]
    biz_id = auth["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Valid XLSX workbook
    xlsx_buf = io.BytesIO()
    pd.DataFrame(_sample_retail_rows()[:3]).to_excel(
        xlsx_buf, index=False, engine="openpyxl"
    )
    xlsx_res = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={
            "file": (
                "march_sales.xlsx",
                xlsx_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_res.status_code == 201
    assert xlsx_res.json()["file_type"] == "xlsx"
    assert xlsx_res.json()["total_rows"] == 3

    # 2. Valid XLS dispatch (verify OLE2 magic signature + xlrd engine call)
    sample_df = pd.DataFrame(_sample_retail_rows()[:2])
    captured_engines = []

    def _fake_read_excel(_bio, engine=None, **_kwargs):
        captured_engines.append(engine)
        return sample_df.astype(str)

    monkeypatch.setattr(file_loader.pd, "read_excel", _fake_read_excel)
    ole2_header = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1" + b"\x00" * 64
    xls_res = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("legacy_sales.xls", ole2_header, "application/vnd.ms-excel")},
    )
    assert xls_res.status_code == 201
    assert xls_res.json()["file_type"] == "xls"
    assert captured_engines == ["xlrd"]

    # 3. Reject unsupported extension
    bad_ext = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("notes.txt", b"hello,world", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # 4. Reject spoofed .xlsx without ZIP magic bytes
    fake_xlsx = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("spoofed.xlsx", b"not-an-excel-zip", "application/octet-stream")},
    )
    assert fake_xlsx.status_code == 400


def test_unauthorized_cross_user_upload_access_blocked(client: TestClient) -> None:
    """Ensure User B cannot read, analyze, clean, list, or download User A's uploads."""
    user_a = _register_user(client, "ownera@retail.com", "Alpha Goods")
    user_b = _register_user(client, "ownerb@retail.com", "Beta Goods")

    biz_a = user_a["user"]["businesses"][0]["id"]
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    csv_buf = io.StringIO()
    pd.DataFrame(_sample_retail_rows()[:2]).to_csv(csv_buf, index=False)
    up_res = client.post(
        f"/api/v1/businesses/{biz_a}/uploads",
        headers=headers_a,
        files={"file": ("alpha.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
    )
    assert up_res.status_code == 201
    upload_id = up_res.json()["upload_id"]

    # Every User B probe against Alpha Goods' business/upload must fail with 404
    assert (
        client.get(f"/api/v1/businesses/{biz_a}/uploads", headers=headers_b).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/uploads/{upload_id}", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/uploads/{upload_id}/records",
            headers=headers_b,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/businesses/{biz_a}/uploads/{upload_id}/download-original",
            headers=headers_b,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/uploads/{upload_id}/analyze",
            headers=headers_b,
            json={"mapping": up_res.json()["suggested_mapping"]},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/uploads/{upload_id}/clean",
            headers=headers_b,
            json={},
        ).status_code
        == 404
    )
