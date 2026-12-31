"""wizard.py — what the setup's answers become. One rule here: an early-retirement question the
user skips is "no for now" (PRODUCT.md), written down, so the page does not read "never asked"
and show FIRE to anyone with money invested, and the first import does not ask again. And a setup
with no account stops before anything is written, saying why in words, never an exit code.
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401
import wizard


class Goal(unittest.TestCase):
    def fire(self, goal):
        return wizard.merge({"accounts": []}, {"goal": goal}, "2026-11-12")["plan"]["fire"]

    def test_yes_is_yes(self):
        self.assertEqual(self.fire("yes"), {"goal": True, "asked": "2026-11-12"})

    def test_no_is_no(self):
        self.assertEqual(self.fire("no"), {"goal": False, "asked": "2026-11-12"})

    def test_skipped_is_no_and_says_it_was_skipped(self):
        for g in ("", "skip", None):
            self.assertEqual(self.fire(g), {"goal": False, "asked": "2026-11-12", "skipped": True})


class PlanningSpend(unittest.TestCase):
    """Asked only after a yes: the draft's estimate is nobody's word (issue 231)."""
    def test_skipped_it_is_not_written(self):
        draft = {"accounts": [], "plan": {"planBase": 1100, "everyday": 1500}}
        self.assertNotIn("planBase", wizard.merge(draft, {"goal": "skip", "money": {"everyday": 1500}}, "2026-12-18")["plan"])
        self.assertNotIn("planBase", wizard.merge(draft, {"goal": "no", "money": {"planBase": 1100}}, "2026-12-18")["plan"])
        self.assertEqual(wizard.merge(draft, {"goal": "yes", "money": {"planBase": 3200}}, "2026-12-18")["plan"]["planBase"], 3200)


class ImportDay(unittest.TestCase):
    """The same files give the same day through either door (issue 232)."""
    def test_it_is_the_day_after_the_last_statement_closes(self):
        draft = {"accounts": [{"doc": {"closes": 5}}, {"doc": {"closes": 20}}, {"doc": {"closes": "any time"}}, {}], "importDay": 1}
        self.assertEqual(wizard.merge(draft, {"goal": "no"}, "2026-12-18")["importDay"], 21)
        self.assertEqual(wizard.screens(draft, "2026-12-18")["day"]["suggest"], 21)
        self.assertEqual(wizard.merge(draft, {"goal": "no", "importDay": 9}, "2026-12-18")["importDay"], 9)
        self.assertEqual(wizard.merge({"accounts": []}, {"goal": "no"}, "2026-12-18")["importDay"], 1)


class NeverImported(unittest.TestCase):
    """A file with nothing in it to import goes to the Trash with the first import: it is not
    promised to the monthly import as one to name (issue 224)."""
    def test_it_is_told_apart_from_one_to_name(self):
        import propose
        with tempfile.TemporaryDirectory() as d:
            box = os.path.join(d, "inbox"); os.makedirs(box)
            with open(os.path.join(box, "notes.csv"), "w", encoding="utf-8") as fh:
                fh.write("a,b\n1,2\n")
            draft = propose.run(d, say=None)["draft"]
        self.assertEqual([(x["file"], x["what"]) for x in draft["_told"]], [("notes.csv", "never")])
        self.assertEqual([x for x in wizard.screens(draft, "2026-12-18")["later"] if x["id"] == "files"], [])


class NotMine(unittest.TestCase):
    """An account on a broker's export can be said to be someone else's money: it goes to
    notOwned and stays in the draft, so the export's document survives (scaffold.py drops it)."""
    def draft(self):
        return {"accounts": [
            {"inst": "BMO", "name": "Chequing", "kind": "Chequing", "id": "…471", "doc": {"into": "chq.csv"}},
            {"inst": "WS", "name": "TFSA", "kind": "TFSA", "id": "HQ1", "doc": {"key": "Holdings", "into": "holdings_latest.csv"}},
            {"inst": "WS", "name": "RRSP", "kind": "RRSP", "id": "HQ2", "doc": {"key": "Activities", "into": "broker_activities.csv"}}]}

    def test_only_an_account_on_a_shared_export_can_be_disowned(self):
        chq, tfsa, rrsp = self.draft()["accounts"]
        self.assertFalse(wizard.can_disown(chq))       # its own statement would arrive every month
        self.assertTrue(wizard.can_disown(tfsa))
        self.assertTrue(wizard.can_disown(rrsp))
        self.assertFalse(wizard.can_disown({"kind": "TFSA", "id": "—"}))   # no number to know it by

    def test_not_mine_is_named_in_notowned_and_keeps_its_row(self):
        a = wizard.merge(self.draft(), {"goal": "no", "accounts": [{"i": 2, "role": "not-mine"}]}, "2026-11-12")
        self.assertEqual([x["id"] for x in a["notOwned"]], ["HQ2"])
        self.assertEqual(len(a["accounts"]), 3)        # the row carries the Activities document

    def test_a_bank_account_asked_to_be_not_mine_stays_mine(self):
        a = wizard.merge(self.draft(), {"goal": "no", "accounts": [{"i": 0, "role": "not-mine"}]}, "2026-11-12")
        self.assertNotIn("notOwned", a)


