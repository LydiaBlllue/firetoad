"""owed.py — which statements are due, and which never arrived: one answer for the monthly
import's first step and the Accounts page.

Until 2026-12-30 the page went by the calendar: a savings account whose bank sends no statement
for a month with no activity was "missing June" for good, though July's statement opened on May's
closing balance and covered June."""
import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _paths
import layout
import owed
import rebuild
import statements as st
import update

sys.path.insert(0, os.path.join(_paths.SKILLS, "fetch-statements", "scripts"))
import fetch  # noqa: E402

D = dt.date
PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()


class OwedThrough(unittest.TestCase):
    """GRACE_DAYS after its closing day, never on the closing day itself, when the bank has not
    issued it yet (2026-12-19, the maintainer: 「按 3 天修」, #245: a card closing on the 19th was
    "missing December" on December 19)."""

    def test_not_on_the_closing_day_nor_the_two_after(self):
        for today in (D(2026, 12, 19), D(2026, 12, 20), D(2026, 12, 21)):
            self.assertEqual(owed.owed_through(19, today), (2026, 11), today)

    def test_owed_from_three_days_after(self):
        self.assertEqual(owed.GRACE_DAYS, 3)
        self.assertEqual(owed.owed_through(19, D(2026, 12, 22)), (2026, 12))

    def test_into_the_next_month(self):
        # closing on the 30th: December's is owed from January 2, and not before
        self.assertEqual(owed.owed_through(30, D(2027, 1, 1)), (2026, 11))
        self.assertEqual(owed.owed_through(30, D(2027, 1, 2)), (2026, 12))

    def test_a_day_the_month_does_not_have_is_its_last(self):
        # closing on the 31st: February's closes on the 28th, owed from March 3
        self.assertEqual(owed.owed_through(31, D(2027, 3, 2)), (2027, 1))
        self.assertEqual(owed.owed_through(31, D(2027, 3, 3)), (2027, 2))

    def test_early_in_the_month(self):
        self.assertEqual(owed.owed_through(1, D(2026, 12, 3)), (2026, 11))
        self.assertEqual(owed.owed_through(1, D(2026, 12, 4)), (2026, 12))


ACC = {"key": "sav", "side": "asset"}
DOC = {"key": "Savings", "file": "<date>.pdf", "closes": "5th", "covers": ["sav"], "parser": "p", "tags": ["SAV"]}
rec = lambda frm, to, o, c: st.record("sav", "SAV/" + to.replace("-", ""), frm, to, o, c)
MAY = rec("2026-04-06", "2026-05-05", 100, 200)
JUL = rec("2026-05-06", "2026-07-05", 200, 210)             # the bank sent none in June
JUL_ALONE = rec("2026-06-06", "2026-07-05", 260, 270)       # June's is really missing
TODAY = D(2026, 7, 20)


def page(recs, filed, doc=DOC, acc=ACC, decisions=(), today=TODAY):
    return owed.for_page([doc], [acc], {doc["key"]: filed}, recs, decisions, today).get(doc["key"])


class WhatNeverArrived(unittest.TestCase):

    def test_a_month_the_bank_sent_none_for_is_not_missing(self):
        self.assertEqual(page([MAY, JUL], ["2026-05", "2026-07"]), {"missing": [], "through": "2026-07"})

    def test_a_month_between_balances_that_do_not_meet_is(self):
        self.assertEqual(page([MAY, JUL_ALONE], ["2026-05", "2026-07"])["missing"], ["2026-06"])

    def test_one_that_cannot_be_had_is_not_asked_for_again(self):
        g, = st.gaps([MAY, JUL_ALONE])
        said = {"kind": "statement", "gap": g, "answer": "Unavailable"}
        self.assertEqual(page([MAY, JUL_ALONE], ["2026-05", "2026-07"], decisions=[said])["missing"], [])
        self.assertEqual(page([MAY, JUL_ALONE], ["2026-05", "2026-07"], decisions=[dict(said, answer="Download")])["missing"], ["2026-06"])

    def test_the_months_after_the_last_are_owed_after_the_grace(self):
        self.assertEqual(page([MAY], ["2026-05"])["missing"], ["2026-06", "2026-07"])
        self.assertEqual(page([MAY], ["2026-05"], today=D(2026, 7, 7)), {"missing": ["2026-06"], "through": "2026-06"})

    def test_nothing_is_owed_of_a_closed_account_nor_past_the_last_month(self):
        self.assertIsNone(page([MAY], ["2026-05"], acc=dict(ACC, closed="2026-06-01")))
        self.assertEqual(page([MAY], ["2026-05"], doc=dict(DOC, until="2026-06")), {"missing": ["2026-06"], "through": "2026-06"})

    def test_an_export_or_a_download_is_never_owed_a_month(self):
        self.assertIsNone(page([MAY], ["2026-05"], doc=dict(DOC, file="x.csv", closes="any time")))

    def test_nothing_filed_is_owed_from_the_month_it_starts_or_not_at_all(self):
        self.assertEqual(page([], [], doc=dict(DOC, **{"from": "2026-06"}))["missing"], ["2026-06", "2026-07"])
        self.assertEqual(page([], [], doc=dict(DOC, **{"from": "2026-09"}))["missing"], [])
        self.assertEqual(page([], [])["missing"], [])

    def test_a_gap_is_asked_of_the_statements_not_of_the_download(self):
        ofx = dict(DOC, key="Savings OFX", file="x.ofx", closes="any time", parser="ofx")
        got = owed.gaps_by_doc([ofx, DOC], [MAY, JUL_ALONE], [])
        self.assertEqual(list(got), ["Savings"])

    def test_the_months_of_a_gap_are_the_ones_that_would_have_closed_in_it(self):
        self.assertEqual(st.closings({"from": "2026-05-06", "to": "2026-06-05"}), ["2026-06"])
        self.assertEqual(st.closings({"from": "2025-11-06", "to": "2026-02-05"}), ["2025-12", "2026-01", "2026-02"])
        self.assertEqual(st.closings({"from": "2026-02-01", "to": "2026-03-31"}), ["2026-02", "2026-03"])


