"""Outgoing email behind a small adapter: SMTP in production, the log in development."""

import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core.settings import Settings

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 10.0


class Mailer(Protocol):
    """Send one plain-text email; raises OSError when it cannot be delivered."""

    def send(self, to: str, subject: str, body: str) -> None: ...


class LogMailer:
    """Development fallback: writes the email to the log instead of sending it."""

    def send(self, to: str, subject: str, body: str) -> None:
        logger.info(
            "Email not sent (no SMTP configured). To: %s | %s | %s", to, subject, body
        )


class SmtpMailer:
    """Send through an SMTP server with STARTTLS."""

    # shortcut: STARTTLS only (587), no implicit TLS (465); add if a provider needs it.
    def __init__(
        self, host: str, port: int, user: str | None, password: str | None, sender: str
    ) -> None:
        self._host = host
        self._port = port
        self._user = user
        self._password = password
        self._sender = sender

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=SMTP_TIMEOUT_SECONDS) as smtp:
            smtp.starttls()
            if self._user and self._password:
                smtp.login(self._user, self._password)
            smtp.send_message(message)


def build_mailer(settings: Settings) -> Mailer:
    """The SMTP mailer when SMTP_HOST is set, otherwise the log mailer."""
    if not settings.smtp_host:
        return LogMailer()
    sender = settings.mail_from or settings.smtp_user
    if not sender:
        raise RuntimeError("Set MAIL_FROM (or SMTP_USER) when SMTP_HOST is set")
    return SmtpMailer(
        settings.smtp_host,
        settings.smtp_port,
        settings.smtp_user,
        settings.smtp_password,
        sender,
    )