class NoAccounts(unittest.TestCase):
    """A screenshot alone in inbox/ drafts no account. The build used to reach the scaffold and
    end on "the scaffold refused: 1" (2026-11-29); it stops first, names the refusal for the
    panel, and writes nothing."""
    def apply(self, root, draft, run=None):
        with mock.patch.object(wizard, "is_demo", return_value=True), \
             mock.patch.object(wizard, "inbox_files", return_value=["screenshot.png"]), \
             mock.patch.object(wizard.propose, "run", return_value={"draft": draft}), \
             mock.patch.object(wizard.scaffold, "run", side_effect=run or AssertionError("scaffold reached")), \
             contextlib.redirect_stdout(io.StringIO()):
            return wizard.apply(root, {"user": "Test User", "goal": "no"}, write=True)

    def test_no_account_stops_before_writing_and_says_why(self):
        with tempfile.TemporaryDirectory() as root:
            r = self.apply(root, {"accounts": [], "_open": []})
            self.assertEqual(r["rc"], 1)
            self.assertEqual(r["refused"], "no_accounts")
            self.assertFalse(r["written"])
            self.assertEqual(os.listdir(root), [])                 # no answers file, nothing else
            why = [l for l in r["lines"] if "✗" in l]
            self.assertEqual(len(why), 1)
            self.assertIn("no account", why[0])

    def test_an_account_added_by_hand_is_enough(self):
        with tempfile.TemporaryDirectory() as root:
            ran = []
            def run(*a, **k):
                ran.append(1)
                return {"rc": 1, "lines": []}
            with mock.patch.object(wizard, "is_demo", return_value=True), \
                 mock.patch.object(wizard, "inbox_files", return_value=["screenshot.png"]), \
                 mock.patch.object(wizard.propose, "run", return_value={"draft": {"accounts": []}}), \
                 mock.patch.object(wizard.scaffold, "run", side_effect=run):
                r = wizard.apply(root, {"user": "Test User", "goal": "no",
                                        "added": [{"inst": "Bank", "name": "Chequing", "kind": "Chequing", "balance": "10"}]},
                                 write=True)
            self.assertEqual(ran, [1])
            self.assertNotIn("refused", r)

    def test_a_scaffold_refusal_carries_its_sentence_not_its_exit_code(self):
        def refuse(*a, **k):
            wizard.scaffold.die("account #1 has no 'kind'")
        with tempfile.TemporaryDirectory() as root:
            r = self.apply(root, {"accounts": [{"inst": "Bank", "name": "Chequing", "kind": "Chequing"}]}, run=refuse)
            self.assertEqual(r["rc"], 1)
            why = [l for l in r["lines"] if "✗" in l]
            self.assertEqual(why, ["  ✗ the scaffold refused: account #1 has no 'kind'"])

    def test_die_is_still_exit_code_1(self):
        # the setup skill runs scaffold.py as a script and reads its exit code
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            wizard.scaffold.die("anything")
        self.assertEqual(cm.exception.code, 1)


class Later(unittest.TestCase):
    """The last screen lists under "You can add these later" only what the app can add later
    (2026-12-08): a file nobody could name. The rest of the open questions are the chat's."""
    def test_only_a_file_nobody_could_name_is_listed(self):
        draft = {"accounts": [], "_open": [{"id": "foreign", "q": "f"}, {"id": "counterparty", "q": "c"},
                                           {"id": "buckets", "q": "b"}, {"id": "files", "q": "x"},
                                           {"id": "csv:a.csv", "q": "y"}, {"id": "born", "q": "z"}]}
        self.assertEqual([x["id"] for x in wizard.screens(draft, "2026-12-08")["later"]], ["files", "csv:a.csv"])