class OneAnswer(unittest.TestCase):
    """The monthly import's first step and the page, on a copy of the demo."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="firetoad-owed-")
        self.addCleanup(shutil.rmtree, self.root, True)
        shutil.copytree(os.path.join(_paths.ROOT, "findata"), os.path.join(self.root, "findata"))

    def edit(self, name, change):
        p = layout.path(self.root, name)
        with open(p, encoding="utf-8") as fh:
            j = json.load(fh)
        change(j)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(j, fh)

    def test_the_two_say_the_same(self):
        gone = [r for r in st.load(self.root) if not (r["account"] == "bmo-chq-4471" and r["to"][:7] == "2026-06")]
        st.save(self.root, gone)
        self.edit("filings.json", lambda j: j["filed"]["Chequing 4471"].remove("2026-06"))
        d = rebuild.load(self.root)
        said = rebuild.derive(d)["STMT_OWED"]
        self.assertEqual(said["Chequing 4471"]["missing"], ["2026-06"])
        step1 = {x["key"]: sorted(after + [m for g in gaps for m in st.closings(g)])
                 for x, _last, after, gaps in fetch.missing(self.root, None, D.fromisoformat(d["clock"]))}
        self.assertEqual({k: v["missing"] for k, v in said.items()}, step1)

    def test_a_balance_only_gap_leaves_no_month_out(self):
        def plain(j):
            a = next(a for a in j["accounts"] if a["key"] == "bmo-sav-9032")
            a.pop("ledger"); a.pop("stmtTag")
        self.edit("accounts.json", plain)
        self.edit("filings.json", lambda j: j["filed"]["Savings 9032"].remove("2026-06"))
        st.save(self.root, [r for r in st.load(self.root) if not (r["account"] == "bmo-sav-9032" and r["to"][:7] == "2026-06")])
        out = rebuild.derive(rebuild.load(self.root))
        self.assertEqual(out["STMT_OWED"]["Savings 9032"]["missing"], ["2026-06"])
        self.assertFalse([g for g in out["GAPS"] if g.get("acct") == "bmo-sav-9032"])
        self.assertFalse([m for m, v in out["MONTH_SKIP"].items() if isinstance(v, dict) and v.get("t") == "usual.skip_gap"])

    def test_neither_keeps_a_rule_of_its_own(self):
        src = open(fetch.__file__, encoding="utf-8").read()
        for own in ("GRACE_DAYS", "def owed_through", "statements.gaps(", "live.monthly"):
            self.assertNotIn(own, src)
        month = re.search(r"^function docMonth\(.*?^\}", PAGE, re.M | re.S).group(0)
        self.assertIn("STMT_OWED[r.src]", month)
        for own in ("closes", "TODAY", "r.from"):
            self.assertNotIn(own, month)


class ABalanceOnlyStatement(unittest.TestCase):
    """The row an account that keeps only its balance leaves (schema 30)."""

    class Ws:
        def doc_for_account(self, key):
            return DOC

    def test_a_statement(self):
        part = {"period": {"from": "2026-05-06", "to": "2026-07-05"}, "opening": 200.0, "closing": 210.0, "rows": []}
        self.assertEqual(update.statement_record(self.Ws(), ACC, DOC, part), JUL)

    def test_a_download_from_its_rows_and_the_banks_balance(self):
        part = {"period": {"from": "2026-05-06", "to": "2026-06-30"}, "closing": 230.0,
                "rows": [{"date": "2026-05-20", "amount": 10.0}, {"date": "2026-06-10", "amount": 20.0}]}
        got = update.statement_record(self.Ws(), ACC, dict(DOC, parser="ofx", tags=["SAV_OFX"]), part)
        self.assertEqual((got["statement"], got["from"], got["opening"], got["closing"]), ("SAV_OFX/20260630", "2026-05-20", 200.0, 230.0))

    def test_a_card_and_a_ledger_keep_their_own_tags(self):
        part = {"period": {"from": "2026-05-06", "to": "2026-06-05"}, "opening": 1.0, "closing": 2.0, "rows": []}
        card = {"key": "c", "side": "liability", "spendTag": "MC"}
        led = {"key": "l", "side": "asset", "ledger": "l.csv", "stmtTag": "LED"}
        self.assertEqual(update.statement_record(self.Ws(), card, DOC, part)["statement"], "MC/20260605")
        self.assertEqual(update.statement_record(self.Ws(), led, DOC, part)["statement"], "LED/20260605")


if __name__ == "__main__":
    unittest.main()
