"""When a month's statement is owed: GRACE_DAYS after its closing day, never on the closing day
itself, when the bank has not issued it yet (2026-12-19, the maintainer: 「按 3 天修」, #245: a
card closing on the 19th was "missing December" on December 19)."""
import datetime as dt
import os
import sys
import unittest

import _paths

sys.path.insert(0, os.path.join(_paths.SKILLS, "fetch-statements", "scripts"))
import fetch  # noqa: E402

D = dt.date


class OwedThrough(unittest.TestCase):
    def test_not_on_the_closing_day_nor_the_two_after(self):
        for today in (D(2026, 12, 19), D(2026, 12, 20), D(2026, 12, 21)):
            self.assertEqual(fetch.owed_through(19, today), (2026, 11), today)

    def test_owed_from_three_days_after(self):
        self.assertEqual(fetch.GRACE_DAYS, 3)
        self.assertEqual(fetch.owed_through(19, D(2026, 12, 22)), (2026, 12))

    def test_into_the_next_month(self):
        # closing on the 30th: December's is owed from January 2, and not before
        self.assertEqual(fetch.owed_through(30, D(2027, 1, 1)), (2026, 11))
        self.assertEqual(fetch.owed_through(30, D(2027, 1, 2)), (2026, 12))

    def test_a_day_the_month_does_not_have_is_its_last(self):
        # closing on the 31st: February's closes on the 28th, owed from March 3
        self.assertEqual(fetch.owed_through(31, D(2027, 3, 2)), (2027, 1))
        self.assertEqual(fetch.owed_through(31, D(2027, 3, 3)), (2027, 2))

    def test_early_in_the_month(self):
        self.assertEqual(fetch.owed_through(1, D(2026, 12, 3)), (2026, 11))
        self.assertEqual(fetch.owed_through(1, D(2026, 12, 4)), (2026, 12))


if __name__ == "__main__":
    unittest.main()
