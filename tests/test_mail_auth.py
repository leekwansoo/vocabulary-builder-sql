import importlib
import os
import unittest
from unittest.mock import patch

import utils.mail_handler as mail_handler


class MailAuthTests(unittest.TestCase):
    def test_documented_smtp_pass_is_used_for_login(self):
        try:
            with patch.dict(os.environ, {
                "SMTP_SERVER": "smtp.gmail.com",
                "SMTP_USER": "sender@example.com",
                "SMTP_PASS": "example-app-password",
            }, clear=True), patch("dotenv.load_dotenv"):
                importlib.reload(mail_handler)
                with patch.object(mail_handler.smtplib, "SMTP") as smtp:
                    mail_handler.send_email(
                        mail_handler.smtp_server, mail_handler.smtp_port,
                        mail_handler.smtp_user, mail_handler.smtp_pass,
                        "sender@example.com", ["recipient@example.com"],
                        "subject", "plain", "html",
                    )
                smtp.return_value.__enter__.return_value.login.assert_called_once_with(
                    "sender@example.com", "example-app-password"
                )
        finally:
            importlib.reload(mail_handler)

    def test_missing_credentials_fail_before_connecting(self):
        with patch.object(mail_handler.smtplib, "SMTP") as smtp:
            for server, user, password in (
                ("smtp.gmail.com", "sender@example.com", None),
                ("smtp.gmail.com", None, None),
                ("smtp.example.com", None, "password"),
            ):
                with self.subTest(server=server, user=user, password=bool(password)):
                    with self.assertRaisesRegex(ValueError, "SMTP authentication requires"):
                        mail_handler.send_email(
                            server, 587, user, password, "sender@example.com",
                            ["recipient@example.com"], "subject", "plain", "html",
                        )
            smtp.assert_not_called()

    def test_anonymous_non_gmail_server_remains_supported(self):
        with patch.object(mail_handler.smtplib, "SMTP") as smtp:
            mail_handler.send_email(
                "smtp.example.com", 587, None, None, "sender@example.com",
                ["recipient@example.com"], "subject", "plain", "html",
            )
        connection = smtp.return_value.__enter__.return_value
        connection.login.assert_not_called()
        connection.send_message.assert_called_once()


class MailFailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_send_failure_logs_traceback(self):
        words = [{"word": "example", "mailed_date": "2026-12-22"}]
        with patch.object(mail_handler, "get_today_iso_date", return_value="2026-12-22"), \
             patch.object(mail_handler, "smtp_server", "smtp.gmail.com"), \
             patch.object(mail_handler, "send_email", side_effect=mail_handler.smtplib.SMTPServerDisconnected("Connection unexpectedly closed")), \
             self.assertLogs("utils.mail_handler", level="ERROR") as logs:
            result = await mail_handler.mail_trigger(words=words, to_addr=["recipient@example.com"])

        self.assertEqual(result["status"], "failed_to_send_email")
        self.assertIn("SMTPServerDisconnected: Connection unexpectedly closed", logs.output[0])


if __name__ == "__main__":
    unittest.main()
