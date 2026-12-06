"""live.py — whether an account is still in use (FINANCE.md §8a, closed accounts).

A closed account keeps its row and is in no total; nothing is asked of it. Every reader asks the
same module, so these are the rule's edges: what counts as closed, when a document that carries
several accounts ends, what still leans on an account, and which statements are history.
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

    def test_a_document_goes_on_while_one_account_is_in_use(self):
        self.assertTrue(live.doc_live({"covers": ["chq", "sav"]}, self.BY))

    def test_it_ends_when_every_account_is_closed(self):
        self.assertFalse(live.doc_live({"covers": ["sav"]}, self.BY))
        self.assertFalse(live.doc_live({"covers": ["sav", "sav2"]}, self.BY))

    def test_a_document_that_names_no_known_account_is_not_ended_here(self):
        self.assertTrue(live.doc_live({"covers": []}, self.BY))
        self.assertTrue(live.doc_live({"covers": ["gone"]}, self.BY))
        self.assertTrue(live.doc_live({}, self.BY))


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
