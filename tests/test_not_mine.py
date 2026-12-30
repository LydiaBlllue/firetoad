"""not_mine.py — an account a broker's file lists, said to be somebody else's money (2026-12-16,
the maintainer: a button on the account's card).

Run against a copy of the demo's data: what it says before writing, what it refuses, and that the
write takes the row out of the accounts and the documents and names it in `notOwned`, so every
read of a broker's file drops it. The rebuild and the checks after the write are other scripts'.
"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _paths
import layout
import not_mine as N
import rebuild


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-notmine-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))

    def reg(self):
        return json.load(open(layout.path(self.tmp, "accounts.json"), encoding="utf-8"))

    def write(self, key):
        with _paths.after_write(), mock.patch.object(N.jlock, "held_by_other", return_value=None):
            return N.run(self.tmp, key, write=True)

    def test_it_says_what_net_worth_does_and_writes_nothing(self):
        bal = next(a for a in self.reg()["accounts"] if a["key"] == "ws-rrsp")["balance"]
        r = N.run(self.tmp, "ws-rrsp")
        self.assertEqual((r["rc"], r["written"]), (0, False))
        self.assertAlmostEqual(r["delta"], -bal, places=2)
        self.assertIn("ws-rrsp", [a["key"] for a in self.reg()["accounts"]])

    def test_written_the_account_is_named_in_not_owned_and_nowhere_else(self):
        acc = next(a for a in self.reg()["accounts"] if a["key"] == "ws-rrsp")
        r = self.write("ws-rrsp")
        self.assertTrue(r["written"], r["lines"])
        reg = self.reg()
        self.assertNotIn("ws-rrsp", [a["key"] for a in reg["accounts"]])
        self.assertFalse(any("ws-rrsp" in (d.get("covers") or []) for d in reg["documents"]))
        self.assertEqual([x["id"] for x in reg["notOwned"]], [acc["id"]])
        # every read of the broker's files drops it, so no total counts it
        d = rebuild.load(self.tmp)
        self.assertFalse(any(h.get("Account Number") == acc["id"] for h in d["hold"]))

    def test_an_account_the_user_owns_and_stopped_using_is_closed_instead(self):
        for key in ("bmo-chq-4471", "bmo-mc-5518"):
            r = N.run(self.tmp, key)
            self.assertEqual((r["rc"], r["refused"]), (1, "own"), key)

    def test_the_card_offers_it_only_where_a_brokers_export_carries_the_balance(self):
        page = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        self.assertIn('const canNotMine = canWrite && a.value === "export" && !isLoan && !a.closed;', page)
        self.assertIn('appPost("api/account/" + nmAsk.what, body)', page)
        self.assertIn('what: "notmine"', page)
        words = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
        for k in ("acct.notmine_btn", "acct.notmine_title", "acct.notmine_has", "acct.notmine_none", "acct.notmine_after", "acct.notmine_do"):
            self.assertEqual(set(words[k]), {"en", "zh", "fr"}, k)


if __name__ == "__main__":
    unittest.main()
