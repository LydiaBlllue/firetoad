"""add_account.py — a statement for an account the register does not know (2026-11-29, setup with
no statement). An account typed at setup is offered as the statement's account and becomes it in
place, on the user's word: one row, one banks.json line, the document covering its key, the tags
the import files by. A statement that prints no number is no longer a new account every time,
and a new account never takes a key already in use.
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401
import layout
import scaffold
import add_account as A

TODAY = "2026-11-29"


def typed(inst="Bank", name="Everyday", kind="Chequing", bal=100.0, **kw):
    return dict({"inst": inst, "name": name, "kind": kind, "balance": bal}, **kw)


def drafted(inst="Bank", name="Chequing 4471", kind="Chequing", id_="…4471", bal=500.0):
    """An account the way propose.py drafts it from a statement."""
    card = kind in scaffold.DEBT_KINDS
    led = None if card else "bank_chequing_4471.csv"
    acc = {"inst": inst, "name": name, "kind": kind, "id": id_, "cur": "CAD", "balance": bal, "asof": "2026-09-05",
           "feeds": "Spending" if card else "Cash flow",
           "doc": {"file": "Statement-4471 <date>.pdf", "closes": 5, "from": "2026-09", "parser": "bmo_banking",
                   "into": "spending.csv" if card else led, "reconcile": "opening + in - out = closing"}}
    if led:
        acc["ledger"] = led
    return acc


def workspace(accounts):
    """A folder set up from typed accounts alone, as the scaffold writes it."""
    root = tempfile.mkdtemp()
    for path, text in scaffold.build({"user": "Test User", "accounts": accounts}, TODAY).items():
        os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
        open(os.path.join(root, path), "w", encoding="utf-8").write(text)
    os.makedirs(os.path.join(root, "inbox"))
    open(os.path.join(root, "inbox", "Statement-4471 2026-09-05.pdf"), "wb").write(b"%PDF")
    return root


def reg_of(root):
    return json.load(open(layout.path(root, "accounts.json"), encoding="utf-8"))


def docs(reg):
    """The register's documents but the pay stub's, which every register has (schema 26)."""
    return [d for d in reg["documents"] if d.get("parser") != "paystub"]


class Candidates(unittest.TestCase):
    def reg(self, *accounts):
        return json.loads(scaffold.build({"user": "T", "accounts": list(accounts)}, TODAY)[layout.rel("accounts.json")])

    def test_the_same_bank_and_kind_is_a_candidate(self):
        reg = self.reg(typed(inst="BMO"), typed(inst="BMO", name="Card", kind="Credit card", bal=-5.0),
                       typed(inst="RBC", name="Other"))
        got = [r["name"] for r in A.candidates(drafted(inst="BMO"), reg)]
        self.assertEqual(got, ["Everyday", "Other"])        # not the card; the same bank first

    def test_a_bank_written_another_way_is_still_a_candidate(self):
        # 2026-12-16: typed "Royal Bank", printed "RBC" — no candidate, so a second account
        reg = self.reg(typed(inst="Royal Bank"))
        self.assertEqual([r["name"] for r in A.candidates(drafted(inst="RBC"), reg)], ["Everyday"])

    def test_another_currency_is_not_a_candidate(self):
        reg = self.reg(dict(typed(inst="BMO"), cur="USD"))
        self.assertEqual(A.candidates(dict(drafted(inst="BMO"), cur="CAD"), reg), [])

    def test_a_card_matches_a_card(self):
        reg = self.reg(typed(inst="BMO"), typed(inst="BMO", name="Card", kind="Credit card", bal=-5.0))
        got = [r["name"] for r in A.candidates(drafted(inst="BMO", kind="Credit card", name="Mastercard"), reg)]
        self.assertEqual(got, ["Card"])

    def test_a_typed_number_has_to_agree(self):
        reg = self.reg(typed(inst="BMO", id="…9999"))
        self.assertEqual(A.candidates(drafted(inst="BMO"), reg), [])
        reg = self.reg(typed(inst="BMO", id="…4471"))
        self.assertEqual(len(A.candidates(drafted(inst="BMO"), reg)), 1)

    def test_an_ofx_download_matches_by_kind_alone(self):
        reg = self.reg(typed(inst="Any bank"))
        self.assertEqual(len(A.candidates(drafted(inst="OFX"), reg)), 1)

    def test_a_home_and_a_covered_account_are_never_candidates(self):
        reg = self.reg(typed(inst="Home", name="House", kind="Property", bal=1.0))
        self.assertEqual(A.typed_rows(reg), [])
        reg = self.reg(dict(drafted(inst="BMO"), doc=dict(drafted()["doc"], key="Chequing 4471")))
        self.assertEqual(A.typed_rows(reg), [])


class Known(unittest.TestCase):
    def test_a_statement_with_no_number_is_known_by_its_document(self):
        reg = {"accounts": [{"key": "k", "id": "—"}],
               "documents": [{"key": "Download", "file": "export.csv", "parser": "csv", "covers": ["k"]}]}
        x = {"id": "—", "doc": {"file": "export.csv", "parser": "csv"}}
        self.assertIsNotNone(A.known(x, reg))
        x2 = {"id": "—", "doc": {"file": "other.csv", "parser": "csv"}}
        self.assertIsNone(A.known(x2, reg))

    def test_the_last_four_digits_only_when_both_have_digits(self):
        reg = {"accounts": [{"key": "k", "id": "—"}], "documents": []}
        self.assertIsNone(A.known({"id": "…4471", "doc": {}}, reg))
        reg = {"accounts": [{"key": "k", "id": "…1234 4471"}], "documents": []}
        self.assertIsNotNone(A.known({"id": "…4471", "doc": {}}, reg))


class Write(unittest.TestCase):
    def run_it(self, root, choice, draft):
        with mock.patch.object(A, "draft_of", return_value={"accounts": [draft]}), \
             mock.patch("update.run", return_value={"rc": 0, "lines": []}), \
             contextlib.redirect_stdout(io.StringIO()):
            return A.run(root, file="Statement-4471 2026-09-05.pdf", choice=choice, write=True)

    def test_without_a_choice_a_candidate_is_never_written(self):
        root = workspace([typed(inst="BMO")])
        with mock.patch.object(A, "draft_of", return_value={"accounts": [drafted(inst="BMO")]}), \
             contextlib.redirect_stdout(io.StringIO()):
            r = A.run(root, write=True)
        self.assertEqual(r["rc"], 1)
        self.assertFalse(r["written"])
        self.assertEqual(len(r["found"][0]["candidates"]), 1)
        self.assertEqual(len(docs(reg_of(root))), 0)

    def test_attach_makes_the_typed_row_the_statements(self):
        root = workspace([typed(inst="BMO")])
        key = reg_of(root)["accounts"][0]["key"]
        r = self.run_it(root, "attach:" + key, drafted(inst="BMO"))
        self.assertEqual((r["rc"], r["done"], r["key"]), (0, "attached", key))
        self.assertEqual(r["before"], {"balance": 100.0, "asof": TODAY})
        reg = reg_of(root)
        self.assertEqual(len(reg["accounts"]), 1)            # attached, not added beside it
        a = reg["accounts"][0]
        self.assertEqual((a["key"], a["name"], a["role"], a["reach"]), (key, "Everyday", "buffer", "today"))
        self.assertEqual((a["src"], a["value"], a["id"], a["ledger"]), ("banks.json", "statement", "…4471", "bank_chequing_4471.csv"))
        self.assertTrue(a["stmtTag"] and a["spendTag"])
        self.assertIsNone(a["asof"])                          # the statement's balance wins, older or not
        self.assertEqual(len(docs(reg)), 1)
        self.assertEqual(docs(reg)[0]["covers"], [key])
        banks = json.load(open(layout.path(root, "banks.json"), encoding="utf-8"))
        self.assertEqual([x["account"] for x in banks["assets"]], ["Everyday"])
        self.assertIsNone(banks["assets"][0]["asof"])
        filed = json.load(open(layout.path(root, "filings.json"), encoding="utf-8"))["filed"]
        self.assertIn(docs(reg)[0]["key"], filed)
        self.assertTrue(os.path.exists(layout.path(root, "bank_chequing_4471.csv")))
        # the import finds the account by the statement's own number
        import update
        ws = update.Workspace(root)
        self.assertEqual(ws.account_for(docs(reg)[0], "4471")["key"], key)
        self.assertEqual(ws.doc_for_account(key)["key"], docs(reg)[0]["key"])

    def test_a_card_attached_files_its_spending_under_its_tag(self):
        root = workspace([typed(inst="BMO", name="Visa", kind="Credit card", bal=-50.0)])
        key = reg_of(root)["accounts"][0]["key"]
        self.run_it(root, "attach:" + key, drafted(inst="BMO", kind="Credit card", name="Mastercard"))
        a = reg_of(root)["accounts"][0]
        self.assertEqual((a["side"], a["value"]), ("liability", "statement"))
        self.assertTrue(a["spendTag"])
        self.assertEqual(docs(reg_of(root))[0]["into"], "spending.csv")

    def test_new_never_takes_a_key_in_use(self):
        root = workspace([typed(inst="Bank", name="Chequing 4471")])
        r = self.run_it(root, "new", drafted(inst="Bank"))
        keys = [a["key"] for a in reg_of(root)["accounts"]]
        self.assertEqual(r["done"], "added")
        self.assertEqual(len(keys), 2)
        self.assertEqual(len(set(keys)), 2)
        self.assertEqual(docs(reg_of(root))[0]["covers"], [r["key"]])

    def test_attach_refuses_an_account_the_statement_could_not_be(self):
        # 2026-12-16: a card's statement attached to a typed chequing account kept its side
        root = workspace([typed(inst="BMO")])
        r = self.run_it(root, "attach:" + reg_of(root)["accounts"][0]["key"],
                        drafted(inst="BMO", kind="Credit card", name="Mastercard"))
        self.assertEqual(r["rc"], 1)
        self.assertEqual(len(docs(reg_of(root))), 0)

    def test_attach_refuses_a_row_that_is_not_typed(self):
        root = workspace([typed(inst="BMO")])
        r = self.run_it(root, "attach:nope", drafted(inst="BMO"))
        self.assertEqual(r["rc"], 1)
        self.assertEqual(len(docs(reg_of(root))), 0)


if __name__ == "__main__":
    unittest.main()
