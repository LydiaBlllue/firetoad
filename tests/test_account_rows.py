"""account_rows.py — every transaction of every account, each said once (DESIGN.md §4, Accounts)."""
import os
import re
import sys
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "update-dashboard", "scripts"))
import account_rows  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
CHQ = {"key": "chq", "id": "…1111", "ledger": "chq.csv", "cur": "CAD"}
CARD = {"key": "card", "id": "…2222", "cur": "CAD"}
TFSA = {"key": "tfsa", "id": "AB1", "cur": "CAD"}


def led(date, amount, kind="Transfer", description="BANK WORDS", label=""):
    return {"date": date, "amount": str(amount), "type": kind, "description": description, "label": label}


def buy(date, amount, acct="card", category="Dining", note="CAFE", currency="CAD"):
    return {"date": date, "amount": amount, "acct": acct, "category": category, "note": note, "currency": currency}


def act(day, kind, sub, amount, **kw):
    return dict({"account_id": "AB1", "effective_date": day, "activity_type": kind, "activity_sub_type": sub,
                 "net_cash_amount": str(amount), "currency": "CAD", "description": "", "name": "", "symbol": ""}, **kw)


def rows(ledgers=None, spending=(), rewards=(), acts=(), accounts=(CHQ, CARD, TFSA)):
    return account_rows.rows(list(accounts), ledgers or {}, list(spending), list(rewards), list(acts), "CAD")


class EachOnce(unittest.TestCase):
    def test_a_debit_purchase_is_read_from_the_ledger_alone(self):
        got = rows({"chq": [led("2026-01-02", -9, "Debit purchase")]}, [buy("2026-01-02", 9, "chq")])
        self.assertEqual([(r["acct"], r["type"], r["amount"]) for r in got], [("chq", "Debit purchase", -9.0)])

    def test_a_card_has_its_purchases_refunds_fees_and_cash_back(self):
        got = rows(spending=[buy("2026-01-01", 20), buy("2026-01-02", -5), buy("2026-01-03", 3, category="Fees")],
                   rewards=[("card", {"date": "2026-01-04", "amount": "7.5", "currency": "CAD", "note": "CASHBACK [V2222/20260110]"})])
        self.assertEqual([(r["type"], r["amount"]) for r in got],
                         [("Purchase", -20.0), ("Refund", 5.0), ("Fee", -3.0), ("Cash back", 7.5)])
        self.assertEqual(got[-1]["desc"], "CASHBACK")

    def test_a_broker_account_that_keeps_a_ledger_has_activities_only_before_it(self):
        cash = dict(TFSA, ledger="cash.csv")
        got = rows({"tfsa": [led("2026-03-01", 10)]}, accounts=(cash,),
                   acts=[act("2026-02-28", "MoneyMovement", "EFT", 5), act("2026-03-01", "MoneyMovement", "EFT", 10)])
        self.assertEqual([(r["date"], r["amount"]) for r in got], [("2026-02-28", 5.0), ("2026-03-01", 10.0)])

    def test_a_row_of_no_account_in_the_register_is_not_shown(self):
        self.assertEqual(rows(spending=[buy("2026-01-01", 20, None)], rewards=[(None, {"date": "2026-01-01"})],
                              acts=[act("2026-01-01", "Interest", "-", 1, account_id="OTHER")]), [])


class WhatARowSays(unittest.TestCase):
    def test_a_trade_names_the_holding_and_keeps_the_brokers_words(self):
        r = rows(acts=[act("2026-01-01", "Trade", "BUY", -100, name="A Fund", symbol="ABC",
                           description="ABC - A Fund: Bought 2 shares (executed at 2026-01-01)")])[0]
        self.assertEqual((r["desc"], r["type"], r["raw"]), ("A Fund (ABC)", "Buy", "ABC - A Fund: Bought 2 shares"))

    def test_every_kind_of_activity_has_a_word_on_the_page(self):
        import json
        words = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
        kinds = [("Trade", s) for s in ("BUY", "SELL", "FX", "?")] + [("MoneyMovement", s) for s in ("EFT", "TRANSFER", "SPEND")]
        kinds += [(k, "-") for k in ("Dividend", "Interest", "Tax", "Fee", "Correction")]
        said = {account_rows.activity_type({"activity_type": k, "activity_sub_type": s}) for k, s in kinds}
        for t in said | {"Purchase", "Refund", "Cash back"}:
            self.assertIn("ledger.type." + t, words)

    def test_every_type_an_import_or_an_answer_files_has_a_word_too(self):
        # "Payment" was said in English on a page in Chinese (2026-12-31)
        import asks
        import json
        import update
        words = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
        import inspect
        rule = inspect.getsource(update.type_row)
        types = set(re.findall(r'return \(?"([A-Z][A-Za-z ]+)", ', rule)) | set(update.SPENT) | set(asks.INCOMING) | {"Lent"}
        self.assertIn("Government", types)
        for t in types:
            self.assertIn("ledger.type." + t, words)

    def test_an_amount_in_another_currency_says_which(self):
        got = rows(acts=[act("2026-01-01", "Dividend", "-", 2, currency="USD"), act("2026-01-02", "Dividend", "-", 2)])
        self.assertEqual([r.get("cur") for r in got], ["USD", None])

    def test_the_rows_are_by_day_whatever_file_they_came_from(self):
        got = rows({"chq": [led("2026-01-03", 1)]}, [buy("2026-01-02", 9)], acts=[act("2026-01-01", "Interest", "-", 1)])
        self.assertEqual([r["acct"] for r in got], ["tfsa", "card", "chq"])


class ThePage(unittest.TestCase):
    """The account open in the list is the filter (the maintainer, 2026-12-31): there is no second one."""

    def test_the_table_reads_the_open_account_and_has_no_filter_of_its_own(self):
        body = re.search(r"^function renderRows\(.*?^}", PAGE, re.M | re.S).group(0)
        self.assertIn("acctOf(acctOpen)", body)
        self.assertNotIn("pills", body)
        self.assertIn("  renderAcctSide(byKey, factsOf);\n  renderRows();\n", PAGE)

    def test_the_open_account_pressed_again_is_let_go(self):
        self.assertIn("if(acctOpen === tr.dataset.ak) return acctLeave();", PAGE)
        self.assertNotIn("rowsAll", PAGE)          # one way back beside it, on the open account's card
        self.assertIn('on("[data-back]", goBack);', PAGE)

    def test_the_transactions_are_beside_the_list_not_under_it(self):
        # with twenty accounts a table under the list was a screen and a half below the account pressed
        beside = PAGE.split('id="acctBeside"', 1)[1].split("</section>", 1)[0]
        self.assertLess(beside.index('id="acctSide"'), beside.index('id="secRows"'))
        self.assertLess(beside.index('id="rowsMore"'), beside.index('id="secGaps"'))
        self.assertRegex(PAGE, r"\.acct-beside\{[^}]*position:sticky[^}]*overflow-y:auto")

    def test_they_leave_while_something_is_asked_about_the_account(self):
        body = re.search(r"^function renderRows\(.*?^}", PAGE, re.M | re.S).group(0)
        self.assertIn("const asking = acctAsk || roleAsk || nmAsk || addAsk;", body)
        self.assertIn("|| !!asking ||", body)


if __name__ == "__main__":
    unittest.main()
