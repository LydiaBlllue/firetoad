"""set_role.py — say what an account's money is for, after the setup (FINANCE.md §8a).

Run against a copy of the demo's data: a look writes nothing and says what moves; a write
changes `role` and the `reach` that follows from it, and nothing else on the row; what it
refuses. The rebuild and the checks after a write are other scripts' and are not run here.
"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  puts the scripts on the path
import clock
import close_account
import layout
import scaffold
import set_role as R


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-role-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        self.before = self.reg()

    def reg(self):
        return json.load(open(layout.path(self.tmp, "accounts.json"), encoding="utf-8"))

    def row(self, key, reg=None):
        return next(a for a in (reg or self.reg())["accounts"] if a["key"] == key)

    def key(self, test):
        return next(a["key"] for a in self.before["accounts"] if test(a))

    def write(self, key, role):
        done = mock.Mock(stdout="", stderr="", returncode=0)
        with mock.patch.object(close_account.subprocess, "run", return_value=done), \
                mock.patch.object(R.jlock, "held_by_other", return_value=None):
            return R.run(self.tmp, key, role, write=True)


class Look(Demo):
    def test_a_look_writes_nothing_and_moves_the_portfolio_into_set_aside(self):
        k = self.key(lambda a: a.get("role") == "grow" and a.get("kind") == "TFSA")
        r = R.run(self.tmp, k, "set-aside")
        self.assertEqual((r["rc"], r["written"], r["refused"]), (0, False, None))
        self.assertEqual(self.reg(), self.before)
        b, a = r["before"], r["after"]
        # what leaves the portfolio arrives in set aside, to the dollar
        self.assertAlmostEqual(b["portfolio"] - a["portfolio"], a["setAside"] - b["setAside"], delta=1)
        self.assertGreater(b["portfolio"], a["portfolio"])
        self.assertLess(a["firePct"], b["firePct"])

    def test_cash_set_aside_moves_no_portfolio(self):
        k = self.key(lambda a: a.get("role") == "buffer")
        r = R.run(self.tmp, k, "set-aside")
        self.assertEqual(r["rc"], 0)
        self.assertEqual(r["before"]["portfolio"], r["after"]["portfolio"])


class Writes(Demo):
    def test_a_write_changes_role_its_reach_and_the_day_and_nothing_else(self):
        k = self.key(lambda a: a.get("role") == "grow" and a.get("kind") == "TFSA")
        r = self.write(k, "set-aside")
        self.assertEqual((r["rc"], r["written"]), (0, True))
        old, new = self.row(k, self.before), self.row(k)
        self.assertEqual((new["role"], new["reach"]), ("set-aside", "spoken"))
        self.assertEqual(new["roleChanged"], clock.clock(self.tmp)[0].isoformat())
        mine = ("role", "reach", "roleChanged")
        self.assertEqual({x: y for x, y in new.items() if x not in mine},
                         {x: y for x, y in old.items() if x not in mine})
        # every other row is as it was
        self.assertEqual([a for a in self.reg()["accounts"] if a["key"] != k],
                         [a for a in self.before["accounts"] if a["key"] != k])

    def test_back_again_is_the_row_it_was(self):
        k = self.key(lambda a: a.get("role") == "grow" and a.get("kind") == "RRSP")
        self.write(k, "buffer")
        self.assertEqual(self.row(k)["reach"], "today")
        self.write(k, "grow")
        back = dict(self.row(k)); back.pop("roleChanged")
        self.assertEqual(back, self.row(k, self.before))     # an RRSP's reach is "costs" again


class Refuses(Demo):
    def refused(self, key, role):
        r = R.run(self.tmp, key, role)
        self.assertEqual(r["rc"], 1)
        self.assertEqual(self.reg(), self.before)
        return r["refused"]

    def test_what_it_refuses(self):
        grow = self.key(lambda a: a.get("role") == "grow")
        debt = self.key(lambda a: a.get("side") == "liability")
        self.assertEqual(self.refused("nope", "grow"), "unknown")
        self.assertEqual(self.refused(grow, "owed"), "role")
        self.assertEqual(self.refused(grow, "grow"), "same")
        self.assertEqual(self.refused(debt, "grow"), "debt")

    def test_a_closed_account_and_a_loan_are_refused(self):
        reg = self.reg()
        cash = next(a for a in reg["accounts"] if a.get("role") == "buffer")
        cash["closed"] = "2026-01-01"
        reg["accounts"].append({"key": "lent-x", "inst": "x", "name": "x", "kind": "Lent", "side": "asset",
                                "role": "owed", "reach": "lent", "value": "stated", "balance": 1, "asof": "2026-01-01"})
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"))
        self.before = self.reg()
        self.assertEqual(self.refused(cash["key"], "set-aside"), "closed")
        self.assertEqual(self.refused("lent-x", "grow"), "loan")


class Reach(unittest.TestCase):
    """One rule for how soon money is reached, for the interview and for a change made later."""
    def test_reach_follows_the_purpose(self):
        self.assertEqual(scaffold.reach_for({"kind": "TFSA"}, "set-aside"), "spoken")
        self.assertEqual(scaffold.reach_for({"kind": "Property"}, "none"), "locked")
        self.assertEqual(scaffold.reach_for({"kind": "RRSP"}, "grow"), "costs")
        self.assertEqual(scaffold.reach_for({"kind": "TFSA"}, "grow"), "today")
        self.assertEqual(scaffold.reach_for({"kind": "Chequing"}, "buffer"), "today")

    def test_money_abroad_stays_abroad(self):
        self.assertEqual(scaffold.reach_for({"kind": "Savings", "reach": "abroad"}, "set-aside"), "abroad")
        self.assertEqual(scaffold.reach_for({"kind": "Savings", "src": "foreign.json"}, "buffer"), "abroad")

    def test_the_default_for_a_kind_agrees(self):
        for kind in ("TFSA", "RRSP", "FHSA", "Chequing", "Savings", "Property"):
            ax = scaffold.default_axes({"kind": kind})
            self.assertEqual(scaffold.reach_for({"kind": kind}, ax["role"]), ax["reach"], kind)


if __name__ == "__main__":
    unittest.main()
