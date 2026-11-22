"""The mail adapters and their settings."""

import logging
import smtplib
from email.message import EmailMessage

import pytest

from app.core.mail import LogMailer, SmtpMailer, build_mailer
from app.core.settings import Settings


def _settings(**mail: str) -> Settings:
    return Settings(
        core_database_url="postgresql+asyncpg://x",
        redis_url="redis://x",
        allowed_origin="http://localhost:5173",
        **mail,
    )


def test_build_mailer_given_no_smtp_host_returns_log_mailer() -> None:
    assert isinstance(build_mailer(_settings()), LogMailer)


def test_build_mailer_given_smtp_host_returns_smtp_mailer() -> None:
    settings = _settings(smtp_host="smtp.example.com", mail_from="tailor@example.com")

    assert isinstance(build_mailer(settings), SmtpMailer)


def test_log_mailer_writes_the_message_to_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        LogMailer().send("a@fit.io", "Your code", "Code: 123456")

    assert "123456" in caplog.text
    assert "a@fit.io" in caplog.text


def test_smtp_mailer_given_credentials_starts_tls_logs_in_and_sends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, object]] = []

    class FakeSmtp:
        def __init__(self, host: str, port: int, timeout: float) -> None:
            calls.append(("connect", (host, port)))

        def __enter__(self) -> "FakeSmtp":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def starttls(self) -> None:
            calls.append(("starttls", None))

        def login(self, user: str, password: str) -> None:
            calls.append(("login", user))

        def send_message(self, message: EmailMessage) -> None:
            calls.append(("send", (message["To"], message["From"], message["Subject"])))

    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    mailer = SmtpMailer("smtp.example.com", 587, "user", "secret", "tailor@example.com")

    mailer.send("a@fit.io", "Your code", "Code: 123456")

    assert [name for name, _ in calls] == ["connect", "starttls", "login", "send"]
    assert calls[-1][1] == ("a@fit.io", "tailor@example.com", "Your code")


def test_settings_repr_hides_the_smtp_password() -> None:
    settings = _settings(smtp_host="h", smtp_password="topsecret")

    assert "topsecret" not in repr(settings)
