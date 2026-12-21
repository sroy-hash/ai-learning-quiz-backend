import pytest
from pydantic import ValidationError

from app.schemas.auth import AcceptInviteRequest, LoginRequest, RefreshRequest


def test_accept_invite_normalizes_and_validates():
    payload = AcceptInviteRequest(
        token="invite-token-123",
        name="Anurag",
        password="StrongPass123",
    )
    assert payload.name == "Anurag"


def test_accept_invite_rejects_short_password():
    with pytest.raises(ValidationError):
        AcceptInviteRequest(
            token="invite-token-123",
            name="Anurag",
            password="short",
        )


def test_login_normalizes_email():
    payload = LoginRequest(
        email="Ab.C@EXAMPLE.com",
        password="password123",
    )
    assert payload.email == "ab.c@example.com"


def test_login_rejects_invalid_email():
    with pytest.raises(ValidationError):
        LoginRequest(
            email="invalid-email",
            password="password123",
        )


def test_refresh_requires_token():
    with pytest.raises(ValidationError):
        RefreshRequest(refresh_token="")
