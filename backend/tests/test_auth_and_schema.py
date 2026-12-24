"""Phase 2 verification tests for authentication, JWT protection, tenancy, and schema."""

from datetime import datetime, timedelta, timezone
from typing import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.deps import get_db
from app.core.security import decode_access_token
from app.db.base import Base
from app.main import app
from app.models.pending_registration import PendingRegistration
from app.models.user import User
from app.services.email_service import EmailDeliveryError
from tests.auth_helpers import register_verified_user


@pytest.fixture()
def test_db_session() -> Generator[Session, None, None]:
    """Provide an isolated SQLite in-memory database with FK enforcement for API tests."""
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
def client(test_db_session: Session) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the isolated test DB session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_schema_tables_and_mysql_ddl_compile() -> None:
    """Verify all 8 required tables exist and compile cleanly for MySQL."""
    expected_tables = {
        "users",
        "pending_registrations",
        "businesses",
        "products",
        "customers",
        "sales",
        "sale_items",
        "inventory",
        "upload_history",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    mysql_dialect = mysql.dialect()
    for table_name in expected_tables:
        ddl = str(
            CreateTable(Base.metadata.tables[table_name]).compile(dialect=mysql_dialect)
        )
        assert f"CREATE TABLE {table_name}" in ddl


def test_health_endpoint_works(client: TestClient) -> None:
    """Phase 1 health endpoint continues to return HTTP 200."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["app_name"] == "StockSense AI"


def test_register_login_profile_and_logout_flow(client: TestClient) -> None:
    """Verify OTP registration, duplicate rejection, login, invalid password, /me, and /logout."""
    reg_res = register_verified_user(
        client,
        full_name="Alex Morgan",
        email="Alex.Morgan@gmail.com",
        business_name="Northstar Retail",
        business_type="Apparel",
        password="Password123",
        accept_terms=True,
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["email"] == "alex.morgan@gmail.com"
    assert "password_hash" not in reg_data["user"]
    assert len(reg_data["user"]["businesses"]) == 1
    assert reg_data["user"]["businesses"][0]["business_name"] == "Northstar Retail"

    # Duplicate email must be rejected on send-otp
    dup_res = client.post(
        "/api/v1/auth/send-otp",
        json={
            "full_name": "Alex Morgan",
            "email": "alex.morgan@gmail.com",
            "business_name": "Northstar Retail",
            "password": "Password123",
            "accept_terms": True,
        },
    )
    assert dup_res.status_code == 409

    # Invalid password login must be rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex.morgan@gmail.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds with remember_me extended expiration
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "alex.morgan@gmail.com",
            "password": "Password123",
            "remember_me": True,
        },
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    decoded = decode_access_token(token)
    assert decoded["email"] == "alex.morgan@gmail.com"

    # Protected /me endpoint fails without token and succeeds with token
    unauth_me = client.get("/api/v1/auth/me")
    assert unauth_me.status_code == 401

    bad_token_me = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}
    )
    assert bad_token_me.status_code == 401

    me_res = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "Alex Morgan"

    # Protected logout
    logout_res = client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}
    )
    assert logout_res.status_code == 200
    assert logout_res.json()["message"] == "Successfully logged out."


def test_registration_validation_errors(client: TestClient) -> None:
    """Weak passwords, unaccepted terms, and invalid email must be rejected with 422."""
    weak_pw = client.post(
        "/api/v1/auth/send-otp",
        json={
            "full_name": "Jordan Lee",
            "email": "jordan@gmail.com",
            "business_name": "Lee Mart",
            "password": "onlyletters",
            "accept_terms": True,
        },
    )
    assert weak_pw.status_code == 422

    no_terms = client.post(
        "/api/v1/auth/send-otp",
        json={
            "full_name": "Jordan Lee",
            "email": "jordan@gmail.com",
            "business_name": "Lee Mart",
            "password": "Password123",
            "accept_terms": False,
        },
    )
    assert no_terms.status_code == 422

    bad_email = client.post(
        "/api/v1/auth/send-otp",
        json={
            "full_name": "Jordan Lee",
            "email": "not-an-email",
            "business_name": "Lee Mart",
            "password": "Password123",
            "accept_terms": True,
        },
    )
    assert bad_email.status_code == 422


def test_business_ownership_isolation(client: TestClient) -> None:
    """Ensure users can only access their own businesses."""
    res_a = register_verified_user(
        client,
        full_name="User A",
        email="usera@gmail.com",
        business_name="Store Alpha",
        password="Password123",
        accept_terms=True,
    )
    res_b = register_verified_user(
        client,
        full_name="User B",
        email="userb@gmail.com",
        business_name="Store Beta",
        password="Password123",
        accept_terms=True,
    )
    token_a = res_a.json()["access_token"]
    token_b = res_b.json()["access_token"]
    biz_b_id = res_b.json()["user"]["businesses"][0]["id"]

    # User A only sees Store Alpha
    list_a = client.get(
        "/api/v1/businesses", headers={"Authorization": f"Bearer {token_a}"}
    )
    assert list_a.status_code == 200
    assert [b["business_name"] for b in list_a.json()] == ["Store Alpha"]

    # User A cannot inspect User B's business
    cross_access = client.get(
        f"/api/v1/businesses/{biz_b_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert cross_access.status_code == 404

    # User B can inspect Store Beta
    own_access = client.get(
        f"/api/v1/businesses/{biz_b_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert own_access.status_code == 200
    assert own_access.json()["business_name"] == "Store Beta"


def test_otp_verification_security_scenarios(
    client: TestClient, test_db_session: Session
) -> None:
    """Cover OTP security rules: unverified block, wrong OTP, 5 attempts, expiry, resend, SMTP failure."""
    email = "secure.otp@gmail.com"
    payload = {
        "full_name": "Secure Tester",
        "email": email,
        "business_name": "Secure Store",
        "password": "Password123",
        "accept_terms": True,
    }

    # 1. Direct /register without OTP verification must fail
    unverified_reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "verification_token": "fake-unverified-token-123456"},
    )
    assert unverified_reg.status_code == 400

    # 2. SMTP failure returns 503 and creates no user or pending record
    with patch(
        "app.api.v1.endpoints.auth.send_otp_email",
        side_effect=EmailDeliveryError("SMTP unavailable"),
    ):
        smtp_fail = client.post("/api/v1/auth/send-otp", json=payload)
    assert smtp_fail.status_code == 503
    assert test_db_session.scalar(select(User).where(User.email == email)) is None

    # 3. Valid send-otp stores hashed OTP and does NOT create active user yet
    sent_otps = []

    def _capture(recipient_email: str, full_name: str, otp_code: str) -> None:
        sent_otps.append(otp_code)

    with patch("app.api.v1.endpoints.auth.send_otp_email", side_effect=_capture):
        send_res = client.post("/api/v1/auth/send-otp", json=payload)
    assert send_res.status_code == 200
    assert len(sent_otps) == 1
    first_otp = sent_otps[0]
    assert len(first_otp) == 6 and first_otp.isdigit()
    assert "otp" not in send_res.json()
    assert test_db_session.scalar(select(User).where(User.email == email)) is None

    pending = test_db_session.scalar(
        select(PendingRegistration).where(PendingRegistration.email == email)
    )
    assert pending is not None
    assert pending.otp_hash != first_otp
    assert pending.password_hash != payload["password"]

    # 4. Immediate resend is blocked by 60-second cooldown
    with patch("app.api.v1.endpoints.auth.send_otp_email", side_effect=_capture):
        cooldown_res = client.post("/api/v1/auth/send-otp", json=payload)
    assert cooldown_res.status_code == 429

    # 5. Five incorrect OTP attempts block further verification
    wrong_otp = "000000" if first_otp != "000000" else "999999"
    for attempt_idx in range(5):
        bad_verify = client.post(
            "/api/v1/auth/verify-otp", json={"email": email, "otp": wrong_otp}
        )
        if attempt_idx < 4:
            assert bad_verify.status_code == 400
        else:
            assert bad_verify.status_code == 429

    # Even correct first OTP is now blocked after 5 attempts
    blocked_verify = client.post(
        "/api/v1/auth/verify-otp", json={"email": email, "otp": first_otp}
    )
    assert blocked_verify.status_code == 429

    # 6. Simulate cooldown elapsed -> resend generates new OTP and invalidates old OTP
    pending.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=65)
    test_db_session.commit()

    with patch("app.api.v1.endpoints.auth.send_otp_email", side_effect=_capture):
        resend_res = client.post("/api/v1/auth/send-otp", json=payload)
    assert resend_res.status_code == 200
    second_otp = sent_otps[-1]

    # Old OTP must fail if different from new OTP
    if first_otp != second_otp:
        old_otp_res = client.post(
            "/api/v1/auth/verify-otp", json={"email": email, "otp": first_otp}
        )
        assert old_otp_res.status_code == 400

    # 7. Expired OTP must be rejected
    test_db_session.refresh(pending)
    pending.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    test_db_session.commit()
    expired_res = client.post(
        "/api/v1/auth/verify-otp", json={"email": email, "otp": second_otp}
    )
    assert expired_res.status_code == 400
    assert "expired" in expired_res.json()["detail"].lower()

    # 8. Restore expiry, verify valid OTP -> single-use -> complete registration
    pending.expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    test_db_session.commit()

    ok_verify = client.post(
        "/api/v1/auth/verify-otp", json={"email": email, "otp": second_otp}
    )
    assert ok_verify.status_code == 200
    v_token = ok_verify.json()["verification_token"]

    # Reusing same OTP must fail (single-use)
    reuse_otp = client.post(
        "/api/v1/auth/verify-otp", json={"email": email, "otp": second_otp}
    )
    assert reuse_otp.status_code == 400

    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "verification_token": v_token},
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["user"]["email"] == email

    # Login works with the registered password
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123"},
    )
    assert login_res.status_code == 200
