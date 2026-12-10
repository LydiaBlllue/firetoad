"""scaffold.py — what the setup's answers become in findata/. One rule here (2026-11-29, setup
with no statement): a balance is a statement's only when a file covers the account. What no file
covers is the user's word — `value` stated — and a balance left blank is unknown (null), never 0.
"""
import json
import unittest

import _paths  # noqa: F401
import layout
import rebuild
import scaffold

TODAY = "2026-11-29"


def build(accounts):
    out = scaffold.build({"user": "Test User", "accounts": accounts}, TODAY)
    reg = json.loads(out[layout.rel("accounts.json")])
    banks = json.loads(out[layout.rel("banks.json")])
    return out, {a["key"]: a for a in reg["accounts"]}, reg, banks


def covered_chequing():
    return {"inst": "Bank", "name": "Chequing", "kind": "Chequing", "id": "…123", "balance": 10.0,
            "ledger": "chequing.csv", "feeds": "Spending",
            "doc": {"key": "Chequing 123", "file": "<statement>.pdf", "into": "chequing.csv"}}


class Typed(unittest.TestCase):
    def test_an_account_no_file_covers_is_stated(self):
        _, acc, _, banks = build([{"inst": "Bank", "name": "Savings", "kind": "Savings", "balance": 50.0}])
        a = acc["bank-savings"]
        self.assertEqual((a["src"], a["value"]), ("banks.json", "stated"))
        self.assertEqual(a["asof"], TODAY)
        self.assertEqual(banks["assets"][0]["balance"], 50.0)

    def test_an_account_a_file_covers_is_a_statement(self):
        _, acc, reg, _ = build([covered_chequing()])
        a = acc["bank-chequing"]
        self.assertEqual((a["src"], a["value"]), ("banks.json", "statement"))
        self.assertEqual(reg["documents"][0]["covers"], ["bank-chequing"])

    def test_a_blank_balance_is_null_not_zero(self):
        _, acc, _, banks = build([{"inst": "Bank", "name": "Card", "kind": "Credit card"},
                                  {"inst": "Bank", "name": "Savings", "kind": "Savings"}])
        self.assertIsNone(banks["debts"][0]["balance"])
        self.assertIsNone(banks["assets"][0]["balance"])
        self.assertIsNone(banks["assets"][0]["asof"])          # no balance, no date: the panel asks
        self.assertIsNone(acc["bank-savings"]["balance"])
        self.assertIsNone(acc["bank-savings"]["asof"])

    def test_a_typed_tfsa_keeps_its_balance_with_no_source_file(self):
        out, acc, _, _ = build([{"inst": "Broker", "name": "TFSA", "kind": "TFSA", "balance": 1000.0}])
        a = acc["broker-tfsa"]
        self.assertEqual((a["src"], a["value"], a["balance"], a["asof"]), ("none", "stated", 1000.0, TODAY))
        self.assertEqual((a["role"], a["reach"]), ("grow", "today"))
        self.assertNotIn("statedBalance", a)
        # no export is owed for it, so no empty export is written to read as "everything sold"
        self.assertNotIn(layout.rel("holdings_latest.csv"), out)
        # and no exchange rate nobody gave: the table of rates is there, empty
        self.assertEqual(json.loads(out[layout.rel("rates.json")])["rates"], {})

    def test_an_exported_tfsa_still_reads_the_export(self):
        out, acc, _, _ = build([{"inst": "Broker", "name": "TFSA", "kind": "TFSA", "id": "HQ1", "balance": 1000.0,
                                 "doc": {"key": "Holdings", "file": "holdings-report-*.csv", "into": "holdings_latest.csv"}}])
        a = acc["broker-tfsa"]
        self.assertEqual((a["src"], a["value"], a["balance"]), ("holdings_latest.csv", "export", None))
        self.assertIn(layout.rel("holdings_latest.csv"), out)

    def test_a_home_is_stated(self):
        _, acc, _, _ = build([{"inst": "Home", "name": "House", "kind": "Property", "balance": 500000.0}])
        a = acc["home-house"]
        self.assertEqual((a["src"], a["value"], a["role"], a["reach"]), ("none", "stated", "none", "locked"))

    def test_the_schema_is_the_tools_with_a_home_currency(self):
        out, _, _, _ = build([covered_chequing()])
        prof = json.loads(out[layout.rel("profile.json")])
        self.assertEqual((prof["schema"], prof["home"]), (rebuild.SCHEMA, "CAD"))


if __name__ == "__main__":
    unittest.main()
