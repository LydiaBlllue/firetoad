"""typed_account.py — an account no file shows, typed after the setup, and one typed by mistake taken
out (2026-12-26; FINANCE.md §8a, DESIGN.md §4).

Run against a copy of the demo's data: the row is the one the setup writes, it counts in net worth,
its first statement can be attached to it, and what is refused is said by its code. What the card
beside the list does in a browser is walked by the selftest (typed_account_check).
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths
for _skill in ("local-app", "setup"):
    sys.path.insert(0, os.path.join(_paths.SKILLS, _skill, "scripts"))
import add_account  # noqa: E402
import check_data  # noqa: E402
import layout  # noqa: E402
import rebuild  # noqa: E402
import scaffold  # noqa: E402
import server  # noqa: E402
import typed_account as T  # noqa: E402
import wizard  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
WORDS = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-typed-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))

    def read(self, name):
        return json.load(open(layout.path(self.tmp, name), encoding="utf-8"))

    def files(self):
        return {n: self.read(n) for n in ("accounts.json", "banks.json")}

    def row(self, key):
        return next((a for a in self.read("accounts.json")["accounts"] if a["key"] == key), None)

    def net(self):
        return T.net_worth(rebuild.load(self.tmp))

    def do(self, fn, *a, **kw):
        with _paths.after_write(), mock.patch.object(T.jlock, "held_by_other", return_value=None):
            return fn(self.tmp, *a, write=True, **kw)

    def add(self, inst="Tangerine", name="Rainy day", kind="Savings", **kw):
        return self.do(T.add, inst, name, kind, **kw)


class Adds(Demo):
    def test_a_look_writes_nothing(self):
        was = self.files()
        r = T.add(self.tmp, "Tangerine", "Rainy day", "Savings", balance="1200")
        self.assertEqual((r["rc"], r["written"], r["key"]), (0, False, "tangerine-rainyday"))
        self.assertEqual(self.files(), was)

    def test_it_counts_in_net_worth_and_the_checks_are_clean(self):
        for kind, amount, moves in (("Savings", "1,200.50", 1200.50), ("TFSA", "$3 000", 3000), ("Credit card", "450", -450)):
            before = self.net()
            r = self.add(name="By hand " + kind, kind=kind, balance=amount)
            self.assertTrue(r["written"], r["why"])
            self.assertAlmostEqual(self.net() - before, moves, delta=1, msg=kind)       # the page rounds to the dollar
        _, found = check_data.check_money(self.tmp)
        self.assertEqual([f for f in found if "By hand" in str(f)], [])

    def test_the_row_is_the_one_the_setup_writes(self):
        for kind, role in (("Savings", None), ("RRSP", None), ("Chequing", "set-aside"), ("Loan", None)):
            a = wizard.merge({"accounts": []}, {"added": [{"inst": "Tangerine", "name": "One " + kind, "kind": kind,
                                                           "role": role, "balance": "10"}]}, "2026-01-02")
            built = scaffold.build({**a, "user": "—"}, "2026-01-02")
            setup = json.loads(built[layout.rel("accounts.json")])["accounts"][0]
            mine = self.row(self.add(name="One " + kind, kind=kind, role=role, balance="10")["key"])
            self.assertEqual({**setup, "asof": None}, {**mine, "asof": None}, kind)

    def test_a_blank_balance_is_unknown_never_zero(self):
        r = self.add(balance="  ")
        self.assertEqual((self.row(r["key"])["balance"], self.row(r["key"])["asof"]), (None, None))
        self.assertIn(r["key"], [x["key"] for x in add_account.typed_rows(self.read("accounts.json"))])

    def test_its_first_statement_can_be_attached_to_it(self):
        r = self.add(balance="10")
        found = add_account.candidates({"inst": "Tangerine", "kind": "Savings", "cur": "CAD", "id": "1234"}, self.read("accounts.json"))
        self.assertIn(r["key"], [x["key"] for x in found])

    def test_what_is_refused_writes_nothing(self):
        there = next(a for a in self.read("accounts.json")["accounts"] if a["src"] == "banks.json")
        was = self.files()
        for code, args in (("missing", dict(inst=" ")), ("missing", dict(name="")), ("kind", dict(kind="Property")),
                           ("role", dict(role="none")), ("amount", dict(balance="twelve")), ("amount", dict(balance="nan")),
                           ("name", dict(inst=there["inst"], name=there["name"].upper())),
                           # banks.json is joined by the name alone
                           ("name", dict(name=there["name"]))):
            self.assertEqual(self.add(**args)["refused"], code, args)
        self.assertEqual(self.files(), was)

    def test_a_name_already_used_is_said_as_the_account_has_it(self):
        self.add(inst="Questrade", name="Old TFSA", kind="TFSA", balance="10")
        self.assertEqual(self.add(inst="questrade", name="old  tfsa", kind="TFSA")["taken"], "Old TFSA")
        self.assertIsNone(self.add(balance="twelve")["taken"])
        app = server.App(self.tmp)
        said = []
        handler = mock.Mock(_json=lambda code, ok, body, t0: said.append((code, body)))
        server.Handler._wrote(handler, app.do_add_typed({"inst": "Questrade", "name": "old tfsa", "kind": "TFSA"}), True, 0)
        self.assertEqual((said[0][0], said[0][1]["refused"], said[0][1]["taken"]), (400, "name", "Old TFSA"))
        self.assertIn('T("acct.add_same_name", {name: esc(e.taken)})', PAGE)

    def test_the_same_name_at_another_broker_is_another_account(self):
        there = next(a for a in self.read("accounts.json")["accounts"] if a["kind"] == "TFSA")
        self.assertTrue(self.add(name=there["name"], kind="TFSA", balance="5")["written"])

    def test_a_folder_not_set_up_is_refused(self):
        p = layout.path(self.tmp, "profile.json")
        json.dump({**self.read("profile.json"), "blank": True}, open(p, "w", encoding="utf-8"))
        self.assertEqual(self.add()["refused"], "setup")


class Removes(Demo):
    def test_it_leaves_the_files_as_they_were_before_it_was_typed(self):
        was = self.files()
        for kind in ("Savings", "TFSA", "Credit card"):
            key = self.add(kind=kind, balance="75")["key"]
            look = T.remove(self.tmp, key)
            self.assertFalse(look["written"])
            self.assertEqual(look["delta"], 75 if kind == "Credit card" else -75)
            self.assertIsNotNone(self.row(key))
            self.assertTrue(self.do(T.remove, key)["written"])
            self.assertEqual(self.files(), was, kind)

    def test_what_net_worth_loses_is_the_balance_to_the_cent(self):
        # the two stand in one sentence and are rounded by one rule there: $1,200.50 was said
        # as a balance of $1,201 and a net worth $1,200 lower
        for cents in ("1200.49", "1200.50", "1200.51", "0.40", "1.50"):
            for kind, sign in (("Savings", -1), ("Credit card", 1)):
                key = self.add(kind=kind, balance=cents)["key"]
                self.assertEqual(T.remove(self.tmp, key)["delta"], sign * float(cents), (kind, cents))
                self.do(T.remove, key)

    def test_an_account_a_file_reads_is_not_removed(self):
        was = self.files()
        for a in self.read("accounts.json")["accounts"]:
            if a["value"] != "stated":
                self.assertEqual(self.do(T.remove, a["key"])["refused"], "read", a["key"])
        self.assertEqual(self.do(T.remove, "nobody")["refused"], "unknown")
        self.assertEqual(self.files(), was)

    def test_one_a_savings_goal_sits_on_is_not_removed(self):
        key = self.add(balance="75")["key"]
        with mock.patch.object(T.live, "tied", return_value=[("fund", "Car")]):
            r = self.do(T.remove, key)
        self.assertEqual((r["refused"], r["tied"]), ("tied", [{"kind": "fund", "name": "Car"}]))
        self.assertIsNotNone(self.row(key))


class TheForm(unittest.TestCase):
    def test_every_kind_a_file_reads_is_offered_and_what_is_no_account_is_not(self):
        c = T.choices()
        self.assertEqual({k["kind"] for k in c["kinds"]}, scaffold.ADD_KINDS - {"Property"})
        self.assertEqual(set(c["roles"]), set(scaffold.CHOSEN_ROLES) - {"none"})
        for k in c["kinds"]:
            self.assertIn("acct.kind." + k["kind"], WORDS)
            self.assertEqual(k["role"] is None, k["kind"] in scaffold.DEBT_KINDS, k)
            self.assertIn(k["role"], [None] + c["roles"])

    def test_the_page_offers_it_in_the_app_only(self):
        self.assertIn('$("acctAdd").hidden = SET_MODE !== "save" || !!PROFILE.blank;', PAGE)
        self.assertRegex(PAGE, r'const canRemove = canWrite && a\.value === "stated"')

    def test_every_refusal_the_user_can_put_right_has_its_words(self):
        body = re.search(r"^function addWrite\(.*?^}", PAGE, re.M | re.S).group(0)
        for code in ("amount", "name"):
            self.assertIn(f'e.refused === "{code}"', body)


class TheRoutes(Demo):
    def test_a_write_waits_while_something_else_runs(self):
        app = server.App(self.tmp)
        self.assertIsNone(app.lock.acquire("import"))
        try:
            self.assertEqual(app.do_add_typed({"inst": "Tangerine", "name": "Rainy day", "kind": "Savings"}), (None, "import"))
            self.assertEqual(app.do_remove_typed("x", write=True), (None, "import"))
        finally:
            app.lock.release()

    def test_it_adds_then_removes(self):
        app = server.App(self.tmp)
        with _paths.after_write():
            res, busy = app.do_add_typed({"inst": "Tangerine", "name": "Rainy day", "kind": "Savings", "balance": "12"})
            self.assertTrue(res["written"] and busy is None)
            self.assertTrue(app.do_remove_typed(res["key"], write=True)[0]["written"])
        self.assertIsNone(self.row(res["key"]))


if __name__ == "__main__":
    unittest.main()
