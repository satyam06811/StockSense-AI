"""Shared test helper for completing OTP-verified registration in backend tests."""

from unittest.mock import patch

from fastapi.testclient import TestClient


def register_verified_user(
    client: TestClient,
    *,
    full_name: str,
    email: str,
    business_name: str,
    password: str = "Password123",
    business_type: str = "Retail",
    accept_terms: bool = True,
):
    """Execute the real send-otp -> verify-otp -> register flow with SMTP captured."""
    captured = {}

    def _capture_email(recipient_email: str, full_name: str, otp_code: str) -> None:
        captured["recipient"] = recipient_email
        captured["otp"] = otp_code

    with patch(
        "app.api.v1.endpoints.auth.send_otp_email", side_effect=_capture_email
    ):
        send_res = client.post(
            "/api/v1/auth/send-otp",
            json={
                "full_name": full_name,
                "email": email,
                "business_name": business_name,
                "business_type": business_type,
                "password": password,
                "accept_terms": accept_terms,
            },
        )
    assert send_res.status_code == 200, send_res.text

    verify_res = client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "otp": captured["otp"]},
    )
    assert verify_res.status_code == 200, verify_res.text
    verification_token = verify_res.json()["verification_token"]

    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "verification_token": verification_token},
    )
