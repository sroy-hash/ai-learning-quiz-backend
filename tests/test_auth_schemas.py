import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginRequest, RefreshRequest, SignupRequest


def test_signup_normalizes_email():
    payload = SignupRequest(
        organization_name="Acme",
        name="Anurag",
        email="Ab.C@EXAMPLE.com",
        password="StrongPass123",
    )

    assert payload.email == "ab.c@example.com"


def test_signup_rejects_short_password():
    with pytest.raises(ValidationError):
        SignupRequest(
            organization_name="Acme",
            name="Anurag",
            email="test@example.com",
            password="short",
        )


def test_signup_rejects_invalid_email():
    with pytest.raises(ValidationError):
        SignupRequest(
            organization_name="Acme",
            name="Anurag",
            email="invalid-email",
            password="StrongPass123",
        )


def test_login_accepts_missing_org_id():
    payload = LoginRequest(
        email="test@example.com",
        password="password123",
    )

    assert payload.org_id is None


def test_refresh_requires_token():
    with pytest.raises(ValidationError):
        RefreshRequest(refresh_token="")