class Added(unittest.TestCase):
    """An account added by hand (2026-11-29, setup with no statement): its role is kept, a blank
    balance stays unknown, a home can be added, and the scaffold — not the wizard — decides where
    its balance lives."""
    def merge(self, row):
        return wizard.merge({"accounts": []}, {"goal": "no", "added": [row]}, "2026-11-29")["accounts"][0]

    def test_the_role_is_kept(self):
        a = self.merge({"inst": "Bank", "name": "Fund", "kind": "Savings", "role": "set-aside", "balance": "5"})
        self.assertEqual((a["role"], a["reach"]), ("set-aside", "spoken"))

    def test_a_blank_balance_is_none_and_undated(self):
        a = self.merge({"inst": "Bank", "name": "Savings", "kind": "Savings", "balance": ""})
        self.assertIsNone(a["balance"])
        self.assertNotIn("asof", a)

    def test_a_home_can_be_added(self):
        a = self.merge({"inst": "Home", "name": "House", "kind": "Property", "balance": "500,000"})
        self.assertEqual((a["kind"], a["balance"], a["role"], a["reach"]), ("Property", 500000.0, "none", "locked"))
        self.assertIn("Property", wizard.screens({"accounts": []}, "2026-11-29")["accounts"]["kinds"])

    def test_no_src_is_set_and_a_card_has_no_role(self):
        a = self.merge({"inst": "Bank", "name": "Card", "kind": "Credit card", "balance": "120"})
        self.assertNotIn("src", a)
        self.assertNotIn("role", a)
        self.assertEqual(a["balance"], -120.0)


class Blocking(unittest.TestCase):
    """What stops the first screen (2026-11-29, setup with no statement): an old Python always;
    the PDF reader missing only when a PDF waits to be read. An empty inbox stops nothing."""
    def blocking(self, files, py=True, pdf=True):
        chk = {"python": {"ok": py}, "pdf": {"ok": pdf}}
        with mock.patch.object(wizard.ready, "check", return_value=chk), \
             mock.patch.object(wizard, "inbox_files", return_value=files):
            return wizard.blocking("/nowhere")

    def test_no_file_stops_nothing(self):
        self.assertEqual(self.blocking([]), [])

    def test_no_pdf_reader_stops_only_a_pdf(self):
        self.assertEqual(self.blocking([], pdf=False), [])
        self.assertEqual(self.blocking(["download.ofx"], pdf=False), [])
        self.assertEqual(self.blocking(["Statement.PDF"], pdf=False), ["pdf"])

    def test_an_old_python_always_stops(self):
        self.assertEqual(self.blocking([], py=False), ["python"])

    def test_no_inbox_still_drafts(self):
        with tempfile.TemporaryDirectory() as root:
            d = wizard.draft_of(root)
            self.assertEqual(d["accounts"], [])
            self.assertTrue(wizard.screens(d, "2026-11-29")["accounts"]["roles"])


if __name__ == "__main__":
    unittest.main()


class ChatOnly(unittest.TestCase):
    """The setup skill asks the wizard's screens in chat and builds through merge, and a few
    things only the chat asks — money abroad, the holding groups, someone repaying a loan, an
    account added with its own statement or bank-download map — are carried into the answers
    file as given (2026-12-14). The app never sends them, and without them nothing changes."""
    DRAFT = {"accounts": [{"inst": "BMO", "name": "Chequing", "kind": "Chequing", "id": "…471"},
                          {"inst": "BMO", "name": "Mortgage", "kind": "Mortgage", "id": "…9"}]}

    def test_the_sections_are_carried_as_given(self):
        ans = {"goal": "no",
               "rules": {"buckets": [{"key": "eq", "name": "Stocks", "symbols": ["VEQT"], "target": [70, 80]}]},
               "foreign": {"currency": "CNY", "symbol": "¥", "label": "China", "cadPerUnit": 0.19, "accounts": []},
               "counterparty": {"name": "Sam", "ledger": "sam.csv"}}
        a = wizard.merge(self.DRAFT, ans, "2026-12-14")
        for k in ("rules", "foreign", "counterparty"):
            self.assertEqual(a[k], ans[k])

    def test_what_the_app_sends_is_unchanged_without_them(self):
        a = wizard.merge(self.DRAFT, {"goal": "no"}, "2026-12-14")
        for k in ("rules", "foreign", "counterparty"):
            self.assertNotIn(k, a)
        self.assertNotIn("against", a["accounts"][1])

    def test_an_added_account_keeps_its_document_and_currency(self):
        doc = {"file": "EQ <date>.csv", "parser": "csv", "csv": {"header": True, "date": "Date"}}
        a = wizard.merge(self.DRAFT, {"goal": "no", "added": [
            {"inst": "EQ Bank", "name": "Savings", "kind": "Savings", "balance": "5400", "cur": "USD", "doc": doc},
            {"inst": "ICBC", "name": "Savings", "kind": "Savings", "balance": "52000", "cur": "CNY", "src": "foreign.json"}]},
            "2026-12-14")
        eq, icbc = a["accounts"][2], a["accounts"][3]
        self.assertEqual((eq["cur"], eq["doc"]), ("USD", doc))
        self.assertEqual(icbc["reach"], "abroad")      # the axes follow the source it was given

    def test_a_debt_on_an_asset_and_the_payment_that_repays_it(self):
        a = wizard.merge(self.DRAFT, {"goal": "no", "accounts": [{"i": 1, "against": "home"}],
                                      "money": {"committed": [{"name": "Mortgage", "amount": "1800", "pays": "mortgage-9"}]}},
                         "2026-12-14")
        self.assertEqual(a["accounts"][1]["against"], "home")
        self.assertEqual(a["plan"]["committed"][0]["pays"], "mortgage-9")


