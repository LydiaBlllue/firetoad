"""What waits for an answer is on the dashboard beside what it is about (2026-12-30, asks.py).

A question the import could not answer is one row on the page it belongs to, answered there with
POST /api/confirm; the others stay open, and nothing waits for them.
"""
import csv
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import asks  # noqa: E402
import confirm  # noqa: E402
import layout  # noqa: E402
import pay  # noqa: E402
import rebuild  # noqa: E402
import server  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
WORDS = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
ACCTS = [{"key": "chq", "ledger": "chq.csv", "spendTag": "CHQ1", "cur": "CAD"}, {"key": "card", "spendTag": "MC2"}]


def bought(who, day, amount, cat="Other", tag="MC2", cur="CAD"):
    return {"date": day, "amount": str(amount), "currency": cur, "category": cat, "note": f"{who} [{tag}/20260905]"}


def merchant(who, **kw):
    return dict({"kind": "merchant", "match": who, "what": f"{who}, seen for the first time.", "default": "Other", "status": "open"}, **kw)


def moved(day, amount, out=True, to=None, **facts):
    row = {"ledger": "chq.csv", "date": day, "amount": amount, "statement": "S1"}
    return {"kind": "transfer", "default": "Transfer" if out else "Other income", "status": "open",
            "facts": dict({"to" if out else "sender": to}, **facts), "row" if out else "credit": dict(row, note="E-TRANSFER") if out else row}


class WhereEachIs(unittest.TestCase):
    def place(self, decisions, spend=()):
        return asks.placed(decisions, list(spend), ACCTS)

    def test_a_merchant_is_on_spending_with_every_purchase_of_it(self):
        q, = self.place([merchant("CAFE")], [bought("CAFE", "2026-08-03", 5, "Dining"), bought("CAFE", "2026-09-01", 7, "Dining"), bought("SHOP", "2026-09-02", 9)])
        self.assertEqual((q["pg"], q["who"], q["now"], q["k"]), ("cat", "CAFE", "Dining", ["m:CAFE"]))
        self.assertEqual([(e["d"], e["a"]) for e in q["at"]], [("2026-09-01", 7.0), ("2026-08-03", 5.0)])
        self.assertFalse(q["bank"])

    def test_a_merchant_paid_from_the_bank_can_be_named(self):
        q, = self.place([merchant("BILL PMT")], [bought("BILL PMT", "2026-09-01", 60, tag="CHQ1")])
        self.assertTrue(q["bank"])

    def test_money_sent_is_on_spending_and_not_counted(self):
        q, = self.place([moved("2026-09-02", 80.0, to="SAM")])
        self.assertEqual((q["pg"], q["way"], q["who"], q["now"]), ("cat", "out", "SAM", None))

    def test_money_received_and_pay_are_on_income_and_the_goal_on_fire(self):
        got = self.place([moved("2026-09-02", 80.0, out=False),
                          {"kind": "pay", "status": "open", "default": "Once", "facts": {"ask": "changed", "payer": "ACME", "key": "changed|ACME|1"}},
                          {"kind": "fire", "status": "open", "default": "No"}])
        self.assertEqual({q["kind"]: q["pg"] for q in got}, {"transfer": "income", "pay": "income", "fire": "fire"})

    def test_a_missing_statement_and_a_merchant_with_no_purchase_have_no_place(self):
        got = self.place([{"kind": "statement", "status": "open", "gap": {"id": "x"}}, merchant("GONE")])
        self.assertEqual([q["pg"] for q in got], [None, None])

    def test_an_answered_question_is_not_on_the_page(self):
        self.assertEqual(self.place([merchant("CAFE", status="confirmed")], [bought("CAFE", "2026-09-01", 7)]), [])

    def test_the_same_amount_with_no_name_is_one_question(self):
        q, = self.place([moved("2026-07-02", 80.0), moved("2026-08-02", 80.0), moved("2026-09-02", 80.0)])
        self.assertEqual((len(q["k"]), len(set(q["k"])), len(q["at"])), (3, 3, 3))
        self.assertEqual(len(self.place([moved("2026-07-02", 80.0, to="SAM"), moved("2026-08-02", 80.0, to="ALEX")])), 2)

    def test_a_suggestion_is_said_and_never_taken(self):
        q, = self.place([merchant("CAFE", suggest="Dining", suggestBy="model")], [bought("CAFE", "2026-09-01", 7)])
        self.assertEqual((q["now"], q["suggest"], q["ai"]), ("Other", "Dining", True))

    def test_the_keys_are_the_ones_an_answer_finds(self):
        a = moved("2026-09-02", 80.0, to="SAM")
        self.assertEqual([q["k"] for q in self.place([a, json.loads(json.dumps(a))])], [[k] for k in confirm.keys_of([a, a])])


