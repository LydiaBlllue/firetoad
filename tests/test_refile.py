"""A merchant filed into another category from one of its purchases (2026-12-16).

The Spending page opens a purchase's card, asks the app what filing its merchant elsewhere would
move, and writes only on the button (confirm.refile, POST /api/refile) — shaped like closing an
account. The chat calls the same function with `confirm.py --refile`.
"""
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import confirm  # noqa: E402
import layout  # noqa: E402
import server  # noqa: E402
from check_data import merchant_key  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()


def digest(root):
    out = {}
    for top in ("findata", "dashboards"):
        for d, _, fs in os.walk(os.path.join(root, top)):
            for f in fs:
                out[os.path.relpath(os.path.join(d, f), root)] = hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest()
    return out


class Refile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-refile-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates", "dashboards"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))
        self.rows = list(csv.DictReader(open(layout.path(self.tmp, "spending.csv"), encoding="utf-8")))
        # a merchant with more than one purchase, so "every one of them" is tested
        counts = {}
        for r in self.rows:
            if float(r["amount"]) > 0:
                counts.setdefault(merchant_key(r["note"]), []).append(r)
        self.match, self.mine = max(counts.items(), key=lambda kv: len(kv[1]))
        self.to = "Travel" if self.mine[0]["category"] != "Travel" else "Dining"

    def test_a_look_says_what_moves_and_writes_nothing(self):
        before = digest(self.tmp)
        res = confirm.refile(self.tmp, None, self.to, note=self.mine[0]["note"])
        self.assertEqual(digest(self.tmp), before)
        self.assertFalse(res["written"])
        self.assertEqual(res["match"], self.match)
        self.assertEqual(res["rows"], len(self.mine))
        moved = [r for r in self.mine if r["category"] != self.to]
        self.assertEqual(res["changed"], len(moved))
        self.assertAlmostEqual(res["amount"], round(sum(float(r["amount"]) for r in moved), 2), places=2)
        self.assertAlmostEqual(sum(res["moves"].values()), res["amount"], places=2)

    def test_the_write_files_every_purchase_and_the_merchant(self):
        res = confirm.refile(self.tmp, None, self.to, write=True, note=self.mine[-1]["note"])
        self.assertTrue(res["written"])
        rows = list(csv.DictReader(open(layout.path(self.tmp, "spending.csv"), encoding="utf-8")))
        self.assertTrue(all(r["category"] == self.to for r in rows if merchant_key(r["note"]) == self.match))
        table = {e["match"]: e for e in json.load(open(layout.path(self.tmp, "merchants.json"), encoding="utf-8"))["merchants"]}
        self.assertEqual(table[self.match]["category"], self.to)

    def test_a_merchant_not_in_the_table_yet_is_added(self):
        p = layout.path(self.tmp, "merchants.json")
        mj = json.load(open(p, encoding="utf-8"))
        mj["merchants"] = [e for e in mj["merchants"] if e["match"] != self.match]
        json.dump(mj, open(p, "w", encoding="utf-8"))
        res = confirm.refile(self.tmp, None, self.to, write=True, note=self.mine[0]["note"])
        self.assertTrue(res["written"])
        self.assertIn(self.match, [e["match"] for e in json.load(open(p, encoding="utf-8"))["merchants"]])

    def test_no_purchase_no_merchant(self):
        res = confirm.refile(self.tmp, None, self.to, note="NOBODY EVER SOLD THIS [X/1]")
        self.assertEqual(res["rc"], 1)

    def test_the_app_looks_without_the_lock_and_writes_with_it(self):
        app = server.App(self.tmp)
        res, busy = app.do_refile(self.mine[0]["note"], self.to)
        self.assertIsNone(busy)
        self.assertFalse(res["written"])
        self.assertIsNone(app.lock.holder())
        res, busy = app.do_refile(self.mine[0]["note"], self.to, write=True)
        self.assertTrue(res["written"])
        self.assertIsNone(app.lock.holder())


class ThePage(unittest.TestCase):
    def test_a_purchase_opens_only_where_the_app_serves_the_page(self):
        self.assertIn('''attr: (e, i) => SET_MODE === "save" ? ' class="pickable''', PAGE)
        self.assertNotIn('SET_MODE === "read"', PAGE)                    # a page opened from disk is not drawn (GATE)

    def test_it_looks_first_and_writes_through_the_app(self):
        self.assertIn('const refCall = body => appPost("api/refile", body);', PAGE)
        self.assertIn("refCall({note: ask.note, category: k})", PAGE)                     # the look
        self.assertRegex(PAGE, r'refCall\(\{note: ask\.note, category: ask\.cat, write: true\}\)\s*\n\s*\.then\(res => \{ refOpen = null; toast\(TN\("ref\.done", res\.changed\)\); appRefresh\(\); \}\)')

    def test_the_panel_no_longer_files_a_merchant_again(self):
        panel = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        self.assertNotIn("/api/refile", panel)
        self.assertNotIn("{{FILED}}", panel)


if __name__ == "__main__":
    unittest.main()
