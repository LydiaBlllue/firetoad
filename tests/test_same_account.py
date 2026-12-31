"""An investment account typed by hand, and then listed by its broker's file, is one account
(2026-12-27, issue 257): the import used to add a second one, and the money counted twice. The user
is asked, beside the file, before the import; until then the file waits. The answer is kept with
the file, and only the import writes it.
"""
import json
import os
import tempfile
import unittest

import _month
import _paths  # noqa: F401
import sys
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import add_account
import identify
import layout
import panel
import update

HOLD = "Account Name,Account Type,Account Classification,Account Number,Symbol,Market Value,Market Value Currency\n"
ACT = "transaction_id,account_id,account_type,activity_type,activity_sub_type,net_cash_amount,effective_date,account_name\n"
ONE = "holdings-report-2026-12-14.csv"
MOVES = "activities-export-2026-12-14.csv"


def typed(key, kind, balance=25000.0, inst="Wealthsimple", **more):
    return {"key": key, "inst": inst, "id": "—", "name": f"My {key}", "kind": kind, "cur": "CAD", "balance": balance,
            "asof": "2026-12-01", "src": "none", "side": "asset", "value": "stated", "role": "grow", "reach": "taxed",
            "ledger": None, "feeds": "", **more}


def held(n, kind, value, cur="CAD", name=None):
    return f"{name or kind},{kind},Self Directed,{n},XEQT,{value},{cur}\n"


