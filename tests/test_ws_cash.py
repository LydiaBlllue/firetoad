"""A broker's cash accounts, in their own download (2026-12-14). Wealthsimple split its activity
export in three — investing, cash, credit card — and the cash accounts' rows left the activity
export. Four rules follow, each pinned here:

- the cash download is read: every account in it, only the rows that happened, in the broker's
  own words (csv_bank, wealthsimple_cash; update.type_row);
- an account's first download, with no balance ever known, starts the books at the balance the
  app shows (update.csv_fit_part);
- what went into the broker each month is read where the deposit lands, from the cash account's
  ledger once it keeps one, and never twice (deposits.py);
- a column the broker adds to its activity export is kept, never a reason to stop
  (update.merge_activities); and a broker's export is offered only for a file with its columns
  (identify.fits), the accounts it lists without a balance still waiting for a file of their own
  (add_account.typed_rows).
"""
import csv
import os
import tempfile
import types
import unittest

import _paths  # noqa: F401
import add_account
import sys
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import broker
import deposits
import layout
import identify
import update
from parsers import csv_bank

CASH = """transaction_date,transaction_time,account_number,account_name,account_type,transaction_type,transaction_sub_type,status,payee,payee_email,amount,currency,notes,tags
2026-09-18,12:56:57,WK5ABC842USD,US dollars,USD chequing,Deposit,Eft,Completed,,,500.00,USD,,
2026-10-01,00:00:00,WK5ABC842USD,US dollars,USD chequing,Interest,,Completed,,,1.25,USD,,
2026-09-21,04:00:00,11117777,Chequing,Chequing,Internal Transfer,Source,Failed,,,-1000.00,CAD,,
2026-09-21,04:00:00,11117777,Chequing,Chequing,Deposit,Eft Recurring,Completed,,,1000.00,CAD,,
2026-10-05,04:00:00,11117777,Chequing,Chequing,Internal Transfer,Source,Completed,,,-1000.00,CAD,,
2026-10-09,02:27:46,11117777,Chequing,Chequing,Spend,Prepaid,Completed,Corner Bakery,,-9.75,CAD,,
2026-11-17,05:04:49,11117777,Chequing,Chequing,Prepaid Card,Purchase,Completed,PAPER SHOP,,-12.00,CAD,,
"""


def cash_file():
    p = os.path.join(tempfile.mkdtemp(), "chequing-activities-2026-12-14.csv")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(CASH)
    return p


class TheCashDownload(unittest.TestCase):
    def setUp(self):
        self.path = cash_file()
        self.res = csv_bank.parse(self.path, csv_bank.spec_of(csv_bank.detect(self.path)))

    def test_it_is_known_by_its_columns(self):
        self.assertEqual(csv_bank.detect(self.path), "wealthsimple_cash")

    def test_each_account_is_its_own_by_its_number(self):
        got = {p["account"]: len(p["rows"]) for p in self.res["accounts"]}
        self.assertEqual(got, {"5842": 2, "7777": 4})
        self.assertTrue(all(p["kind"] == "Chequing" for p in self.res["accounts"]))

    def test_a_row_that_failed_is_not_read(self):
        cad = next(p for p in self.res["accounts"] if p["account"] == "7777")
        self.assertEqual(round(sum(r["amount"] for r in cad["rows"]), 2), -21.75)
        self.assertNotIn(("2026-09-21", -1000.0), [(r["date"], r["amount"]) for r in cad["rows"]])

    def test_the_description_is_the_brokers_words_then_the_payee(self):
        cad = next(p for p in self.res["accounts"] if p["account"] == "7777")
        self.assertIn("Spend Prepaid Corner Bakery", [r["description"] for r in cad["rows"]])
        self.assertIn("Deposit Eft Recurring", [r["description"] for r in cad["rows"]])

    def test_with_no_balance_column_it_asks_for_the_apps(self):
        self.assertTrue(self.res["reconcile"]["needs_balance"])


def ws_named(broker="Wealthsimple"):
    return types.SimpleNamespace(user="EMMA ROY", broker=broker, cp=None, cp_rows=[], loans=[], rent=[], cards=[],
                                 bank_accts=[], senders=[])


