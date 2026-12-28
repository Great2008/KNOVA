import os
import unittest

os.environ.setdefault("SUPABASE_URL", "https://knova-test.supabase.co")
os.environ.setdefault("DATABASE_URL", "postgresql://knova:test@localhost/knova_test")

from integration import signature_for, signature_is_valid


class CrossPlatformEmailSignatureTests(unittest.TestCase):
    def test_valid_signature_is_accepted(self):
        body = b'{"email":"student@example.com"}'
        timestamp = "1760000000"
        signature = signature_for("x" * 40, timestamp, "email.active", body)
        self.assertTrue(signature_is_valid("x" * 40, "email.active", timestamp, signature, body, now=1760000000))

    def test_modified_body_is_rejected(self):
        body = b'{"email":"student@example.com"}'
        timestamp = "1760000000"
        signature = signature_for("x" * 40, timestamp, "email.active", body)
        self.assertFalse(signature_is_valid("x" * 40, "email.active", timestamp, signature, body + b" ", now=1760000000))

    def test_signature_cannot_be_reused_for_another_action(self):
        body = b'{"email":"student@example.com"}'
        timestamp = "1760000000"
        signature = signature_for("x" * 40, timestamp, "email.active", body)
        self.assertFalse(signature_is_valid("x" * 40, "email.other", timestamp, signature, body, now=1760000000))

    def test_stale_signature_is_rejected(self):
        body = b'{"email":"student@example.com"}'
        timestamp = "1760000000"
        signature = signature_for("x" * 40, timestamp, "email.active", body)
        self.assertFalse(signature_is_valid("x" * 40, "email.active", timestamp, signature, body, now=1760001000))

    def test_malformed_timestamp_is_rejected(self):
        self.assertFalse(signature_is_valid("x" * 40, "email.active", "bad", "00", b"{}", now=1760000000))


if __name__ == "__main__":
    unittest.main()
