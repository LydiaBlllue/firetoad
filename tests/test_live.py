"""live.py — whether an account is still in use (FINANCE.md §8a, closed accounts).

A closed account keeps its row and is in no total; nothing is asked of it. A document can also
stop while its account goes on (`until`, its last month). Every reader asks the same module, so
these are the rule's edges: what counts as closed, where a document ends, what is still asked of
an account, what still leans on one, and which statements are history.
"""
import unittest

import _paths  # noqa: F401
import live
import usual

OPEN = {"key": "chq", "name": "Chequing"}
SHUT = {"key": "sav", "name": "Savings", "closed": "2026-09-05"}


class Closed(unittest.TestCase):
    def test_no_day_means_in_use(self):
        self.assertFalse(live.is_closed(OPEN))
        self.assertFalse(live.is_closed({"closed": ""}))
        self.assertFalse(live.is_closed(None))
        self.assertIsNone(live.closed_on(OPEN))

    def test_a_day_means_closed(self):
        self.assertTrue(live.is_closed(SHUT))
        self.assertEqual(live.closed_on(SHUT), "2026-09-05")
        self.assertEqual(live.open_accounts([OPEN, SHUT]), [OPEN])

    def test_a_day_is_a_real_day(self):
        self.assertTrue(live.valid_day("2026-09-05"))
        for bad in ("2026-9-5", "2026-02-30", "yesterday", "", None, 20260905):
            self.assertFalse(live.valid_day(bad), bad)


class Documents(unittest.TestCase):
    BY = {"chq": OPEN, "sav": SHUT, "sav2": {"key": "sav2", "closed": "2026-10-01"}}

    NOW = "2026-12"

    def test_a_document_goes_on_while_one_account_is_in_use(self):
        self.assertIsNone(live.doc_end({"covers": ["chq", "sav"]}, self.BY))
        self.assertTrue(live.doc_live({"covers": ["chq", "sav"]}, self.BY, self.NOW))

    def test_it_ends_when_every_account_is_closed_and_owes_nothing(self):
        self.assertEqual(live.doc_end({"covers": ["sav"]}, self.BY), "")
        self.assertFalse(live.doc_live({"covers": ["sav"]}, self.BY, self.NOW))
        self.assertFalse(live.doc_live({"covers": ["sav", "sav2"]}, self.BY, self.NOW))
        self.assertFalse(live.doc_live({"covers": ["sav"]}, self.BY, "2026-01"))      # not even a month before it closed

    def test_a_document_that_names_no_known_account_is_not_ended_here(self):
        for doc in ({"covers": []}, {"covers": ["gone"]}, {}):
            self.assertIsNone(live.doc_end(doc, self.BY))
            self.assertTrue(live.doc_live(doc, self.BY, self.NOW))

    def test_a_last_month_is_owed_and_nothing_after_it(self):
        card = {"covers": ["chq"], "until": "2026-08"}
        self.assertEqual(live.doc_end(card, self.BY), "2026-08")
        self.assertTrue(live.doc_live(card, self.BY, "2026-07"))
        self.assertTrue(live.doc_live(card, self.BY, "2026-08"))
        self.assertTrue(live.doc_live(card, self.BY, "2026-08-20"))                  # a day is read as its month
        self.assertFalse(live.doc_live(card, self.BY, "2026-09"))

    def test_closed_accounts_come_before_a_last_month(self):
        self.assertEqual(live.doc_end({"covers": ["sav"], "until": "2026-08"}, self.BY), "")

    def test_a_last_month_that_is_not_a_month_is_read_as_none(self):
        for bad in ("2026-08-20", "2026-13", "2026", "August", "", 202608):
            self.assertFalse(live.valid_month(bad), bad)
            self.assertIsNone(live.doc_end({"covers": ["chq"], "until": bad}, self.BY), bad)
        self.assertTrue(live.valid_month("2026-08"))


