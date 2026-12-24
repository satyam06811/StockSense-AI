"""Tests for 100 MB upload limit, chunked streaming, HTTP 413, and file validation."""

import io
from pathlib import Path
from typing import Generator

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


def _register_and_auth(client: TestClient) -> tuple[dict, int]:
    reg = register_verified_user(
        client,
        full_name="Upload Tester",
        email="upload100@stocksense.ai",
        business_name="Large Upload Retail",
        password="Password123",
        accept_terms=True,
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}, reg.json()["user"]["businesses"][0]["id"]


def _build_sized_csv_bytes(target_bytes: int) -> bytes:
    """Build a valid CSV payload of exact byte length without slow row loops."""
    header = b"InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
    row = b"INV-1,SKU-1,Widget,2,2026-01-01 10:00:00,10.00,C1,UK\n"
    body = header + row
    if target_bytes <= len(body):
        return body
    pad_len = target_bytes - len(body)
    # Pad the Description column of a second valid row so total size == target_bytes
    prefix = b"INV-2,SKU-2,"
    suffix = b",1,2026-01-01 10:00:00,5.00,C1,UK\n"
    pad_chars = max(0, pad_len - len(prefix) - len(suffix))
    return body + prefix + (b"A" * pad_chars) + suffix


@pytest.mark.parametrize("size_mb", [5, 25, 50, 99, 100])
def test_streaming_upload_accepts_up_to_100mb(
    client: TestClient, size_mb: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify 5, 25, 50, 99, and 100 MB (104,857,600 bytes) CSVs are accepted."""
    assert settings.MAX_UPLOAD_SIZE_MB == 100
    headers, biz_id = _register_and_auth(client)

    # For 5 MB, run full end-to-end persistence; for 25-100 MB, verify streaming + size boundary
    # without duplicating 100 MB of strings in SQLite JSON rows during unit tests.
    if size_mb == 5:
        payload = _build_sized_csv_bytes(5 * 1024 * 1024)
        res = client.post(
            f"/api/v1/businesses/{biz_id}/uploads",
            headers=headers,
            files={"file": ("data_5mb.csv", payload, "text/csv")},
        )
        assert res.status_code == 201
        assert res.json()["file_size_bytes"] == len(payload)
    else:
        from app.api.v1.endpoints import uploads as uploads_ep

        def _fast_inspect(**kwargs):
            kwargs["temp_path"].unlink(missing_ok=True)
            return {
                "upload_id": 1,
                "business_id": biz_id,
                "file_name": kwargs["safe_name"],
                "file_type": "csv",
                "file_size_bytes": kwargs["file_size_bytes"],
                "upload_status": "uploaded",
                "total_rows": 2,
                "detected_columns": ["InvoiceNo"],
                "standard_fields": ["InvoiceNo"],
                "required_fields": ["InvoiceNo"],
                "suggested_mapping": {"InvoiceNo": "InvoiceNo"},
                "raw_preview": [],
                "created_at": "2026-01-01T00:00:00Z",
            }

        monkeypatch.setattr(uploads_ep, "create_upload_and_inspect_from_temp", _fast_inspect)
        exact_bytes = size_mb * 1024 * 1024
        payload = b"InvoiceNo,StockCode\n" + b"1,A\n" + b"X" * (exact_bytes - 24)
        assert len(payload) == exact_bytes
        res = client.post(
            f"/api/v1/businesses/{biz_id}/uploads",
            headers=headers,
            files={"file": (f"data_{size_mb}mb.csv", payload, "text/csv")},
        )
        assert res.status_code == 201
        assert res.json()["file_size_bytes"] == exact_bytes


def test_upload_exceeding_100mb_returns_http_413(client: TestClient) -> None:
    """Files larger than 100 MB (104,857,600 bytes) must be rejected with HTTP 413."""
    headers, biz_id = _register_and_auth(client)
    oversized = b"InvoiceNo,StockCode\n" + b"X" * (100 * 1024 * 1024 + 1 - 20)
    assert len(oversized) == 104_857_601

    res = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("too_large.csv", oversized, "text/csv")},
    )
    assert res.status_code == 413
    assert "100 MB" in res.json()["detail"]


def test_invalid_format_and_corrupted_excel_handled_gracefully(client: TestClient) -> None:
    """Invalid extensions and corrupted .xlsx files must return controlled 400 errors."""
    headers, biz_id = _register_and_auth(client)

    bad_ext = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert "unsupported file format" in bad_ext.json()["detail"].lower()

    # Valid ZIP/XLSX magic header followed by corrupted bytes
    corrupted_xlsx = b"PK\x03\x04" + b"corrupted-zip-payload-not-an-excel-workbook"
    bad_xlsx = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={
            "file": (
                "corrupted.xlsx",
                corrupted_xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert bad_xlsx.status_code == 400
    assert "unable to read .xlsx" in bad_xlsx.json()["detail"].lower()
