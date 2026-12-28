import asyncio
import logging
import smtplib
import ssl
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
    host = settings.SMTP_HOST.strip()
    port = settings.SMTP_PORT
    username = settings.SMTP_USERNAME.strip()
    password = settings.SMTP_PASSWORD
    from_email = settings.SMTP_FROM_EMAIL.strip()
    timeout = settings.SMTP_TIMEOUT_SECONDS

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = recipient
    msg.set_content(body)

    with smtplib.SMTP(host, port, timeout=timeout) as server:
        logger.info("SMTP connection successful (host=%s, port=%s, timeout=%ss).", host, port, timeout)

        server.ehlo()

        if settings.SMTP_USE_TLS:
            try:
                ssl_context = ssl.create_default_context()
                server.starttls(context=ssl_context)
                server.ehlo()
                logger.info("SMTP STARTTLS negotiation successful (host=%s, port=%s).", host, port)
            except Exception:
                logger.error("SMTP STARTTLS negotiation failed (host=%s, port=%s).", host, port)
                raise

        if username and password:
            logger.info("SMTP authentication attempted (host=%s, port=%s).", host, port)
            try:
                server.login(username, password)
                logger.info("SMTP authentication successful (host=%s, port=%s).", host, port)
            except smtplib.SMTPAuthenticationError:
                logger.error("SMTP authentication failed: credentials rejected (host=%s, port=%s).", host, port)
                raise
            except smtplib.SMTPServerDisconnected:
                logger.error(
                    "SMTP authentication failed: server disconnected unexpectedly (host=%s, port=%s).",
                    host,
                    port,
                )
                raise
            except smtplib.SMTPException:
                logger.error("SMTP authentication failed with SMTP error (host=%s, port=%s).", host, port)
                raise
        elif username or password:
            logger.warning(
                "SMTP authentication skipped because only one of SMTP_USERNAME/SMTP_PASSWORD is set (host=%s).",
                host,
            )

        server.send_message(msg)
        logger.info("SMTP email delivery successful (host=%s, port=%s).", host, port)


async def send_invitation_email(
    recipient_email: str,
    role: str,
    raw_token: str,
    organisation_name: str,
) -> EmailDeliveryResult:
    """
    Send an invitation email via SMTP when configured; otherwise use a safe
    development fallback that clearly reports email_sent=False.
    Never logs raw tokens or SMTP credentials.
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
            "Invitation email delivered via SMTP to %s (role=%s, org=%s).",
            recipient_email,
            role,
            organisation_name,
        )
        return EmailDeliveryResult(
            sent=True,
            mode="smtp",
            message="Invitation email sent successfully.",
        )
    except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected, smtplib.SMTPException, ssl.SSLError, OSError) as error:
        # Never log raw_token or SMTP credentials on failure
        logger.error(
            "SMTP email delivery failed for %s (%s).",
            recipient_email,
            type(error).__name__,
        )
        return EmailDeliveryResult(
            sent=False,
            mode="failed",
            message="Invitation created, but email delivery failed.",
        )
    except Exception:
        # Never log raw_token or SMTP credentials on failure
        logger.exception("Failed to deliver invitation email to %s via SMTP.", recipient_email)
        return EmailDeliveryResult(
            sent=False,
            mode="failed",
            message="Invitation created, but email delivery failed.",
        )