class Monthly(unittest.TestCase):
    """A statement is owed each month; an export or a download only when its balance is old
    (2026-12-16: an activities export of 14 December, holding every day of November, left
    November "missing" on the page, which counted an export by the month it was filed in)."""

    def test_a_bank_statement_is_owed_each_month(self):
        self.assertTrue(live.monthly({"file": "<Month D, YYYY>.pdf", "closes": "5th"}))

    def test_an_export_a_download_and_a_stub_are_not(self):
        for d in ({"file": "activities-export-<date>.csv", "closes": "any time"},
                  {"file": "holdings-report-<date>.csv", "closes": "any time"},
                  {"file": "cash-activities-<date>.csv", "closes": "any time"},
                  {"file": "<pay stub PDF>", "closes": "when it changes"},
                  {"file": "statement.pdf", "closes": "any time"},
                  {"file": "loan.pdf", "closes": "5th", "counterparty": "Sam"},
                  {}, None):
            self.assertFalse(live.monthly(d), d)

    def test_every_reader_asks_live(self):
        # the panel's list, the statements to fetch and the page's months, one answer
        import os
        root = os.path.join(_paths.SKILLS)
        read = lambda *p: open(os.path.join(root, *p), encoding="utf-8").read()
        self.assertIn("if not live.monthly(d):", read("monthly-import", "scripts", "status.py"))
        self.assertIn("if not live.monthly(d):", read("fetch-statements", "scripts", "fetch.py"))
        self.assertIn("monthly=live.monthly(x)", read("update-dashboard", "scripts", "rebuild.py"))
        page = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        self.assertIn('if(!r.monthly) return "";', page)


class Asked(unittest.TestCase):
    """What is still asked of an account: its next statement, a fresher balance."""
    BY = {"chq": OPEN, "sav": SHUT, "old": {"key": "old", "name": "Old card"}}
    DOCS = [{"key": "Chequing", "covers": ["chq"]}, {"key": "Old card", "covers": ["old"], "until": "2026-08"}]

    def test_an_open_account_with_a_document_that_goes_on(self):
        self.assertTrue(live.acct_asked(OPEN, self.DOCS, self.BY, "2026-12"))

    def test_a_closed_account_is_asked_nothing(self):
        self.assertFalse(live.acct_asked(SHUT, self.DOCS, self.BY, "2026-01"))

    def test_an_account_whose_documents_have_all_ended_is_asked_nothing_after_the_last_month(self):
        self.assertTrue(live.acct_asked(self.BY["old"], self.DOCS, self.BY, "2026-08"))
        self.assertFalse(live.acct_asked(self.BY["old"], self.DOCS, self.BY, "2026-09"))

    def test_one_document_still_printing_keeps_it_asked(self):
        docs = self.DOCS + [{"key": "Old card, new layout", "covers": ["old"]}]
        self.assertTrue(live.acct_asked(self.BY["old"], docs, self.BY, "2026-12"))

    def test_an_account_no_document_carries_is_asked_while_open(self):
        typed = {"key": "tfsa"}
        self.assertTrue(live.acct_asked(typed, self.DOCS, self.BY, "2026-12"))

    def test_it_reports_nothing_further_once_its_last_statement_is_in(self):
        old = self.BY["old"]
        self.assertFalse(live.acct_reached(old, self.DOCS, self.BY, {"Old card": ["2026-06", "2026-07"]}))   # August is still missing
        self.assertTrue(live.acct_reached(old, self.DOCS, self.BY, {"Old card": ["2026-07", "2026-08"]}))
        self.assertFalse(live.acct_reached(old, self.DOCS, self.BY, {"Chequing": ["2026-08"]}))             # another document's August
        self.assertFalse(live.acct_reached(old, self.DOCS, self.BY, None))
        self.assertTrue(live.acct_reached(SHUT, self.DOCS, self.BY, None))             # closed: at once
        self.assertFalse(live.acct_reached(OPEN, self.DOCS, self.BY, {"Chequing": ["2026-12"]}))    # it goes on
        self.assertFalse(live.acct_reached({"key": "tfsa"}, self.DOCS, self.BY, {"Chequing": ["2026-12"]}))

    def test_a_document_is_done_by_the_same_two_facts_the_page_reads(self):
        card = self.DOCS[1]
        self.assertTrue(live.doc_done(card, self.BY, {"Old card": ["2026-08"]}))       # its last month is filed
        self.assertFalse(live.doc_done(card, self.BY, {"Old card": ["2026-09"]}))      # a later one is not that month
        self.assertFalse(live.doc_done(self.DOCS[0], self.BY, {"Chequing": ["2026-08"]}))   # it goes on
        self.assertTrue(live.doc_done({"key": "Savings", "covers": ["sav"]}, self.BY, {}))  # every account closed


class Statements(unittest.TestCase):
    def test_one_that_ends_on_or_before_the_day_is_history(self):
        self.assertFalse(live.after_close(SHUT, "2026-09-05"))
        self.assertFalse(live.after_close(SHUT, "2026-08-20"))

    def test_one_that_runs_past_the_day_says_the_account_is_in_use(self):
        self.assertTrue(live.after_close(SHUT, "2026-09-06"))
        self.assertTrue(live.after_close(SHUT, "2026-10-05T00:00:00"))

    def test_an_open_account_has_no_after(self):
        self.assertFalse(live.after_close(OPEN, "2030-01-01"))


