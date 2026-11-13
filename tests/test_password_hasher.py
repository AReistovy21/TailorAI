import io
import logging
import unittest

from server.password_hasher import hash_password, verify_password

PASSWORD = "Corr3ct-Horse-Battery-Staple!"


class PasswordHasherTest(unittest.TestCase):
    def test_hash_uses_scrypt_and_never_contains_the_plaintext(self):
        hashed = hash_password(PASSWORD)
        self.assertTrue(hashed.startswith("scrypt:"))
        self.assertNotIn(PASSWORD, hashed)

    def test_hashes_are_salted(self):
        self.assertNotEqual(hash_password(PASSWORD), hash_password(PASSWORD))

    def test_correct_password_verifies(self):
        self.assertTrue(verify_password(hash_password(PASSWORD), PASSWORD))

    def test_wrong_password_fails(self):
        hashed = hash_password(PASSWORD)
        for wrong in ["", "corr3ct-horse-battery-staple!", PASSWORD + " ", hashed]:
            self.assertFalse(verify_password(hashed, wrong))

    def test_missing_or_non_scrypt_hash_fails(self):
        self.assertFalse(verify_password(None, PASSWORD))
        self.assertFalse(verify_password("", PASSWORD))
        self.assertFalse(verify_password(PASSWORD, PASSWORD))  # plaintext stored by mistake
        self.assertFalse(verify_password("pbkdf2:sha256:1$salt$deadbeef", PASSWORD))

    def test_empty_password_is_rejected(self):
        with self.assertRaises(ValueError):
            hash_password("")

    def test_plaintext_never_reaches_the_logs(self):
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        root = logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        try:
            hashed = hash_password(PASSWORD)
            verify_password(hashed, PASSWORD)
            verify_password(hashed, "wrong")
            with self.assertRaises(ValueError) as ctx:
                hash_password("")
        finally:
            root.removeHandler(handler)
            root.setLevel(old_level)
        self.assertNotIn(PASSWORD, stream.getvalue())
        self.assertNotIn(PASSWORD, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