def folder(accounts, files, docs=True):
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "inbox"))
    have = {"key": "ws-tfsa", "inst": "Wealthsimple", "name": "TFSA", "kind": "TFSA", "id": "HQ1TFSACAD", "cur": "CAD",
            "src": "holdings_latest.csv", "value": "export", "role": "grow", "reach": "today", "side": "asset"}
    reg = {"accounts": ([have] if docs else []) + accounts,
           "documents": [{"key": "Holdings", "ep": "Wealthsimple", "into": "holdings_latest.csv", "covers": ["ws-tfsa"], "tags": ["WS1"]},
                         {"key": "Activities", "ep": "Wealthsimple", "into": "broker_activities.csv", "covers": ["ws-tfsa"], "tags": ["WS2"]}] if docs else []}
    p = layout.path(root, "accounts.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for path, obj in ((p, reg), (layout.path(root, "profile.json"), {"home": "CAD"})):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(obj, fh)
    for name, text in files.items():
        with open(os.path.join(root, "inbox", name), "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


def register(root):
    return add_account.jload(layout.path(root, "accounts.json"), None)


def run(root):
    reg, plan = register(root), update.Plan()
    plan.added = update.broker_accounts(root, reg, plan)
    return reg, plan


def page(root, lang="zh"):
    identify.fill(root)                        # the server reads the files in the background
    html = _month.month(root, lang)
    return html, *_month.files(html)           # what the page says, the files Import takes, the files that wait


def by(reg, key):
    return next(a for a in reg["accounts"] if a["key"] == key)


def candidates(kind, typed_kind, **more):
    x = {"id": "X1", "inst": "Wealthsimple", "kind": kind, "cur": "CAD", **more}
    return [r["key"] for r in add_account.export_candidates(x, {"accounts": [typed("t", typed_kind)], "documents": []})]


class WhichTypedAccountsItCouldBe(unittest.TestCase):
    def test_a_registered_plan_is_never_another_kind(self):
        self.assertEqual(candidates("FHSA", "FHSA"), ["t"])
        for a, b in (("TFSA", "FHSA"), ("FHSA", "TFSA"), ("TFSA", "Non-registered"), ("Crypto", "RRSP")):
            self.assertEqual(candidates(a, b), [], (a, b))

    def test_a_kind_that_says_nothing_fits_any(self):
        for a, b in (("Investment", "TFSA"), ("FHSA", "Investment"), ("RRSP", "Brokerage"), ("Crypto", "Non-registered")):
            self.assertEqual(candidates(a, b), ["t"], (a, b))

    def test_the_currency_is_not_compared(self):
        self.assertEqual(candidates("Non-registered", "Non-registered", cur="USD", inst="Interactive Brokers"), ["t"])

    def test_cash_a_closed_account_and_one_already_matched_are_left_out(self):
        self.assertEqual(candidates("Investment", "TFSA", cash=True), [])
        x = {"id": "X1", "inst": "Wealthsimple", "kind": "FHSA"}
        self.assertEqual(add_account.export_candidates(x, {"accounts": [typed("t", "FHSA", closed="2026-11-01")]}), [])
        docs = [{"key": "Activities", "into": "broker_activities.csv", "covers": ["t"]}]
        self.assertEqual(add_account.export_candidates(x, {"accounts": [typed("t", "FHSA")], "documents": docs}), [])

    def test_the_same_broker_comes_first(self):
        reg = {"accounts": [typed("a", "FHSA", inst="Questrade"), typed("b", "FHSA")]}
        self.assertEqual([r["key"] for r in add_account.export_candidates({"inst": "Wealthsimple", "kind": "FHSA"}, reg)], ["b", "a"])


class BeforeTheUserSays(unittest.TestCase):
    def setUp(self):
        self.root = folder([typed("fhsa", "FHSA")],
                           {ONE: HOLD + held("HQ1TFSACAD", "TFSA", 100) + held("HQ2FHSACAD", "FHSA", 26000) + held("HQ3RRSPCAD", "RRSP", 500),
                            MOVES: ACT + "t1,HQ2FHSACAD,FHSA,MoneyMovement,EFT,6000,2026-11-04,FHSA\n"})

    def test_every_file_that_lists_it_is_held_and_nothing_is_added(self):
        reg, plan = run(self.root)
        self.assertEqual(sorted(n for n, _ in plan.held), [MOVES, ONE])
        self.assertEqual({t["t"] for t in plan.held_t.values()}, {"h_same_account"})
        # the RRSP is new and no question, but it is in a file that waits: it waits with the file
        self.assertEqual((plan.added, len(reg["accounts"])), ([], 2))

    def test_the_look_names_the_held_files_and_imports_none(self):
        r = update.run(self.root, write=False, leave_unnamed=True)
        self.assertEqual(sorted(n for n, _ in r["held"]), [MOVES, ONE])
        self.assertEqual((r["filed"], r["unknown"], r["stopped"]), (0, [], []))

    def test_a_first_file_of_its_broker_is_held_too_and_never_called_unreadable(self):
        root = folder([typed("fhsa", "FHSA")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)}, docs=False)
        r = update.run(root, write=False, leave_unnamed=True)
        self.assertEqual(([n for n, _ in r["held"]], r["unknown"]), ([ONE], []))

    def test_the_page_asks_once_with_both_names_and_both_amounts(self):
        html, ready, waiting = page(self.root)
        self.assertEqual(waiting, 2)
        self.assertIn("Wealthsimple 持仓报告列有 FHSA，市值 $26,000。是否为手动录入的 My fhsa（$25,000）？", html)
        self.assertEqual((html.count("是，更新 My fhsa"), html.count("不是，添加新账户")), (1, 1))
        self.assertEqual((html.count("请确认账户"), ready), (2, 0))
        self.assertIn("确认 FHSA 的账户后导入。", html)

    def test_two_typed_accounts_are_each_a_button(self):
        root = folder([typed("a", "FHSA"), typed("b", "Investment", balance=None)], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        html = page(root)[0]
        self.assertIn("是否为手动录入的 My a（$25,000）、My b 中的一个？", html)
        self.assertEqual(html.count("是，更新 My"), 2)

    def test_no_typed_account_it_could_be_and_nothing_is_asked(self):
        root = folder([typed("rrsp", "RRSP")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        self.assertEqual(run(root)[1].held, [])
        html, ready, waiting = page(root)
        self.assertNotIn("data-account=", html)
        self.assertEqual((ready, waiting), (1, 0))


class ItIsTheTypedOne(unittest.TestCase):
    def setUp(self):
        self.root = folder([typed("fhsa", "FHSA", role="set-aside")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        add_account.same_choice(self.root, "HQ2FHSACAD", "fhsa")

    def test_the_answer_writes_nothing_in_the_register(self):
        self.assertEqual(by(register(self.root), "fhsa")["id"], "—")

    def test_the_import_reads_it_from_the_broker_and_keeps_its_name_and_purpose(self):
        reg, plan = run(self.root)
        self.assertEqual((plan.held, plan.added, len(reg["accounts"])), ([], ["fhsa"], 2))
        a = by(reg, "fhsa")
        self.assertEqual((a["id"], a["src"], a["value"], a["name"], a["role"]),
                         ("HQ2FHSACAD", "holdings_latest.csv", "export", "My fhsa", "set-aside"))
        self.assertTrue(all("fhsa" in d["covers"] for d in reg["documents"]))
        self.assertEqual(plan.judged_t[0]["t"], "upd.rec.j_broker_same")

    def test_the_page_says_it_and_the_answer_can_be_taken_back(self):
        html, ready, waiting = page(self.root)
        self.assertIn("FHSA 将更新手动录入的 My fhsa：$25,000 → $26,000。", html)
        self.assertEqual((ready, waiting), (1, 0))
        add_account.same_choice(self.root, "HQ2FHSACAD", "ask")
        self.assertIn("请确认账户", page(self.root)[0])

    def test_a_broker_that_is_not_the_one_typed_is_said(self):
        # the typed row takes the file's broker (take_over): said before it happens
        for typed_inst, balance, says in (("Questrade", 25000.0, True), ("盈透证券", 25000.0, True), ("Questrade", None, True),
                                          ("wealth Simple", 25000.0, False), ("", 25000.0, False)):
            root = folder([typed("fhsa", "FHSA", balance=balance, inst=typed_inst)], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
            self.assertNotIn("机构由", page(root)[0])                       # nothing is said to change before the answer
            add_account.same_choice(root, "HQ2FHSACAD", "fhsa")
            self.assertEqual(f"。机构由 {typed_inst} 改为 Wealthsimple。" in page(root)[0], says, (typed_inst, balance))
        root = folder([typed("fhsa", "FHSA", inst="Questrade")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        add_account.same_choice(root, "HQ2FHSACAD", "new")
        self.assertNotIn("机构由", page(root)[0])

    def test_a_typed_account_is_offered_for_one_account_only(self):
        root = folder([typed("fhsa", "FHSA")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000) + held("HQ4FHSACAD", "FHSA", 10, name="Second")})
        self.assertEqual(page(root)[0].count("是，更新"), 2)
        add_account.same_choice(root, "HQ2FHSACAD", "fhsa")
        reg, plan = run(root)
        self.assertEqual((plan.held, len(reg["accounts"])), ([], 3))

    def test_the_answer_goes_with_the_file(self):
        os.remove(os.path.join(self.root, "inbox", ONE))
        identify.inbox(self.root)
        self.assertEqual(identify._load(self.root)["accounts"], {})

    def test_an_answer_that_no_longer_holds_is_asked_again(self):
        reg = register(self.root)
        by(reg, "fhsa")["closed"] = "2026-12-10"
        reg["accounts"].append(typed("other", "FHSA"))
        add_account.jsave(layout.path(self.root, "accounts.json"), reg)
        self.assertEqual(len(run(self.root)[1].held), 1)


class OnlyTheActivitiesNameIt(unittest.TestCase):
    """An activities export names an account and gives no value: the typed balance stays until a
    holdings report values the account, and then nothing is asked again."""

    def test_the_typed_balance_stays_until_a_file_values_it(self):
        root = folder([typed("fhsa", "FHSA")], {MOVES: ACT + "t1,HQ2FHSACAD,FHSA,MoneyMovement,EFT,6000,2026-11-04,FHSA\n"})
        self.assertIn("Wealthsimple 交易记录列有 FHSA。是否为手动录入的 My fhsa（$25,000）？", page(root)[0])
        add_account.same_choice(root, "HQ2FHSACAD", "fhsa")
        reg, plan = run(root)
        a = by(reg, "fhsa")
        self.assertEqual((a["id"], a["src"], a["balance"], plan.judged_t[0]["t"]),
                         ("HQ2FHSACAD", "none", 25000.0, "upd.rec.j_broker_same_na"))
        add_account.jsave(layout.path(root, "accounts.json"), reg)
        os.remove(os.path.join(root, "inbox", MOVES))
        with open(os.path.join(root, "inbox", ONE), "w", encoding="utf-8") as fh:
            fh.write(HOLD + held("HQ2FHSACAD", "FHSA", 26000))
        reg, plan = run(root)
        self.assertEqual((by(reg, "fhsa")["src"], plan.added, plan.held, len(reg["accounts"])),
                         ("holdings_latest.csv", ["fhsa"], [], 2))


class ItIsAnother(unittest.TestCase):
    def test_a_new_account_is_added_beside_the_typed_one(self):
        root = folder([typed("fhsa", "FHSA")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        add_account.same_choice(root, "HQ2FHSACAD", "new")
        html = page(root)[0]
        self.assertIn("新账户 FHSA", html)
        self.assertIn('data-choice="ask"', html)
        reg, plan = run(root)
        self.assertEqual((plan.held, len(reg["accounts"]), by(reg, "fhsa")["value"]), ([], 3, "stated"))

    def test_a_choice_it_cannot_be_is_refused(self):
        root = folder([typed("rrsp", "RRSP")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        for acct, choice in (("HQ2FHSACAD", "rrsp"), ("HQ2FHSACAD", ""), ("nope", "new")):
            with self.assertRaises(ValueError):
                add_account.same_choice(root, acct, choice)


class ThroughTheApp(unittest.TestCase):
    def test_an_answer_is_kept_and_the_look_before_it_is_let_go(self):
        import types
        import server
        root = folder([typed("fhsa", "FHSA")], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 26000)})
        app = types.SimpleNamespace(root=root, look={"fp": (), "result": {}})
        server.App.do_same_account(app, "HQ2FHSACAD", "fhsa")
        self.assertIsNone(app.look)
        self.assertEqual(identify.account_answers(root), {"HQ2FHSACAD": "fhsa"})
        for acct, choice in (("", "new"), ("HQ2FHSACAD", None), ("HQ2FHSACAD", "nope")):
            with self.assertRaises(ValueError):
                server.App.do_same_account(app, acct, choice)


class WhatItIsWorth(unittest.TestCase):
    def test_a_position_in_another_currency_is_valued_in_the_home_one(self):
        root = folder([], {ONE: HOLD + held("HQ2FHSACAD", "FHSA", 100) + held("HQ2FHSACAD", "FHSA", 100, "USD")})
        x = add_account.export_unknown(root, register(root))[0]
        self.assertIsNone(x["worth"])                       # no rate on file: not said, never wrong
        os.makedirs(os.path.dirname(layout.path(root, "rates.json")), exist_ok=True)
        with open(layout.path(root, "rates.json"), "w", encoding="utf-8") as fh:
            json.dump({"rates": {"USD": [["2026-12-01", 1.4, "boc"]]}}, fh)
        self.assertEqual(add_account.export_unknown(root, register(root))[0]["worth"], 240.0)


if __name__ == "__main__":
    unittest.main()