class Tied(unittest.TestCase):
    def test_a_fund_a_plan_line_and_a_debt_each_hold_it(self):
        funds = {"plan": {"funds": [{"key": "trip", "name": "Trip", "account": "sav"}],
                          "flows": [{"key": "ef", "name": "Emergency fund", "kind": "saving", "to": "sav"},
                                    {"key": "loan", "name": "Car loan", "kind": "committed", "pays": "car"}]}}
        accounts = [{"key": "home", "name": "Home"}, {"key": "mort", "name": "Mortgage", "against": "home"}]
        self.assertEqual(live.tied("sav", accounts, funds), [("fund", "Trip"), ("flow", "Emergency fund")])
        self.assertEqual(live.tied("car", accounts, funds), [("flow", "Car loan")])
        self.assertEqual(live.tied("home", accounts, funds), [("debt", "Mortgage")])
        self.assertEqual(live.tied("chq", accounts, funds), [])

    def test_a_debt_already_closed_does_not_hold_its_asset(self):
        accounts = [{"key": "home"}, {"key": "mort", "name": "Mortgage", "against": "home", "closed": "2026-01-01"}]
        self.assertEqual(live.tied("home", accounts, {}), [])


class Coverage(unittest.TestCase):
    """The reason the rule exists: one card that stopped held "complete to" at its last statement.
    rebuild leaves a closed account out of STMT_END; these are the two sums on either side."""

    def test_a_card_that_stopped_holds_the_rest_back(self):
        self.assertEqual(usual.cov_end({"chq": "2026-09-05", "card": "2026-08-20"}), "2026-07")

    def test_left_out_the_rest_goes_on(self):
        self.assertEqual(usual.cov_end({"chq": "2026-09-05"}), "2026-08")


if __name__ == "__main__":
    unittest.main()


class InUse(unittest.TestCase):
    """What a closed account held is out of the files every total reads, and stays in the files."""
    FJ = {"asof": "2026-09-05", "currency": "USD", "total": 3500.0,
          "accounts": [{"inst": "Bank A", "name": "Cash A", "type": "cash", "value": 1000.0},
                       {"inst": "Bank B", "name": "Fund B", "type": "equity_fund", "value": 2000.0},
                       {"inst": "Bank B", "name": "Cash B", "type": "cash", "value": 500.0}],
          "summary": {"cash": 1500.0, "invested": 2000.0, "cash_share_pct": 42.9}}
    A = {"key": "a", "inst": "Bank A", "src": "foreign.json"}
    B = {"key": "b", "inst": "Bank B", "src": "foreign.json"}

    def test_nothing_closed_is_the_file_itself(self):
        self.assertIs(live.foreign_in_use(self.FJ, [self.A, self.B]), self.FJ)
        self.assertIs(live.foreign_in_use(self.FJ, [dict(OPEN, closed="2026-09-05")]), self.FJ)    # a closed account at home

    def test_a_closed_account_abroad_leaves_the_total_and_the_summary(self):
        got = live.foreign_in_use(self.FJ, [dict(self.A, closed="2026-09-05"), self.B])
        self.assertEqual(got["total"], 2500.0)
        self.assertEqual([x["name"] for x in got["accounts"]], ["Fund B", "Cash B"])
        self.assertEqual(got["summary"], {"cash": 500.0, "invested": 2000.0, "cash_share_pct": 20.0})
        self.assertEqual(self.FJ["total"], 3500.0)                                                 # the file is not changed
        self.assertEqual(len(self.FJ["accounts"]), 3)

    def test_every_account_abroad_closed_leaves_nothing(self):
        got = live.foreign_in_use(self.FJ, [dict(self.A, closed="2026-09-05"), dict(self.B, closed="2026-09-05")])
        self.assertEqual((got["total"], got["accounts"], got["summary"]["cash"]), (0.0, [], 0.0))

    def test_an_institution_goes_only_when_every_row_that_names_it_is_closed(self):
        two = [dict(self.B, closed="2026-09-05"), dict(self.B, key="b2")]
        self.assertIs(live.foreign_in_use(self.FJ, two), self.FJ)

    def test_a_closed_broker_account_loses_its_positions_and_no_other(self):
        rows = [{"Account Number": "T1", "Symbol": "X"}, {"Account Number": "R1", "Symbol": "Y"}]
        accts = [{"id": "T1", "src": "holdings_latest.csv", "closed": "2026-09-05"}, {"id": "R1", "src": "holdings_latest.csv"}]
        self.assertEqual(live.holdings_in_use(rows, accts), rows[1:])
        self.assertIs(live.holdings_in_use(rows, accts[1:]), rows)
