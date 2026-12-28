import os
import unittest
from uuid import uuid4

os.environ.setdefault("SUPABASE_URL", "https://knova-test.supabase.co")
os.environ.setdefault("DATABASE_URL", "postgresql://knova:test@localhost/knova_test")

from school import Join  # noqa: E402


class SchoolJoinValidationTests(unittest.TestCase):
    def test_join_requires_school_code_class_and_consent(self):
        body = Join(school_code="TESTJN23", class_id=uuid4(), agree=True)
        self.assertEqual(body.school_code, "TESTJN23")
        self.assertTrue(body.agree)

    def test_join_requires_a_class(self):
        with self.assertRaises(ValueError):
            Join(school_code="TESTJN23", agree=True)

    def test_join_rejects_admission_number_field(self):
        with self.assertRaises(ValueError):
            Join(school_code="TESTJN23", class_id=uuid4(), admission_number="RC/001", agree=True)


if __name__ == "__main__":
    unittest.main()
