import asyncio
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import settings


logger = logging.getLogger(__name__)


@dataclass
class EmailDeliveryResult:
    sent: bool
    mode: str  # "smtp", "dev_log", or "failed"
    message: str


def _send_smtp_sync(recipient: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = recipient
    msg.set_content(body)

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(msg)


async def send_invitation_email(
    recipient_email: str,
    role: str,
    raw_token: str,
    organisation_name: str,
) -> EmailDeliveryResult:
    """
    Send an invitation email via SMTP when configured; otherwise use a safe
    development fallback that clearly reports email_sent=False.
    Never logs raw tokens in production.
    """
    base_url = settings.FRONTEND_URL.rstrip("/")
    accept_url = f"{base_url}/accept-invite?token={raw_token}"

    subject = f"You are invited to join {organisation_name} on AI Learning & Quiz Platform"
    body = (
        f"Hello,\n\n"
        f"You have been invited to join {organisation_name} as a '{role}' on the "
        f"AI Learning & Quiz Platform.\n\n"
        f"Accept your invitation using the link below:\n{accept_url}\n\n"
        f"This invitation expires in {settings.INVITATION_EXPIRE_DAYS} days.\n"
        f"If you were not expecting this invitation, you can safely ignore this email.\n"
    )

    smtp_configured = bool(settings.SMTP_HOST.strip() and settings.SMTP_FROM_EMAIL.strip())
    if not smtp_configured:
        if settings.ENVIRONMENT.lower() in ("dev", "development", "local", "test"):
            logger.info(
                "[DEV EMAIL FALLBACK] Invitation created for %s (role=%s, org=%s). Accept URL: %s",
                recipient_email,
                role,
                organisation_name,
                accept_url,
            )
            return EmailDeliveryResult(
                sent=False,
                mode="dev_log",
                message="SMTP is not configured. Invitation created and logged safely for development.",
            )

        logger.warning(
            "Invitation created for %s (role=%s, org=%s), but SMTP is not configured in %s environment.",
            recipient_email,
            role,
            organisation_name,
            settings.ENVIRONMENT,
        )
        return EmailDeliveryResult(
            sent=False,
            mode="not_configured",
            message="Invitation created, but email delivery is not configured.",
        )

    try:
        await asyncio.to_thread(_send_smtp_sync, recipient_email, subject, body)
        logger.info(
            "Invitation email sent via SMTP to %s (role=%s, org=%s).",
            recipient_email,
            role,
            organisation_name,
        )
        return EmailDeliveryResult(
            sent=True,
            mode="smtp",
            message="Invitation email sent successfully.",
        )
    except Exception:
        # Never log raw_token or SMTP credentials on failure
        logger.exception("Failed to deliver invitation email to %s via SMTP.", recipient_email)
        return EmailDeliveryResult(
            sent=False,
            mode="failed",
            message="Invitation created, but email delivery failed.",
        )