class ItsWords(unittest.TestCase):
    def typed(self, desc, amt):
        return update.type_row(ws_named(), {}, desc, amt, "2026-10-09")

    def test_a_purchase_on_the_cash_card_is_spending_at_its_merchant(self):
        for desc in ("Spend Prepaid Corner Bakery", "Prepaid Card Purchase PAPER SHOP"):
            t, label, _ = self.typed(desc, -12.0)
            self.assertEqual(t, "Debit purchase", desc)
        self.assertEqual(update.merchant_of_debit("Prepaid Card Purchase PAPER SHOP"), "PAPER SHOP")
        self.assertEqual(update.merchant_of_debit("Spend Prepaid Corner Bakery"), "Corner Bakery")

    def test_money_between_the_users_own_accounts_there_is_moved_not_asked(self):
        t, _, ask = self.typed("Internal Transfer Source", -1000.0)
        self.assertEqual((t, ask), ("Transfer", None))

    def test_the_recurring_deposit_from_the_bank_is_a_transfer(self):
        t, _, ask = self.typed("Deposit Eft Recurring", 1000.0)
        self.assertEqual((t, ask), ("Transfer", None))

    def test_a_one_off_deposit_is_left_to_be_asked(self):
        # it could as well be pay: no word of the broker's says whose money it is
        self.assertEqual(self.typed("Deposit Eft", 5000.00)[0], "")


LEDGER_HEAD = "date,description,amount,balance,statement,type,label\n"


class TheFirstDownload(unittest.TestCase):
    def fit(self, balance=None, rows_on_disk=""):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "ws_chq.csv"), "w", encoding="utf-8").write(LEDGER_HEAD + rows_on_disk)
        ws = types.SimpleNamespace(fd=lambda n: os.path.join(d, n), doc_name=lambda doc: "Cash")
        plan = update.Plan()
        plan.stated = {"chq": 500.0}
        acc = {"key": "chq", "name": "Chequing", "side": "asset", "ledger": "ws_chq.csv", "balance": balance}
        part = next(p for p in csv_bank.parse(cash_file(), csv_bank.spec_of("wealthsimple_cash"))["accounts"]
                    if p["account"] == "7777")
        return update.csv_fit_part(ws, plan, {"key": "cash", "into": "ws_chq.csv"}, acc, part), plan

    def test_with_no_balance_ever_known_the_rows_start_where_the_app_balance_says(self):
        res, plan = self.fit()
        self.assertTrue(res["reconcile"]["ok"])
        self.assertEqual(res["opening"], 521.75)              # 500.00 less the -21.75 the rows move
        self.assertEqual(res["closing"], 500.0)
        self.assertTrue(any(j["t"] == "upd.rec.j_first_download" for j in plan.judged_t.values()))

    def test_once_a_balance_is_known_the_rows_are_held_to_it(self):
        res, _ = self.fit(balance=100.0)
        self.assertFalse(res["reconcile"]["ok"])              # 100.00 and -21.75 is not 500.00


def act(day, amt, kind="TFSA", sub="EFT", cur="CAD"):
    return {"effective_date": day, "account_type": kind, "activity_type": "MoneyMovement",
            "activity_sub_type": sub, "currency": cur, "net_cash_amount": str(amt)}


def led(day, desc, amt):
    return {"date": day, "description": desc, "amount": f"{amt:.2f}"}


