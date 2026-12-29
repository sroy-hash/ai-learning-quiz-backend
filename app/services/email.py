"""Optional email for user invitations and password resets: SMTP, or an HTTPS email service.

SMTP uses Python's standard-library ``smtplib`` in a worker thread so it
never blocks FastAPI's event loop. Passwords and tokens are never logged.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


_API_URLS = {"brevo": "https://api.brevo.com/v3/smtp/email", "resend": "https://api.resend.com/emails"}
_NETWORK_HINT = "the network may block email; set EMAIL_API_KEY to send over HTTPS instead"


class EmailError(RuntimeError):
    """Delivery failed. The message is safe to show to an administrator."""


def _smtp_password() -> str:
    password = settings.smtp_password or ""
    # Google shows App Passwords in groups of four; copying them brings along (non-breaking) spaces.
    return "".join(password.split()) if "gmail" in (settings.smtp_host or "") else password


def _open_session(port: int) -> smtplib.SMTP:
    """Connect, encrypt and sign in."""
    host, timeout = settings.smtp_host or "", settings.smtp_timeout_seconds
    context = ssl.create_default_context()  # verifies the mail server's certificate
    server: smtplib.SMTP
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)
    else:
        server = smtplib.SMTP(host, port, timeout=timeout)
    try:
        server.ehlo()
        if port != 465 and settings.smtp_use_tls:
            server.starttls(context=context)
            server.ehlo()
        server.user, server.password = settings.smtp_username or "", _smtp_password()
        # One attempt only. ``login()`` tries every mechanism in turn, and a server that hangs up after the first
        # refusal then looks like a network failure instead of a wrong password.
        if "PLAIN" in server.esmtp_features.get("auth", "").upper().split():
            server.auth("PLAIN", server.auth_plain)
        else:
            server.login(server.user, server.password)
    except BaseException:
        server.close()
        raise
    return server


def _send_smtp_sync(to_email: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email or settings.smtp_username
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    # 587 and 465 are the two standard ports; many networks block just one of them.
    ports = [settings.smtp_port]
    if settings.smtp_use_tls and settings.smtp_port in (587, 465):
        ports.append(465 if settings.smtp_port == 587 else 587)
    failures = []
    for port in ports:
        try:
            server = _open_session(port)
        except smtplib.SMTPAuthenticationError:
            raise
        except OSError as exc:  # includes every smtplib error, timeouts and TLS failures
            failures.append(f"port {port}: {type(exc).__name__}")
            continue
        with server:
            server.send_message(msg)  # never retried on the other port, so nobody gets the email twice
        return
    raise EmailError(f"Could not sign in to the mail server ({', '.join(failures)}); {_NETWORK_HINT}")


async def _send_api(to_email: str, subject: str, body: str) -> None:
    sender = settings.smtp_from_email or settings.smtp_username
    if not sender:
        raise EmailError("Set SMTP_FROM_EMAIL to the sender address verified with the email service")
    provider, key = settings.email_api_provider, settings.email_api_key or ""
    if provider == "brevo":
        headers = {"api-key": key}
        payload = {"sender": {"email": sender, "name": "Meridian Learn"}, "to": [{"email": to_email}],
                   "subject": subject, "textContent": body}
    else:
        headers = {"Authorization": f"Bearer {key}"}
        payload = {"from": f"Meridian Learn <{sender}>", "to": [to_email], "subject": subject, "text": body}
    async with httpx.AsyncClient(timeout=settings.smtp_timeout_seconds) as http:
        response = await http.post(_API_URLS[provider], headers=headers, json=payload)
    if response.status_code in (401, 403):
        raise EmailError(f"{provider} refused the API key or the sender address (HTTP {response.status_code})")
    if not response.is_success:
        raise EmailError(f"{provider} did not accept the email (HTTP {response.status_code})")


async def send_invitation_email(
    *,
    to_email: str,
    role: str,
    invite_url: str,
    expires_in_days: int,
) -> tuple[bool, str | None]:
    """Attempt to deliver an invitation email.

    Returns ``(True, None)`` on success or ``(False, reason)`` if SMTP is
    disabled or delivery fails. Never raises to callers so invitation creation
    remains reliable.
    """
    subject = "You're invited to Meridian Learn"
    body = (
        f"Hello,\n\n"
        f"You have been invited to join Meridian Learn as a {role}.\n\n"
        f"Accept your invitation using the link below (valid for {expires_in_days} day(s)):\n"
        f"{invite_url}\n\n"
        f"If you did not expect this invitation, you can safely ignore this email.\n"
    )
    return await _deliver("Invitation", to_email, subject, body)


async def send_password_reset_email(*, to_email: str, reset_url: str, valid_hours: int) -> tuple[bool, str | None]:
    """Same contract as :func:`send_invitation_email`."""
    body = (
        f"Hello,\n\n"
        f"Set a new Meridian Learn password with the link below (valid for {valid_hours} hour(s), works once):\n"
        f"{reset_url}\n\n"
        f"If you did not ask for this, ignore this email; your password stays the same.\n"
    )
    return await _deliver("Password reset", to_email, "Reset your Meridian Learn password", body)


async def send_test_email(to_email: str) -> tuple[bool, str | None]:
    return await _deliver("Test", to_email, "Meridian Learn test email", "Email delivery works.\n")


async def _deliver(kind: str, to_email: str, subject: str, body: str) -> tuple[bool, str | None]:
    if not settings.email_api_key and not settings.smtp_configured:
        return False, "SMTP is not configured"
    try:
        if settings.email_api_key:
            await _send_api(to_email, subject, body)
        else:
            await asyncio.to_thread(_send_smtp_sync, to_email, subject, body)
        logger.info("%s email delivered", kind)
        return True, None
    except smtplib.SMTPAuthenticationError:
        logger.warning("%s email failed: SMTP authentication rejected", kind)
        return (
            False,
            "SMTP authentication failed (Gmail requires an App Password if 2FA is enabled)",
        )
    except EmailError as exc:
        logger.warning("%s email failed: %s", kind, exc)
        return False, str(exc)
    except Exception as exc:
        logger.warning("%s email failed (%s)", kind, type(exc).__name__)
        return False, f"Email delivery failed: {type(exc).__name__}"