class Answered(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-asks-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates", "dashboards"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))
        rows = list(csv.DictReader(open(layout.path(self.tmp, "spending.csv"), encoding="utf-8")))
        self.names = sorted({asks.merchant_key(r["note"]) for r in rows if float(r["amount"]) > 0})[:2]
        self.p = layout.path(self.tmp, "decisions.json")
        dj = json.load(open(self.p, encoding="utf-8"))
        dj["decisions"] += [merchant(n, added="2026-09-06") for n in self.names]
        json.dump(dj, open(self.p, "w", encoding="utf-8"))

    def open_(self):
        return [q for q in rebuild.derive(rebuild.load(self.tmp))["DECISIONS"]]

    def test_one_answer_closes_one_question_and_leaves_the_rest(self):
        before = self.open_()
        q = next(q for q in before if q.get("who") == self.names[0])
        res, busy = server.App(self.tmp).do_confirm(q["k"], "Travel")
        self.assertIsNone(busy)
        self.assertEqual((res["written"], res["closed"]), (True, 1), res["lines"])
        after = self.open_()
        self.assertEqual(len(after), len(before) - 1)
        self.assertIn(self.names[1], [x.get("who") for x in after])

    def test_an_answer_that_is_none_of_them_writes_nothing(self):
        was = open(self.p, encoding="utf-8").read()
        res, _ = server.App(self.tmp).do_confirm(["m:" + self.names[0]], "Nonsense")
        self.assertFalse(res["written"])
        self.assertEqual(open(self.p, encoding="utf-8").read(), was)
        with self.assertRaises(ValueError):
            server.App(self.tmp).do_confirm([], "Travel")

    def test_filing_the_merchant_again_answers_it_too(self):
        confirm.refile(self.tmp, self.names[0], "Travel", write=True)
        self.assertNotIn(self.names[0], [q.get("who") for q in self.open_()])

    def test_its_purchases_are_marked(self):
        marked = {e["note"] for e in rebuild.derive(rebuild.load(self.tmp))["SPENDING"] if e.get("ask")}
        self.assertTrue(marked)
        self.assertTrue({asks.merchant_key(n) for n in marked} <= set(self.names))


class ThePage(unittest.TestCase):
    def test_every_answer_has_its_words(self):
        said = set(asks.INCOMING.values()) | {"Yes", "No", "Transfer", "Lent", "Not sure"} | {a for v in pay.ANSWERS.values() for a in v}
        for c in said:
            self.assertIn("ask.opt_" + re.sub(r"\W+", "_", c.lower()), WORDS, c)
        for a in pay.ANSWERS:
            self.assertIn("ask.pay_" + a, WORDS)

    def test_the_header_opens_the_first_of_them(self):
        self.assertIn("data-go-ask", PAGE)
        self.assertRegex(PAGE, r'closest\("\[data-go-ask\]"\)\)\{ ev\.preventDefault\(\); goAsk\(\);')

    def test_the_sidebar_dots_each_page_one_waits_on(self):
        flags = re.search(r"^function pageFlags\(\)\{.*?^\}", PAGE, re.M | re.S).group(0)
        self.assertIn("Object.keys(ASK_BOX).forEach(p => { if(asksOf(p).length)", flags)
        # only what the user can put out: a question, and a plan over the income
        self.assertEqual(set(re.findall(r"\bf\.(\w+) = ", flags)), {"budget"})
        nav = re.search(r"^function drawNav\(\)\{.*?^\}", PAGE, re.M | re.S).group(0)
        self.assertIn("shut ? navDot(f, items)", nav)            # folded away, the stage carries it
        self.assertIn("waitOpen ? \"\" : navDot(f, waiting)", nav)

    def test_only_the_app_shows_them(self):
        self.assertIn('const asksOf = pg => SET_MODE === "save" ?', PAGE)


if __name__ == "__main__":
    unittest.main()