class InvestedEachMonth(unittest.TestCase):
    def test_with_no_cash_account_every_deposit_counts_where_it_lands(self):
        got = deposits.monthly([act("2026-10-05", 1000), act("2026-10-19", 1000)], [], "CAD", 1000)
        self.assertEqual(got, [{"ym": "2026-10", "amt": 2000.0, "nRule": 2}])

    def test_with_a_cash_account_in_front_only_what_lands_there_counts(self):
        acts = [act("2026-10-05", 1000, "Chequing"), act("2026-10-05", 1000, "TFSA", "TRANSFER")]
        self.assertEqual(deposits.monthly(acts, [], "CAD", 1000), [{"ym": "2026-10", "amt": 1000.0, "nRule": 1}])

    def test_the_cash_accounts_own_ledger_carries_the_months_the_export_no_longer_does(self):
        acts = [act("2026-09-21", 1000, "Chequing"), act("2026-10-05", 1000, "Chequing")]
        ledger = [led("2026-10-05", "Deposit Eft Recurring", 1000), led("2026-11-02", "Deposit Eft Recurring", 1000),
                  led("2026-11-16", "Deposit Eft Recurring", 1000), led("2026-11-30", "Deposit Eft Recurring", 1000),
                  led("2026-11-02", "Internal Transfer Source", -1000)]
        got = {m["ym"]: m["amt"] for m in deposits.monthly(acts, [("Wealthsimple", "CAD", ledger)], "CAD", 1000)}
        # September from the export, before the ledger begins; October once, from the ledger
        self.assertEqual(got, {"2026-09": 1000.0, "2026-10": 1000.0, "2026-11": 3000.0})

    def test_a_cash_account_in_another_currency_is_not_the_plans(self):
        got = deposits.monthly([], [("Wealthsimple", "USD", [led("2026-09-18", "Deposit Eft", 500)])], "CAD", 1000)
        self.assertEqual(got, [])


class AColumnTheBrokerAdds(unittest.TestCase):
    def test_is_kept_and_no_row_is_counted_twice(self):
        d = tempfile.mkdtemp()
        p = layout.path(d, "broker_activities.csv")
        os.makedirs(os.path.dirname(p))
        old = ["effective_date,account_id,net_cash_amount", "2026-10-05,A1,1000", "2026-10-19,A1,1000"]
        open(p, "w", encoding="utf-8").write("\n".join(old) + "\n")
        new = [{"effective_date": "2026-10-19", "account_id": "A1", "account_name": "TFSA", "net_cash_amount": "1000"},
               {"effective_date": "2026-11-02", "account_id": "A1", "account_name": "TFSA", "net_cash_amount": "1000"}]
        self.assertEqual(broker.new_columns(d, new), ["account_name"])
        self.assertEqual(broker.merge_activities(d, new), 1)
        rows = list(csv.DictReader(open(p, encoding="utf-8")))
        self.assertEqual([r["effective_date"] for r in rows], ["2026-10-05", "2026-10-19", "2026-11-02"])
        self.assertEqual([r["account_name"] for r in rows], ["", "", "TFSA"])


class OnlyWhatCouldBeIt(unittest.TestCase):
    ACTIVITIES = {"key": "Activities", "into": "broker_activities.csv", "parser": None}

    def test_a_brokers_export_is_offered_only_for_a_file_with_its_columns(self):
        self.assertFalse(identify.fits(self.ACTIVITIES, cash_file()))
        p = os.path.join(tempfile.mkdtemp(), "activities.csv")
        open(p, "w", encoding="utf-8").write("account_id,account_type,activity_type,net_cash_amount,effective_date\n")
        self.assertTrue(identify.fits(self.ACTIVITIES, p))

    def test_an_account_the_export_lists_without_a_balance_waits_for_its_own_file(self):
        reg = {"accounts": [{"key": "chq", "inst": "Wealthsimple", "kind": "Chequing", "id": "WK1ABCD23CAD",
                             "src": "banks.json", "value": "statement", "balance": None, "role": "buffer"}],
               "documents": [dict(self.ACTIVITIES, covers=["chq"])]}
        self.assertEqual([r["key"] for r in add_account.typed_rows(reg)], ["chq"])
        # the broker's own reference is not the number its download prints: it does not rule it out
        x = {"inst": "Wealthsimple", "kind": "Chequing", "id": "…7777"}
        self.assertEqual([r["key"] for r in add_account.candidates(x, reg)], ["chq"])