class KeptByAccount(unittest.TestCase):
    """What the user changes on a row of the accounts screen is kept by the account (keyOf), as
    Build reads it: the role moved there on 2026-12-04, the currency beside it stayed by row and a
    USD bank download was built as CAD (2026-12-16, #213)."""

    def test_no_choice_on_the_screen_is_kept_by_row(self):
        import re
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "setup.html"), encoding="utf-8").read()
        self.assertNotIn("A.accounts[r.i]", page)
        self.assertIn("(A.accounts[keyOf(r)] = A.accounts[keyOf(r)] || {i: r.i}).cur = cs.value", page)
        # Build sends what is kept by account, and nothing else
        self.assertTrue(re.search(r"accounts: scr\.accounts\.rows\.map\(function\(r\)\{ var a = A\.accounts\[keyOf\(r\)\]", page))


class Unfinished(unittest.TestCase):
    """A build that stops after the scaffold has written leaves the folder the setup's, to run
    again (2026-12-16: the scaffold's profile said "set up" at once, and a rebuild that failed
    left a half-built folder the setup refused and the app opened the monthly panel over)."""

    def apply(self, root, rebuild_rc, seen, demo):
        import sys as _sys
        def scaffold_run(root_, answers=None, write=False, force=False, say=None):
            seen.append(force)
            os.makedirs(os.path.join(root_, "findata", "register"), exist_ok=True)
            with open(wizard.layout.path(root_, "profile.json"), "w", encoding="utf-8") as fh:
                json.dump({"user": "Test User", "schema": 31}, fh)            # what the scaffold writes: no demo
            return {"rc": 0, "lines": []}
        fake = mock.Mock(); fake.run.return_value = {"rc": rebuild_rc, "lines": []}
        with mock.patch.object(wizard.scaffold, "is_demo", return_value=demo), \
             mock.patch.object(wizard, "inbox_files", return_value=[]), \
             mock.patch.object(wizard.propose, "run", return_value={"draft": {"accounts": []}}), \
             mock.patch.object(wizard.scaffold, "run", side_effect=scaffold_run), \
             mock.patch.dict(_sys.modules, {"rebuild": fake}), \
             contextlib.redirect_stdout(io.StringIO()):
            return wizard.apply(root, {"user": "Test User", "goal": "no",
                                       "added": [{"inst": "Bank", "name": "Chequing", "kind": "Chequing", "balance": "10"}]},
                                write=True)

    def test_a_failed_build_can_be_run_again_and_a_finished_one_cannot(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "findata", "register"))
            with open(wizard.layout.path(root, "profile.json"), "w", encoding="utf-8") as fh:
                json.dump({"demo": True}, fh)
            seen = []
            r = self.apply(root, 1, seen, demo=True)                # the demo's folder, the rebuild fails
            self.assertEqual(r["rc"], 1)
            self.assertTrue(wizard.setup_pending(root))
            self.assertTrue(wizard.is_demo(root))                  # the app opens the setup again
            r = self.apply(root, 0, seen, demo=False)              # no longer the demo, run again over its own ledgers
            self.assertEqual(r["rc"], 0)
            self.assertEqual(seen, [False, True])
            self.assertFalse(wizard.setup_pending(root))
            self.assertFalse(wizard.is_demo(root))
