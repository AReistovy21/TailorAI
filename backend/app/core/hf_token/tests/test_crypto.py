"""The cipher keeps the token unreadable without the key."""

from cryptography.fernet import Fernet

from app.core.hf_token.crypto import TokenCipher


def test_decrypt_given_same_key_returns_the_token() -> None:
    cipher = TokenCipher(Fernet.generate_key().decode())

    assert cipher.decrypt(cipher.encrypt("hf_abc")) == "hf_abc"


def test_decrypt_given_another_key_returns_none() -> None:
    ciphertext = TokenCipher(Fernet.generate_key().decode()).encrypt("hf_abc")

    assert TokenCipher(Fernet.generate_key().decode()).decrypt(ciphertext) is None