class AttachedToTheBrokersAccount(unittest.TestCase):
    """The cash download attached to the account the broker's exports list: the account keeps
    the broker's reference, which those exports go on naming it by, and the download's own number
    is kept beside it (2026-12-14, found testing 1.10.2)."""

    def folder(self):
        import json
        import layout
        root = tempfile.mkdtemp()
        reg = {"accounts": [{"key": "chq", "inst": "Wealthsimple", "name": "Chequing", "kind": "Chequing", "id": "WK1ABCD23CAD",
                             "cur": "CAD", "side": "asset", "src": "banks.json", "value": "statement", "balance": None,
                             "asof": None, "role": "buffer", "reach": "today"}],
               "documents": [{"key": "Activities", "ep": "Wealthsimple", "into": "broker_activities.csv", "covers": ["chq"],
                              "tags": ["WS"]}]}
        p = layout.path(root, "accounts.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(reg, open(p, "w", encoding="utf-8"))
        json.dump({"home": "CAD"}, open(layout.path(root, "profile.json"), "w", encoding="utf-8"))
        layout.ensure(root)
        os.makedirs(os.path.join(root, "inbox"))
        with open(os.path.join(root, "inbox", "chequing-activities-2026-12-14.csv"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(l for l in CASH.splitlines() if "USD" not in l) + "\n")
        return root, p

    def test_it_keeps_the_brokers_reference_and_the_downloads_number_beside_it(self):
        import json
        root, p = self.folder()
        r = add_account.run(root, file="chequing-activities-2026-12-14.csv", choice="attach:chq", write=True)
        self.assertEqual(r["done"], "attached")        # the import after it stops for the balance (below)
        row = json.load(open(p, encoding="utf-8"))["accounts"][0]
        self.assertEqual(row["id"], "WK1ABCD23CAD")
        self.assertTrue(row["downloadId"].endswith("7777"))
        # the broker's exports still name it, and nothing offers it as an account to add
        self.assertEqual(add_account.export_unknown(root, json.load(open(p, encoding="utf-8"))), [])
        self.assertEqual(add_account.known({"id": "…7777"}, json.load(open(p, encoding="utf-8")))["key"], "chq")

    def test_the_import_finds_the_account_by_the_downloads_number(self):
        root, _ = self.folder()
        add_account.run(root, file="chequing-activities-2026-12-14.csv", choice="attach:chq", write=True)
        ws = update.Workspace(root)
        doc = next(d for d in ws.docs if "chq" in d.get("covers", []) and d.get("parser"))
        self.assertEqual(ws.account_for(doc, "7777")["key"], "chq")

    def test_attached_and_not_yet_imported_it_says_so_and_no_balance(self):
        # the import after the attach stops for the balance: attached, nothing imported, no balance
        # to say; the panel says it is imported in the next step (2026-12-15: "says  on ", blank)
        root, _ = self.folder()
        r = add_account.run(root, file="chequing-activities-2026-12-14.csv", choice="attach:chq", write=True)
        self.assertTrue(r["written"])
        self.assertFalse(r["import"]["written"])
        self.assertIsNone(r["after"]["balance"])
        page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "panel", "panel.html"),
                    encoding="utf-8").read()
        self.assertIn("msg.textContent = !(res.import || {}).written || af.balance == null ? fmtS(T.attach_later", page)
        import strings
        for lang in ("en", "zh", "fr"):
            self.assertIn("{name}", strings.S["attach_later"][lang])
            self.assertNotIn("typed", strings.S["attach_done_none"]["en"])

    def test_it_stops_for_the_balance_and_goes_on_once_it_is_said(self):
        root, _ = self.folder()
        add_account.run(root, file="chequing-activities-2026-12-14.csv", choice="attach:chq", write=True)
        r = update.run(root, write=False)
        self.assertEqual([o["t"] for o in r["stopped_t"]], ["s_needs_balance"])
        r = update.run(root, write=False, balance={"chq": 500.0})
        self.assertEqual(r["stopped"], [])


