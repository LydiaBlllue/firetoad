"""streak.py — months in a row with an import, as the import page counts them at the end of one."""
import tempfile
import unittest
from unittest import mock

import _month
import _paths  # noqa: F401
import os, sys
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import streak
import panel


class Months(unittest.TestCase):
    def test_three_months_running(self):
        self.assertEqual(streak.months(["2026-07-21", "2026-08-21", "2026-09-22"]), 3)

    def test_a_month_without_an_import_ends_the_run(self):
        # June, then nothing in July: the run that ends in September starts in August
        self.assertEqual(streak.months(["2026-06-06", "2026-08-06", "2026-09-06"]), 2)

    def test_the_day_inside_the_month_does_not_matter(self):
        # the 2nd and the 30th are 58 days apart and still two months in a row: late is not lost
        self.assertEqual(streak.months(["2026-08-02", "2026-09-30"]), 2)

    def test_two_imports_in_one_month_are_one_month(self):
        self.assertEqual(streak.months(["2026-09-03", "2026-09-21"]), 1)

    def test_the_run_crosses_the_new_year(self):
        self.assertEqual(streak.months(["2026-11-20", "2026-12-20", "2027-01-20"]), 3)

    def test_it_ends_at_the_newest_import_whatever_the_order(self):
        self.assertEqual(streak.months(["2026-09-06", "2026-08-06", "2026-03-01"]), 2)

    def test_nothing_imported_is_no_run(self):
        self.assertEqual(streak.months([]), 0)
        self.assertEqual(streak.months(["", None, "not a day"]), 0)


if __name__ == "__main__":
    unittest.main()


class TheEnd(unittest.TestCase):
    """The end of an import with nothing left carries the toad the page sizes and hops (class
    "toad"): the logo's drawing is defined once in panel.py, for the setup rail too, and has no
    class of its own."""

    def said(self, days):
        job = {"verb": "import", "write": True, "done": True, "result": {"filed": 2, "entries": 15}}
        with mock.patch.object(panel, "import_days", return_value=days), tempfile.TemporaryDirectory() as root:
            return _month.month(root, "en", job=job, done=True)

    def test_the_toad_in_the_heading_has_its_class(self):
        h = self.said(["2026-11-05", "2026-12-06"])
        self.assertEqual(h.count('<svg class="toad" '), 1)
        self.assertIn("2 files imported", h)
        self.assertIn("2 months in a row", h)

    def test_a_run_of_one_says_nothing(self):
        self.assertNotIn("in a row", self.said(["2026-12-06"]))
