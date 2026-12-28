import unittest
from datetime import date

from guardian import age_on


class GuardianAgeTests(unittest.TestCase):
    def test_under_eighteen_is_minor(self):
        self.assertEqual(age_on(date(2009, 12, 29), date(2026, 12, 28)), 16)

    def test_turning_eighteen_today_is_adult(self):
        self.assertEqual(age_on(date(2008, 12, 28), date(2026, 12, 28)), 18)

    def test_birthday_not_yet_reached(self):
        self.assertEqual(age_on(date(2008, 12, 29), date(2026, 12, 28)), 17)


if __name__ == "__main__":
    unittest.main()