class TheBalanceSaidInTheApp(unittest.TestCase):
    """The panel asks the balance beside the stop that needs it, and the server hands it to the
    import, as the chat's --balance does (2026-12-14)."""

    def test_the_stop_names_the_account_by_its_key(self):
        plan = update.Plan()
        ws = types.SimpleNamespace(fd=lambda n: os.path.join(tempfile.mkdtemp(), n), doc_name=lambda doc: "Cash")
        plan.stated = {}
        acc = {"key": "chq", "name": "Chequing", "side": "asset", "ledger": "ws_chq.csv", "balance": None}
        part = next(p for p in csv_bank.parse(cash_file(), csv_bank.spec_of("wealthsimple_cash"))["accounts"]
                    if p["account"] == "7777")
        self.assertIsNone(update.csv_fit_part(ws, plan, {"key": "cash", "into": "ws_chq.csv"}, acc, part))
        self.assertEqual((plan.stopped_t[0]["t"], plan.stopped_t[0]["key"]), ("s_needs_balance", "chq"))

    def test_the_server_reads_each_amount_and_refuses_what_is_not_one(self):
        import server
        self.assertEqual(server.App._balances({"chq": "$1,234.5"}), {"chq": 1234.5})
        with self.assertRaises(ValueError):
            server.App._balances({"chq": "lots"})
        with self.assertRaises(ValueError):
            server.App._balances(["chq", 5])

    def test_two_balances_said_one_at_a_time_are_both_kept(self):
        # one download, two accounts, a field each: the second said once replaced the first, and
        # the look stopped on whichever was not said, forever (2026-12-15, the 1.11.0 test)
        import server
        from unittest import mock
        app = server.App(tempfile.mkdtemp())
        with mock.patch.object(server.App, "start_job"), mock.patch.object(server.App, "look_fp", return_value=""):
            app.do_import(False, balance={"chq": "500"})
            app.do_import(False, balance={"usd": "501.25"})
        self.assertEqual(app.balance, {"chq": 500.0, "usd": 501.25})
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        self.assertIn("rbox.querySelectorAll('.bal-ask input[data-key]')", page)     # and the page sends both

    def test_an_import_whose_questions_the_page_never_drew_is_refused(self):
        # the look after a balance was drawn without its cards, and Import sent no answers: every
        # question was confirmed with its default, and never asked again (2026-12-15, 1.11.1)
        import server
        from unittest import mock
        app = server.App(tempfile.mkdtemp())
        app.look = {"fp": (), "result": {"questions": {"items": [{"key": "m1"}, {"key": "m2"}]}}}
        with mock.patch.object(server.App, "start_job", return_value=("job", False)) as job:
            with self.assertRaises(server.NotShown):
                app.do_import(True, answers={}, shown=0)
            with self.assertRaises(server.NotShown):
                app.do_import(True, answers={}, shown=1)              # an earlier card, not the look's
            job.assert_not_called()
            app.do_import(True, answers={}, shown=2)              # drawn, and the cards left alone
            app.do_import(True, answers={})                       # a caller that does not say: as before
        self.assertEqual(job.call_count, 2)
        app.look = {"fp": (), "result": {"questions": {"items": []}}}
        with mock.patch.object(server.App, "start_job", return_value=("job", False)):
            app.do_import(True, answers={}, shown=0)              # nothing to ask, nothing refused

    def test_every_look_the_page_starts_draws_its_questions(self):
        # the look the page runs by itself and the one run again with a balance end in one place,
        # which draws the look's questions where the page is (panel.html lookDone, lookCards);
        # an Import the server refuses as NotShown draws them the same way
        import re
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        looks = re.findall(r"start\('/api/import', \{write: false[^}]*\}, T\.dry_hint, (\w+)\)", page)
        self.assertEqual(looks, ["lookDone", "lookDone"], looks)
        self.assertIn("shown: (Q.items || []).length", page)
        self.assertIn("(r.error || {}).type === 'NotShown') { setBusy(false); lookCards(", page)
        self.assertIn("'/api/look/questions?lang='", page)

    def test_the_cards_are_drawn_where_the_page_is(self):
        # 2026-12-16: the page loaded itself again for the server to draw a look's questions, under
        # the open ones it had drawn first, and took the user back to the first card
        import re
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        body = lambda name: re.search(r"function " + name + r"\(.*?\n  \}\n", page, re.S).group(0)
        for name in ("lookDone", "lookCards", "autoDry"):
            self.assertNotIn("goTo(", body(name), name)
            self.assertNotIn("location.reload", body(name), name)
        self.assertNotIn("firetoad-looked", page)
        self.assertIn("function drawDeck()", page)


