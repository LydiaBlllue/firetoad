"""close_account.py — say an account is closed, or open it again (FINANCE.md §8a).

Run against a copy of the demo's data: what it says before writing (the net worth with the account
out of it, from the page's own sums), what it refuses and why, and that closing writes one thing,
`closed` on the row, which a reopen takes away. The rebuild and the checks after a write are other
scripts' and are not run here.
"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import sys

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "fetch-statements", "scripts"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
import close_account as C
import layout
import status
import usual
import rebuild


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-close-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))

    def reg(self):
        return json.load(open(layout.path(self.tmp, "accounts.json"), encoding="utf-8"))

    def row(self, key):
        return next(a for a in self.reg()["accounts"] if a["key"] == key)

    def write(self, key, **kw):
        # the rebuild and the money check after a write are subprocesses of other scripts
        done = mock.Mock(stdout="", returncode=0)
        with mock.patch.object(C.subprocess, "run", return_value=done), \
                mock.patch.object(C.jlock, "held_by_other", return_value=None):
            return C.run(self.tmp, key, write=True, **kw)


class Says(Demo):
    def test_closing_a_card_that_owes_raises_net_worth_by_what_it_owed(self):
        r = C.run(self.tmp, "bmo-mc-5518")
        self.assertEqual(r["rc"], 0)
        self.assertFalse(r["written"])
        self.assertEqual(r["balance"], self.row("bmo-mc-5518")["balance"])
        self.assertLess(r["balance"], 0)
        self.assertEqual(r["delta"], round(r["netAfter"] - r["netBefore"], 2))
        self.assertAlmostEqual(r["delta"], -r["balance"], delta=1)      # the page rounds net worth to the dollar
        self.assertIsNone(self.row("bmo-mc-5518").get("closed"))         # said, not written

    def test_the_day_defaults_to_today_as_the_workspace_tells_it(self):
        r = C.run(self.tmp, "bmo-mc-5518")
        self.assertEqual(r["closed"], C.clock(self.tmp)[0].isoformat())


class Refuses(Demo):
    def code(self, key, **kw):
        r = C.run(self.tmp, key, **kw)
        self.assertEqual(r["rc"], 1)
        self.assertFalse(r["written"])
        return r

    def test_an_account_the_register_does_not_have(self):
        self.assertEqual(self.code("nope")["refused"], "unknown")

    def test_a_day_that_is_not_one_or_has_not_come(self):
        self.assertEqual(self.code("bmo-mc-5518", date="2026-13-40")["refused"], "date")
        self.assertEqual(self.code("bmo-mc-5518", date="2999-01-01")["refused"], "future")

    def test_a_day_before_the_accounts_own_newest_data(self):
        self.assertEqual(self.code("bmo-mc-5518", date="2026-01-01")["refused"], "early")

    def test_an_account_a_plan_line_saves_into(self):
        r = self.code("bmo-sav-9032")
        self.assertEqual(r["refused"], "tied")
        self.assertEqual([t["kind"] for t in r["tied"]], ["flow"])

    def test_reopening_one_that_is_not_closed(self):
        self.assertEqual(self.code("bmo-mc-5518", reopen=True)["refused"], "open")


class Writes(Demo):
    def test_closing_writes_the_day_and_nothing_else_and_reopening_takes_it_away(self):
        before = self.row("bmo-mc-5518")
        r = self.write("bmo-mc-5518")
        self.assertTrue(r["written"])
        after = self.row("bmo-mc-5518")
        self.assertEqual(after.pop("closed"), r["closed"])
        self.assertEqual(after, before)                                   # the balance stays, as the record
        self.assertEqual(C.run(self.tmp, "bmo-mc-5518")["refused"], "closed")
        r2 = self.write("bmo-mc-5518", reopen=True)
        self.assertEqual((r2["was"], r2["closed"]), (r["closed"], None))
        self.assertEqual(self.row("bmo-mc-5518"), before)

    def test_a_closed_card_is_in_no_total_and_holds_nothing_back(self):
        out0 = rebuild.derive(rebuild.load(self.tmp))
        r = self.write("bmo-mc-5518")
        out1 = rebuild.derive(rebuild.load(self.tmp))
        self.assertEqual(out1["INVEST"]["netWorth"], r["netAfter"])
        self.assertIn("MC", out0["STMT_END"])
        self.assertNotIn("MC", out1["STMT_END"])
        self.assertGreater(usual.cov_end(out1["STMT_END"]), usual.cov_end(out0["STMT_END"]))
        # and the page is told which document ended, so its own readers of "still owed" pass it
        self.assertEqual((out0["DOC_ENDED"], out1["DOC_ENDED"]), ({}, {"MasterCard 5518": ""}))

    def test_a_document_with_a_last_month_ends_there_and_its_account_stays_in_every_total(self):
        """`until` on a document (a card replaced, its account still there): the same answer the
        closed card gets for what is asked, and none of it for what is counted."""
        out0 = rebuild.derive(rebuild.load(self.tmp))
        last = out0["STMT_END"]["MC"][:7]                       # the month of the card's newest statement

        def until(month):
            reg = self.reg()
            next(d for d in reg["documents"] if d["key"] == "MasterCard 5518")["until"] = month
            json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
            return rebuild.derive(rebuild.load(self.tmp))

        out1 = until(last)                                      # its last statement is in
        self.assertEqual(out1["DOC_ENDED"], {"MasterCard 5518": last})
        self.assertNotIn("MC", out1["STMT_END"])                # holds nothing back
        self.assertGreater(usual.cov_end(out1["STMT_END"]), usual.cov_end(out0["STMT_END"]))
        self.assertEqual(out1["INVEST"]["netWorth"], out0["INVEST"]["netWorth"])      # what it owes still counts
        asked = [d["key"] for b in status.run(self.tmp)["statements"] for d in b["docs"]]
        self.assertNotIn("MasterCard 5518", asked)
        out2 = until(usual.ym_shift(last, 1))                   # one more month is owed, and is not in
        self.assertEqual(out2["STMT_END"].get("MC"), out0["STMT_END"]["MC"])          # so it still holds "complete to" back

    def test_its_statement_is_no_longer_asked_for(self):
        asked = lambda: [d["key"] for b in status.run(self.tmp)["statements"] for d in b["docs"]]
        self.assertIn("MasterCard 5518", asked())
        self.write("bmo-mc-5518")
        self.assertNotIn("MasterCard 5518", asked())


if __name__ == "__main__":
    unittest.main()
