"""The import is once a month (2026-12-19, the maintainer): the app opens on the panel from the
import day (profile.json importDay) until an import has run, and mid-month on the dashboard; the
files the user put in inbox/ are the exception. panel.cycle_start, import_due and import_waits.
"""
import datetime
import os
import sys
import unittest

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402

D = datetime.date


class CycleStart(unittest.TestCase):

    def test_the_day_come_is_this_month_s(self):
        self.assertEqual(panel.cycle_start(20, D(2026, 12, 20)), D(2026, 12, 20))
        self.assertEqual(panel.cycle_start(20, D(2026, 12, 31)), D(2026, 12, 20))

    def test_before_the_day_it_is_last_month_s(self):
        self.assertEqual(panel.cycle_start(20, D(2026, 12, 19)), D(2026, 11, 20))
        self.assertEqual(panel.cycle_start(5, D(2027, 1, 4)), D(2026, 12, 5))

    def test_a_day_the_profile_does_not_hold_is_the_first(self):
        for day in (None, "", "x", 0):
            self.assertEqual(panel.cycle_start(day, D(2026, 12, 19)), D(2026, 12, 1), repr(day))
        self.assertEqual(panel.cycle_start(31, D(2026, 2, 28)), D(2026, 2, 28))      # held to 28


class Due(unittest.TestCase):

    def setUp(self):
        self.days = []
        real = panel.import_days
        panel.import_days = lambda root: self.days
        self.addCleanup(setattr, panel, "import_days", real)

    def due(self, today, day=20):
        return panel.import_due("/nowhere", {"today": today, "importDay": day})

    def test_from_the_import_day_until_an_import(self):
        self.days = ["2026-11-21"]
        self.assertFalse(self.due("2026-12-19"))         # mid-month: November's import was done
        self.assertTrue(self.due("2026-12-20"))          # the day has come
        self.days.append("2026-12-22")
        self.assertFalse(self.due("2026-12-23"))         # imported: done until January 20
        self.assertFalse(self.due("2027-01-19"))
        self.assertTrue(self.due("2027-01-20"))

    def test_an_import_before_the_day_is_last_month_s(self):
        self.days = ["2026-12-18"]
        self.assertTrue(self.due("2026-12-20"))

    def test_never_imported_is_due(self):
        self.assertTrue(self.due("2026-12-19"))


class Waits(unittest.TestCase):

    def check(self, cur, due):
        real = (panel.current_step, panel.import_due)
        panel.current_step = lambda st, q: cur
        panel.import_due = lambda root, st: due
        try:
            return panel.import_waits("/nowhere", {}, {})
        finally:
            panel.current_step, panel.import_due = real

    def test_files_to_import_wait_whatever_the_day(self):
        self.assertTrue(self.check(3, False))

    def test_the_rest_waits_for_the_import_day(self):
        for cur in (1, 2, 4):
            self.assertFalse(self.check(cur, False), cur)
            self.assertTrue(self.check(cur, True), cur)

    def test_nothing_to_do_opens_nothing_even_when_due(self):
        self.assertFalse(self.check(5, True))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(__import__("shutil").which("node"), "needs node to run the page's function")
class ThePageSaysTheSame(unittest.TestCase):
    """The dashboard's header says the import is due by the app's own rule, so the header and the
    sidebar's dot never say opposite things (2026-12-22, testing 329ba79: the dot said due, the
    header "next import Nov 1"). The page's importDue() is run in node over a grid of days and
    import days and held to panel.import_due."""

    def test_the_page_s_import_due_is_the_app_s(self):
        import json
        import re
        import subprocess
        page = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"),
                    encoding="utf-8").read()
        fn = re.search(r"function importDue\(\)\{.*?\n\}", page, re.S).group(0)
        self.assertIn("importDue() ? T(\"shell.import_due\")", page)
        cases = []
        for days in ([], ["2026-11-21"], ["2026-12-18"], ["2026-12-22"], ["2026-09-06"]):
            for day in (1, 5, 20, 28, 31):
                for today in ("2026-12-01", "2026-12-04", "2026-12-19", "2026-12-20", "2026-12-23",
                              "2027-01-04", "2026-10-08"):
                    cases.append({"days": days, "day": day, "today": today})
        js = (fn + "\nlet TODAY, IMPORT_DAY, IMPORTS;\nconst out = " + json.dumps(cases)
              + ".map(c => { TODAY = c.today; IMPORT_DAY = c.day; IMPORTS = c.days.map(d => ({date: d})); return importDue(); });\n"
              "console.log(JSON.stringify(out));")
        got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, encoding="utf-8", check=True).stdout)
        real = panel.import_days
        self.addCleanup(setattr, panel, "import_days", real)
        for c, g in zip(cases, got):
            panel.import_days = lambda root, d=c["days"]: d
            self.assertEqual(g, panel.import_due("/nowhere", {"today": c["today"], "importDay": c["day"]}), c)
