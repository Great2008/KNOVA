import os
import unittest
from unittest.mock import patch
from unittest.mock import patch

os.environ.setdefault("SUPABASE_URL", "https://knova-test.supabase.co")
os.environ.setdefault("DATABASE_URL", "postgresql://knova:test@localhost/knova_test")
os.environ.setdefault("IDENTITY_SUPABASE_URL", "https://sage-test.supabase.co")

from auth import allowed_issuers, initial_role


class SharedIdentityTests(unittest.TestCase):
    def test_only_local_and_configured_central_issuers_are_allowed(self):
        with patch("auth.CENTRAL_ISSUER", "https://sage-test.supabase.co/auth/v1"):
            self.assertEqual(
                allowed_issuers(),
                {
                    "https://knova-test.supabase.co/auth/v1",
                    "https://sage-test.supabase.co/auth/v1",
                },
            )

    def test_unknown_issuer_is_not_trusted(self):
        self.assertNotIn("https://attacker.example/auth/v1", allowed_issuers())

    def test_new_profile_role_is_restricted_to_student_or_guardian(self):
        self.assertEqual(initial_role({"account_type": "guardian"}), "guardian")
        self.assertEqual(initial_role({"account_type": "student"}), "student")
        self.assertEqual(initial_role({"account_type": "admin"}), "student")
        self.assertEqual(initial_role({"role": "admin"}), "student")
        self.assertEqual(initial_role({}), "student")


if __name__ == "__main__":
    unittest.main()
