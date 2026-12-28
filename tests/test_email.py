"""Invitation and password reset emails, with a fake mail server."""

import smtplib
import ssl

import pytest

from app.core.config import settings
from app.services import auth as auth_service
from tests.b2_helpers import client  # noqa: F401
from tests.test_account_and_authoring import V1, _user
from tests.test_admin_users_invitations import _email
from tests.test_ownership_deletion_grades_usage import _admin


class FakeSMTP:
    sent: list = []
    contexts: list = []
    fail = False

    def __init__(self, *_args, **_kwargs) -> None: ...
    def __enter__(self): return self
    def __exit__(self, *_args) -> None: ...
    def ehlo(self) -> None: ...
    def starttls(self, *, context) -> None: self.contexts.append(context)

    def login(self, *_args) -> None:
        if self.fail:
            raise smtplib.SMTPAuthenticationError(535, b"no")

    def send_message(self, msg) -> None: self.sent.append(msg)


@pytest.fixture
def mail(monkeypatch):
    FakeSMTP.sent, FakeSMTP.contexts, FakeSMTP.fail = [], [], False
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    for key, value in {"smtp_host": "mail.test", "smtp_username": "u@test.com", "smtp_password": "p",
                       "frontend_url": "https://learn.test/"}.items():
        monkeypatch.setattr(settings, key, value)
    auth_service._reset_emailed_at.clear()
    return FakeSMTP


def test_invitation_is_emailed_and_survives_mail_failure(client, mail, monkeypatch) -> None:  # noqa: F811
    admin, to = _admin(), _email()
    made = client.post(f"{V1}/invitations", json={"email": to, "role": "trainer"}, headers=admin).json()
    assert made["email_sent"] is True and made["email_error"] is None
    assert mail.sent[0]["To"] == to
    assert f"https://learn.test/invite/{made['invite_token']}" in mail.sent[0].get_content()
    assert mail.contexts[0].verify_mode == ssl.CERT_REQUIRED and mail.contexts[0].check_hostname

    mail.fail = True
    failed = client.post(f"{V1}/invitations", json={"email": _email(), "role": "learner"}, headers=admin)
    assert failed.status_code == 201 and failed.json()["email_sent"] is False
    assert "authentication" in failed.json()["email_error"]

    monkeypatch.setattr(settings, "smtp_host", None)
    off = client.post(f"{V1}/invitations", json={"email": _email(), "role": "learner"}, headers=admin)
    assert off.status_code == 201 and off.json()["email_sent"] is False and off.json()["invite_token"]


def test_forgot_password_email_resets_and_reveals_nothing(client, mail) -> None:  # noqa: F811
    _, email, _ = _user()
    url = f"{V1}/auth/forgot-password"
    known = client.post(url, json={"email": email})
    unknown = client.post(url, json={"email": _email()})
    again = client.post(url, json={"email": email})
    assert known.status_code == unknown.status_code == again.status_code == 202
    assert known.json() == unknown.json() == again.json()
    assert [m["To"] for m in mail.sent] == [email]

    token = mail.sent[0].get_content().split("https://learn.test/reset-password/")[1].split()[0]
    done = client.post(f"{V1}/auth/reset-password", json={"token": token, "password": "emailed-pass-9"})
    assert done.status_code == 204
