"""What an import and a session's first lines say is what happened: a pay stub whose parts are
kept nowhere (issue 129), a first statement in a folder that is not set up (issue 233), and a
borrower's key that is their own in any script (issue 131)."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _paths
import confirm
import layout
import preflight
import update

STUB = {"date": "2026-10-16", "gross": 2900.0, "tax": 600.0, "cpp": 150.0, "ei": 50.0, "net": 2100.0, "every": "2weeks"}


class Stub(unittest.TestCase):
    def said(self, flows):
        d = tempfile.mkdtemp(prefix="ft_stub_")
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copytree(os.path.join(_paths.ROOT, "findata"), os.path.join(d, "findata"))
        ws = update.Workspace(d)
        ws.funds = {"plan": {"flows": flows}}
        plan = update.Plan()
        with mock.patch.object(update, "parse_once", return_value={"stub": dict(STUB)}):
            update.plan_paystub(ws, plan, os.path.join(d, "stub.pdf"), {"key": "Pay stub", "tags": ["PAYSTUB"]})
        self.assertEqual(len(plan.stubs), 1)
        return [t["t"] for t in plan.judged_t.values()]

    def test_one_figure_a_month(self):
        self.assertEqual(self.said([{"kind": "income", "amount": 4000}]), ["upd.rec.j_stub_one_figure"])

    def test_no_payer_with_that_deposit(self):
        self.assertEqual(self.said([{"kind": "income", "pay": [{"payer": "ACME", "per": 1800.0, "every": "month"}]}]),
                         ["upd.rec.j_stub_no_payer"])

    def test_kept_says_nothing_more(self):
        self.assertEqual(self.said([{"kind": "income", "pay": [{"payer": "ACME", "per": 2100.0, "every": "2weeks"}]}]), [])


class Session(unittest.TestCase):
    def line(self, **profile):
        d = tempfile.mkdtemp(prefix="ft_session_")
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "inbox")); os.makedirs(os.path.join(d, ".firetoad"))
        p = layout.path(d, "profile.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(profile, fh)
        open(os.path.join(d, "inbox", "a.pdf"), "wb").close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            preflight.main(["preflight.py", d, "--session"])
        return out.getvalue()

    def test_a_folder_not_set_up_is_for_the_setup(self):
        for p in ({"user": "Emma Roy", "demo": True}, {"blank": True}):
            self.assertIn("use the setup skill", self.line(**p))
        self.assertIn("use the update-dashboard skill", self.line(user="Sam Lee"))


class Borrower(unittest.TestCase):
    def test_the_key_is_the_name_in_its_own_script(self):
        d = tempfile.mkdtemp(prefix="ft_lend_")
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copytree(os.path.join(_paths.ROOT, "findata"), os.path.join(d, "findata"))
        reg = json.load(open(layout.path(d, "accounts.json"), encoding="utf-8"))
        led = next(a["ledger"] for a in reg["accounts"] if a.get("ledger"))
        before = {a["key"] for a in reg["accounts"]}
        for who in ("小王", "小李", "José Roy"):
            confirm.lend(d, {"ledger": led, "date": "2026-10-01", "amount": 1.0}, who)
        reg = json.load(open(layout.path(d, "accounts.json"), encoding="utf-8"))
        self.assertEqual([a["key"] for a in reg["accounts"] if a["key"] not in before], ["loan-小王", "loan-小李", "loan-josé-roy"])


if __name__ == "__main__":
    unittest.main()
