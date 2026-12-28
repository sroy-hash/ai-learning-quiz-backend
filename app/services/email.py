"""Optional SMTP email helper for user invitations.

Uses Python's standard-library ``smtplib`` executed in a worker thread so it
never blocks FastAPI's event loop. Passwords and tokens are never logged.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def _send_smtp_sync(to_email: str, subject: str, body: str) -> None:
    if not settings.smtp_configured:
        raise RuntimeError("SMTP is not configured.")
    assert settings.smtp_host is not None
    assert settings.smtp_username is not None
    assert settings.smtp_password is not None

    from_addr = settings.smtp_from_email or settings.smtp_username
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.ehlo()
        if settings.smtp_use_tls:
            server.starttls()
            server.ehlo()
        server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(msg)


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
    if not settings.smtp_configured:
        return False, "SMTP is not configured"

    subject = "You're invited to Meridian Learn"
    body = (
        f"Hello,\n\n"
        f"You have been invited to join Meridian Learn as a {role}.\n\n"
        f"Accept your invitation using the link below (valid for {expires_in_days} day(s)):\n"
        f"{invite_url}\n\n"
        f"If you did not expect this invitation, you can safely ignore this email.\n"
    )
    try:
        await asyncio.to_thread(_send_smtp_sync, to_email, subject, body)
        logger.info("Invitation email delivered (role=%s)", role)
        return True, None
    except smtplib.SMTPAuthenticationError:
        logger.warning("Invitation email failed: SMTP authentication rejected")
        return (
            False,
            "SMTP authentication failed (Gmail requires an App Password if 2FA is enabled)",
        )
    except Exception as exc:
        logger.warning("Invitation email failed (%s)", type(exc).__name__)
        return False, f"Email delivery failed: {type(exc).__name__}"
