import logging

import pytest

from app.core.security import hash_password, verify_password

PASSWORD = "correct horse battery staple"


def test_hash_password_given_password_returns_argon2_hash() -> None:
    assert hash_password(PASSWORD).startswith("$argon2id$")


def test_verify_password_given_correct_password_returns_true() -> None:
    assert verify_password(PASSWORD, hash_password(PASSWORD)) is True


def test_verify_password_given_wrong_password_returns_false() -> None:
    assert verify_password("wrong password", hash_password(PASSWORD)) is False


def test_hash_password_given_same_password_twice_returns_different_hashes() -> None:
    assert hash_password(PASSWORD) != hash_password(PASSWORD)


def test_hash_password_given_password_does_not_contain_plaintext() -> None:
    assert PASSWORD not in hash_password(PASSWORD)


@pytest.mark.parametrize(
    "stored_hash", ["", "not-a-hash", "$argon2id$v=19$m=1,t=1,p=1$broken"]
)
def test_verify_password_given_empty_or_malformed_hash_returns_false(
    stored_hash: str,
) -> None:
    assert verify_password(PASSWORD, stored_hash) is False


def test_hash_and_verify_given_success_and_failure_never_log_plaintext(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        stored_hash = hash_password(PASSWORD)
        verify_password(PASSWORD, stored_hash)
        verify_password("wrong password", stored_hash)
        verify_password(PASSWORD, "not-a-hash")
    assert PASSWORD not in caplog.text
