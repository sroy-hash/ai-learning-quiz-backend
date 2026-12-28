import smtplib
import ssl
import unittest
from unittest.mock import MagicMock, patch

from app.core.config import settings
from app.services import email_service


class TestEmailServiceSMTP(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._smtp_patches = [
            patch.object(settings, "SMTP_HOST", "smtp.gmail.com"),
            patch.object(settings, "SMTP_PORT", 587),
            patch.object(settings, "SMTP_USE_TLS", True),
            patch.object(settings, "SMTP_USERNAME", "sender@gmail.com"),
            patch.object(settings, "SMTP_PASSWORD", "test-secret-app-pw"),
            patch.object(settings, "SMTP_FROM_EMAIL", "sender@gmail.com"),
            patch.object(settings, "SMTP_TIMEOUT_SECONDS", 30),
        ]
        for p in self._smtp_patches:
            p.start()

    def tearDown(self):
        for p in self._smtp_patches:
            p.stop()

    def _build_mock_smtp(self):
        calls = []
        server = MagicMock()
        server.__enter__.return_value = server
        server.__exit__.return_value = False
        server.ehlo.side_effect = lambda: calls.append("ehlo")
        server.starttls.side_effect = lambda context=None: calls.append(("starttls", isinstance(context, ssl.SSLContext)))
        server.login.side_effect = lambda u, p: calls.append(("login", u))
        server.send_message.side_effect = lambda msg: calls.append(("send_message", msg["To"]))
        return server, calls

    async def test_successful_smtp_starttls_auth_and_delivery(self):
        server, calls = self._build_mock_smtp()
        with patch("app.services.email_service.smtplib.SMTP", return_value=server) as smtp_cls, \
             self.assertLogs("app.services.email_service", level="INFO") as log_ctx:
            result = await email_service.send_invitation_email(
                recipient_email="invitee@example.com",
                role="trainer",
                raw_token="secret-invite-token-123",
                organisation_name="Nisum",
            )

        self.assertTrue(result.sent)
        self.assertEqual(result.mode, "smtp")
        smtp_cls.assert_called_once_with("smtp.gmail.com", 587, timeout=30)
        self.assertEqual(
            calls,
            [
                "ehlo",
                ("starttls", True),
                "ehlo",
                ("login", "sender@gmail.com"),
                ("send_message", "invitee@example.com"),
            ],
        )
        combined_logs = "\n".join(log_ctx.output)
        self.assertIn("SMTP connection successful", combined_logs)
        self.assertIn("SMTP STARTTLS negotiation successful", combined_logs)
        self.assertIn("SMTP authentication attempted", combined_logs)
        self.assertIn("SMTP authentication successful", combined_logs)
        self.assertIn("SMTP email delivery successful", combined_logs)
        self.assertNotIn("test-secret-app-pw", combined_logs)
        self.assertNotIn("secret-invite-token-123", combined_logs)

    async def test_starttls_failure_skips_auth_and_send(self):
        server, calls = self._build_mock_smtp()
        server.starttls.side_effect = ssl.SSLError("TLS handshake failed")
        with patch("app.services.email_service.smtplib.SMTP", return_value=server), \
             self.assertLogs("app.services.email_service", level="ERROR") as log_ctx:
            result = await email_service.send_invitation_email(
                recipient_email="invitee@example.com",
                role="learner",
                raw_token="tok-1",
                organisation_name="Nisum",
            )

        self.assertFalse(result.sent)
        self.assertEqual(result.mode, "failed")
        self.assertEqual(calls, ["ehlo"])
        server.login.assert_not_called()
        server.send_message.assert_not_called()
        combined_logs = "\n".join(log_ctx.output)
        self.assertIn("SMTP STARTTLS negotiation failed", combined_logs)
        self.assertNotIn("test-secret-app-pw", combined_logs)

    async def test_authentication_failure_returns_failed_without_leaking_password(self):
        server, _calls = self._build_mock_smtp()
        server.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
        with patch("app.services.email_service.smtplib.SMTP", return_value=server), \
             self.assertLogs("app.services.email_service", level="ERROR") as log_ctx:
            result = await email_service.send_invitation_email(
                recipient_email="invitee@example.com",
                role="learner",
                raw_token="tok-2",
                organisation_name="Nisum",
            )

        self.assertFalse(result.sent)
        self.assertEqual(result.mode, "failed")
        server.send_message.assert_not_called()
        combined_logs = "\n".join(log_ctx.output)
        self.assertIn("SMTP authentication failed: credentials rejected", combined_logs)
        self.assertNotIn("test-secret-app-pw", combined_logs)
        self.assertNotIn("tok-2", combined_logs)

    async def test_smtp_server_disconnected_during_login(self):
        server, _calls = self._build_mock_smtp()
        server.login.side_effect = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        with patch("app.services.email_service.smtplib.SMTP", return_value=server), \
             self.assertLogs("app.services.email_service", level="ERROR") as log_ctx:
            result = await email_service.send_invitation_email(
                recipient_email="invitee@example.com",
                role="trainer",
                raw_token="tok-3",
                organisation_name="Nisum",
            )

        self.assertFalse(result.sent)
        self.assertEqual(result.mode, "failed")
        server.send_message.assert_not_called()
        combined_logs = "\n".join(log_ctx.output)
        self.assertIn("server disconnected unexpectedly", combined_logs)
        self.assertIn("SMTPServerDisconnected", combined_logs)
        self.assertNotIn("test-secret-app-pw", combined_logs)

    async def test_delivery_without_auth_credentials(self):
        server, calls = self._build_mock_smtp()
        with patch.object(settings, "SMTP_USERNAME", ""), \
             patch.object(settings, "SMTP_PASSWORD", ""), \
             patch("app.services.email_service.smtplib.SMTP", return_value=server):
            result = await email_service.send_invitation_email(
                recipient_email="invitee@example.com",
                role="learner",
                raw_token="tok-4",
                organisation_name="Nisum",
            )

        self.assertTrue(result.sent)
        self.assertEqual(result.mode, "smtp")
        server.login.assert_not_called()
        self.assertEqual(calls, ["ehlo", ("starttls", True), "ehlo", ("send_message", "invitee@example.com")])


if __name__ == "__main__":
    unittest.main()
