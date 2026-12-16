"""skip_month.py — leave a month out of a usual month, or count it again (FINANCE.md §3a).

Run against a copy of the demo's data: what it writes (one entry in plan.json `skipMonths`, the
day beside it in `changed`), what an undo takes away, what it refuses, and that the usual month
then moves. The rebuild and the checks after a write are other scripts' and are not run here.
"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  puts the scripts on the path
import check_data
import clock
import layout
import rebuild
import skip_month as K
import usual


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-skip-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        self.today = clock.clock(self.tmp)[0].isoformat()
        self.before = self.plan()

    def plan(self):
        return json.load(open(layout.path(self.tmp, "plan.json"), encoding="utf-8"))

    def write(self, month, **kw):
        with _paths.after_write(), \
                mock.patch.object(K.jlock, "held_by_other", return_value=None):
            return K.run(self.tmp, month, write=True, **kw)

    def counted(self):
        """The months the usual month as of today is the average of, and that average."""
        out = rebuild.derive(rebuild.load(self.tmp))
        rows = out["USUAL"]["base"]["rows"]
        return [r["m"] for r in rows], out["USUAL"]["month"][self.today[:7]]["v"]


class Writes(Demo):
    def test_a_month_left_out_is_one_entry_with_the_pages_reason_and_its_day(self):
        months, _ = self.counted()
        m = months[-1]
        r = self.write(m)
        self.assertEqual((r["rc"], r["written"], r["skipped"]), (0, True, True))
        p = self.plan()
        self.assertEqual(p["skipMonths"][m], {"t": "usual.skip_user"})
        self.assertEqual(p["changed"]["skipMonths"], self.today)
        # nothing else in the map moved: the reason the user gave in words is kept as given
        for k, v in self.before.get("skipMonths", {}).items():
            self.assertEqual(p["skipMonths"][k], v)

    def test_leaving_a_month_out_moves_the_usual_month(self):
        months, avg = self.counted()
        self.write(months[-1])
        after, avg2 = self.counted()
        self.assertNotIn(months[-1], after)
        self.assertNotAlmostEqual(avg, avg2, places=2)

    def test_counting_it_again_puts_the_file_back(self):
        months, avg = self.counted()
        self.write(months[-1])
        r = self.write(months[-1], undo=True)
        self.assertEqual((r["rc"], r["written"], r["skipped"]), (0, True, False))
        p = self.plan()
        p.pop("changed")
        before = dict(self.before)
        before.pop("changed", None)
        self.assertEqual(p, before)
        self.assertEqual(self.counted(), (months, avg))

    def test_without_write_nothing_is_written(self):
        months, _ = self.counted()
        r = K.run(self.tmp, months[-1])
        self.assertEqual((r["rc"], r["written"]), (0, False))
        self.assertEqual(self.plan(), self.before)

    def test_the_month_left_out_passes_the_checks(self):
        months, _ = self.counted()
        self.write(months[-1])
        self.assertEqual([f for f in check_data.check(self.tmp) if f[1] in ("D31", "D35")], [])

    def test_a_month_typed_by_hand_as_none_is_found(self):
        p = self.plan()
        p["skipMonths"]["2026-6"] = "away"
        json.dump(p, open(layout.path(self.tmp, "plan.json"), "w", encoding="utf-8"))
        self.assertEqual([f[1] for f in check_data.check(self.tmp) if f[0] == "ERROR" and f[1] == "D35"], ["D35"])


class Refuses(Demo):
    def refused(self, month, **kw):
        r = self.write(month, **kw)
        self.assertEqual((r["rc"], r["written"]), (1, False), r["lines"])
        self.assertEqual(self.plan(), self.before)
        return " ".join(r["lines"])

    def test_a_month_written_any_other_way(self):
        for bad in ("2026-6", "June", "2026-13", "", "2026-06-01"):
            self.assertIn("not a month", self.refused(bad))

    def test_a_month_not_over_yet(self):
        self.assertIn("not over yet", self.refused(self.today[:7]))

    def test_a_month_already_left_out(self):
        # the demo leaves no month out (it starts on 2026-01-01), so one is left out first
        months, _ = self.counted()
        self.assertEqual(self.write(months[0])["rc"], 0)
        self.before = self.plan()
        self.assertIn("already left out", self.refused(months[0]))

    def test_counting_again_a_month_the_tool_leaves_out_by_itself(self):
        # a month rebuild leaves out (a gap, a first part-month) is not in plan.json at all
        months, _ = self.counted()
        self.assertIn("not a month you left out", self.refused(months[-1], undo=True))


class Checks(unittest.TestCase):
    def test_why_not(self):
        self.assertIsNone(K.why_not("2026-05", {}, "2026-12-11", False))
        self.assertIsNotNone(K.why_not("2026-5", {}, "2026-12-11", False))
        self.assertIsNotNone(K.why_not("2026-12", {}, "2026-12-11", False))


if __name__ == "__main__":
    unittest.main()