class TwoAccountsInOneDownload(unittest.TestCase):
    """A cash download with a chequing account and a US-dollar one, both typed at setup with no
    balance: each balance reaches banks.json and the register's copy alike (2026-12-15, the 1.11.0
    test: the USD part, as of a day before the setup's, was written into the register only)."""

    def test_both_balances_reach_banks_json_and_the_register_agrees(self):
        import json
        import shutil
        from unittest import mock
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        for d in ("findata", "templates"):            # the demo's folder, and the two accounts typed at setup
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(root, d))
        row = lambda key, name, cur, id_: {"key": key, "inst": "Wealthsimple", "name": name, "kind": "Chequing", "id": id_,
                                           "cur": cur, "side": "asset", "src": "banks.json", "value": "statement",
                                           "balance": None, "asof": None, "role": "buffer", "reach": "today"}
        rp, bp = layout.path(root, "accounts.json"), layout.path(root, "banks.json")
        reg = json.load(open(rp, encoding="utf-8"))
        reg["accounts"] += [row("chq", "Cash", "CAD", "WK1ABCD23CAD"), row("usd", "US dollars", "USD", "WK5ABC842USD")]
        json.dump(reg, open(rp, "w", encoding="utf-8"))
        banks = json.load(open(bp, encoding="utf-8"))
        # as the setup writes them: no balance, the setup's own day
        banks["assets"] += [{"inst": "Wealthsimple", "account": n, "balance": None, "currency": c, "asof": "2026-11-30"}
                            for n, c in (("Cash", "CAD"), ("US dollars", "USD"))]
        json.dump(banks, open(bp, "w", encoding="utf-8"))
        os.makedirs(os.path.join(root, "inbox"))
        with open(os.path.join(root, "inbox", "cash-activities-2026-12-14.csv"), "w", encoding="utf-8") as fh:
            fh.write(CASH)
        r = add_account.run(root, file="cash-activities-2026-12-14.csv", choice="attach:chq", write=True)
        self.assertTrue(r["written"])
        said = {"chq": 1000.0, "usd": 501.25}
        self.assertEqual(update.run(root, write=False, balance=said)["stopped"], [])
        with _paths.after_write(), mock.patch.object(update.jlock, "held_by_other", return_value=None):
            w = update.run(root, write=True, balance=said)
        self.assertTrue(w["written"], w.get("stopped"))
        banks = {x["account"]: x for x in json.load(open(layout.path(root, "banks.json"), encoding="utf-8"))["assets"]}
        acc = {a["key"]: a for a in json.load(open(layout.path(root, "accounts.json"), encoding="utf-8"))["accounts"]}
        self.assertEqual(banks["US dollars"]["balance"], 501.25)
        for key, name in (("chq", "Cash"), ("usd", "US dollars")):
            self.assertIsNotNone(banks[name]["balance"], name)
            self.assertEqual((acc[key]["balance"], acc[key]["asof"]), (banks[name]["balance"], banks[name]["asof"]), name)


HOLD_HEAD = "Account Name,Account Type,Account Classification,Account Number,Symbol,Market Value,Market Value Currency\n"
ACT_HEAD = "transaction_id,account_id,account_type,activity_type,activity_sub_type,net_cash_amount,effective_date,account_name\n"


