"""Invitation and password reset emails, with a fake mail server."""

import asyncio
import json
import smtplib
import ssl

import httpx
import pytest

from app.core.config import settings
from app.services import auth as auth_service
from app.services.email import send_test_email
from tests.b2_helpers import client  # noqa: F401
from tests.test_account_and_authoring import V1, _user
from tests.test_admin_users_invitations import _email
from tests.test_ownership_deletion_grades_usage import _admin


class FakeSMTP:
    sent: list = []
    contexts: list = []
    fail = False
    blocked: set = set()
    ports: list = []
    passwords: list = []
    esmtp_features = {"auth": "LOGIN PLAIN"}

    def __init__(self, _host, port, **kwargs) -> None:
        self.port = port
        self.ports.append(port)
        if "context" in kwargs:
            self.contexts.append(kwargs["context"])
    def __enter__(self): return self
    def __exit__(self, *_args) -> None: ...
    def ehlo(self) -> None: ...
    def starttls(self, *, context) -> None: self.contexts.append(context)

    def close(self) -> None: ...
    def auth_plain(self, _challenge=None) -> str: return ""

    def auth(self, *_args) -> None:
        if self.port in self.blocked:
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        self.passwords.append(self.password)
        if self.fail:
            raise smtplib.SMTPAuthenticationError(535, b"no")

    def send_message(self, msg) -> None: self.sent.append(msg)


@pytest.fixture
def mail(monkeypatch):
    FakeSMTP.sent, FakeSMTP.contexts, FakeSMTP.fail = [], [], False
    FakeSMTP.blocked, FakeSMTP.ports, FakeSMTP.passwords = set(), [], []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(settings, "email_api_key", None)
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


def test_a_blocked_mail_port_falls_back_to_the_other_one(mail) -> None:
    mail.blocked = {587}
    assert asyncio.run(send_test_email("a@b.test")) == (True, None)
    assert mail.ports == [587, 465] and len(mail.sent) == 1
    assert mail.contexts[-1].verify_mode == ssl.CERT_REQUIRED

    mail.blocked = {587, 465}
    sent, reason = asyncio.run(send_test_email("a@b.test"))
    assert not sent and "port 587" in reason and "port 465" in reason and "EMAIL_API_KEY" in reason


def test_a_wrong_password_is_tried_once_and_named(mail) -> None:
    mail.fail = True
    sent, reason = asyncio.run(send_test_email("a@b.test"))
    assert not sent and "App Password" in reason and mail.ports == [587]


def test_spaces_in_a_copied_gmail_app_password_are_removed(mail, monkeypatch) -> None:
    monkeypatch.setattr(settings, "smtp_host", "smtp.gmail.com")
    monkeypatch.setattr(settings, "smtp_password", "abcd\u00a0efgh ijkl mnop")
    assert asyncio.run(send_test_email("a@b.test"))[0] and mail.passwords == ["abcdefghijklmnop"]


@pytest.mark.parametrize("provider, host, auth_header", [
    ("brevo", "api.brevo.com", "api-key"), ("resend", "api.resend.com", "authorization"),
])
def test_email_over_https(mail, monkeypatch, provider, host, auth_header) -> None:
    calls, status = [], 201
    real_client = httpx.AsyncClient

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, json={"message": "key-123 is wrong"})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(answer), **kw))
    monkeypatch.setattr(settings, "email_api_provider", provider)
    monkeypatch.setattr(settings, "email_api_key", "key-123")
    monkeypatch.setattr(settings, "smtp_from_email", "from@b.test")
    assert asyncio.run(send_test_email("a@b.test")) == (True, None)
    assert calls[0].url.host == host and "key-123" in calls[0].headers[auth_header]
    assert "a@b.test" in json.dumps(json.loads(calls[0].content)["to"]) and not mail.ports

    status = 401
    sent, reason = asyncio.run(send_test_email("a@b.test"))
    assert not sent and "401" in reason and "key-123" not in reason
