"""What an import's summary says (update.changed_lines / noticed_lines), cut on 2026-12-10 to what
is worth reading: net worth before → after; the purchases of the newest month every source has
reported in full — never a month a card has only half reported; cash to invest only outside its
band; no month's spending before → after, no number of holdings, no statement to fetch (step 1
says that).
"""
import csv
import datetime
import json
import os
import shutil
import tempfile
import types
import unittest

import _paths  # noqa: F401
import layout
import update


class Summary(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_summary_")
        layout.ensure(self.ws)
        json.dump({"buckets": [{"key": "dry", "target": [2, 5]}]}, open(layout.path(self.ws, "rules.json"), "w", encoding="utf-8"))
        json.dump({}, open(layout.path(self.ws, "plan.json"), "w", encoding="utf-8"))
        with open(layout.path(self.ws, "spending.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["date", "amount", "currency", "category", "note"])
            w.writerows([["2026-07-03", "900.00", "CAD", "Groceries", "SHOP [C/20260720]"],
                         ["2026-07-25", "400.00", "CAD", "Dining", "CAFE [C/20260820]"],
                         ["2026-08-04", "300.00", "CAD", "Dining", "CAFE [C/20260820]"]])
        self.funds = {"plan": {"flows": [{"key": "pay", "kind": "income", "amount": 5000},
                                         {"key": "ev", "kind": "everyday", "amount": 1500}]}}

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def noticed(self, stmt_end, dry=3):
        ws = types.SimpleNamespace(fd=lambda n: layout.path(self.ws, n), root=self.ws, funds=self.funds,
                                   accounts=[], reg={}, today=datetime.date(2026, 9, 10))
        out = {"INVEST": {"dryPct": dry, "holdings": 900}, "WSDEP": [], "STMT_END": stmt_end}
        return update.noticed_lines(ws, out, types.SimpleNamespace(moves=[]))

    def test_the_purchases_are_of_the_newest_month_every_source_has_in_full(self):
        # the card closes the 20th: August is half in, so July is the month judged
        lines = self.noticed({"Card": "2026-08-20", "Chequing": "2026-09-05"})
        p = [x for x in lines if x.get("t") == "upd.rec.purchases"]
        self.assertEqual(len(p), 1, lines)
        self.assertEqual(p[0]["month"], "2026-07")
        self.assertIn("$1,300", p[0]["text"])

    def test_no_month_in_full_and_nothing_is_judged(self):
        lines = self.noticed({"Card": "2026-07-20"})
        self.assertFalse([x for x in lines if x.get("t") == "upd.rec.purchases"], lines)

    def test_cash_to_invest_is_said_only_outside_its_band(self):
        self.assertFalse([x for x in self.noticed({}, dry=3) if "dry" in (x.get("t") or "")])
        self.assertEqual([x["t"] for x in self.noticed({}, dry=9) if "dry" in (x.get("t") or "")], ["upd.rec.dry_outside"])

    def test_nothing_about_holdings_or_a_statement_to_fetch(self):
        keys = {x.get("t") for x in self.noticed({"Card": "2026-08-20"})}
        self.assertFalse(keys & {"upd.rec.holdings_many", "upd.rec.stale_statement", "upd.rec.dry_inside"}, keys)

    def test_changed_is_net_worth_only(self):
        b = {"INVEST": {"netWorth": 100.0, "dryPct": 3, "holdings": 5}}
        a = {"INVEST": {"netWorth": 150.0, "dryPct": 4, "holdings": 6}}
        self.assertEqual([x["t"] for x in update.changed_lines(b, a)], ["upd.rec.chg_net_worth"])


if __name__ == "__main__":
    unittest.main()