def broker_folder():
    """A folder whose register has one Wealthsimple account and its two exports, and an inbox
    whose exports list a second account the register does not have."""
    import json
    import layout
    root = tempfile.mkdtemp()
    reg = {"accounts": [{"key": "ws-tfsa", "inst": "Wealthsimple", "name": "TFSA", "kind": "TFSA", "id": "HQ1TFSACAD",
                         "src": "holdings_latest.csv", "value": "export", "role": "grow", "reach": "today", "side": "asset"}],
           "documents": [{"key": "Holdings", "ep": "Wealthsimple", "into": "holdings_latest.csv", "covers": ["ws-tfsa"], "tags": ["WS1"]},
                         {"key": "Activities", "ep": "Wealthsimple", "into": "broker_activities.csv", "covers": ["ws-tfsa"], "tags": ["WS2"]}]}
    p = layout.path(root, "accounts.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(reg, fh)
    os.makedirs(os.path.join(root, "inbox"))
    with open(os.path.join(root, "inbox", "holdings-report-2026-12-14.csv"), "w", encoding="utf-8") as fh:
        fh.write(HOLD_HEAD + "TFSA,TFSA,Self Directed,HQ1TFSACAD,XEQT,100.00,CAD\n"
                 "\U0001f6a8 Emergency,Non-registered,Self Directed,WZ1EMRGCAD,CASH.TO,6000.00,CAD\n"
                 "\U0001f6a8 Emergency,Non-registered,Self Directed,WZ1EMRGCAD,ZMMK,150.00,CAD\n")
    with open(os.path.join(root, "inbox", "activities-export-2026-12-14.csv"), "w", encoding="utf-8") as fh:
        fh.write(ACT_HEAD + "t1,WZ1EMRGCAD,Non-registered,MoneyMovement,EFT,6000,2026-11-04,\U0001f6a8 Emergency\n")
    return root, p


class AnAccountTheBrokerOpened(unittest.TestCase):
    """An account opened at the broker since setup turns up in its exports; the import adds it as
    a long-term investment and asks nothing (2026-12-14)."""

    def test_it_is_found_once_with_the_holdings_value_and_the_users_own_name(self):
        root, _ = broker_folder()
        found = add_account.export_unknown(root, add_account.jload(_paths_reg(root), None))
        self.assertEqual(len(found), 1)
        x = found[0]
        self.assertEqual((x["id"], x["name"], x["kind"], x["balance"]), ("WZ1EMRGCAD", "Emergency", "Non-registered", 6150.00))
        self.assertEqual(sorted(x["files"]), ["activities-export-2026-12-14.csv", "holdings-report-2026-12-14.csv"])

    def test_the_import_adds_it_as_an_exported_account_both_exports_cover(self):
        root, p = broker_folder()
        reg = add_account.jload(p, None)
        added = update.broker_accounts(root, reg, update.Plan())
        row = next(a for a in reg["accounts"] if a["id"] == "WZ1EMRGCAD")
        self.assertEqual(added, [row["key"]])
        self.assertEqual((row["role"], row["value"], row["src"]), ("grow", "export", "holdings_latest.csv"))
        self.assertIsNone(row["balance"])                  # the import reads it from the export (D14)
        self.assertTrue(all(row["key"] in d["covers"] for d in reg["documents"]))
        self.assertEqual(add_account.export_unknown(root, reg), [])

    def test_an_account_said_not_to_be_the_users_is_left_out(self):
        root, p = broker_folder()
        reg = add_account.jload(p, None)
        reg["notOwned"] = [{"id": "WZ1EMRGCAD", "inst": "Wealthsimple"}]
        self.assertEqual(update.broker_accounts(root, reg, update.Plan()), [])

    def test_the_panel_says_it_once_beside_the_exports_and_asks_nothing(self):
        import panel
        root, _ = broker_folder()
        identify.fill(root)                                # the server reads the files in the background
        html = panel.drop_zone("zh", {}, root)[0]
        self.assertEqual(html.count("新账户 Emergency"), 1)
        self.assertNotIn("<select", html)


def _paths_reg(root):
    import layout
    return layout.path(root, "accounts.json")


class TheCardFile(unittest.TestCase):
    """Wealthsimple's third activity file, its credit card: known by its columns. Empty, it is
    said to be empty; with rows, it is not read yet, the way its amounts are signed unseen."""
    HEAD = "transaction_date,account_name,transaction_type,status,merchant,amount,currency,notes,category,tags\n"

    def named(self, body):
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "inbox"))
        p = os.path.join(root, "inbox", "credit-card-activities-2026-12-14.csv")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(self.HEAD + body)
        return identify.name_file(p, {"accounts": [], "documents": []}, os.path.basename(p))

    def test_with_no_row_it_is_empty_and_nothing_is_asked(self):
        self.assertEqual(self.named("")["code"], "empty")

    def test_with_rows_it_is_not_read_yet(self):
        self.assertEqual(self.named("2026-12-01,Credit card,Purchase,Posted,SHOP,-10.00,CAD,,Shopping,\n")["code"], "not_yet")


if __name__ == "__main__":
    unittest.main()
