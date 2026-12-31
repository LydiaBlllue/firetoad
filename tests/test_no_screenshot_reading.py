"""An account kept from a phone app's screen (`capture`, a document into foreign.json) after the
app stopped reading screenshots (2026-12-18, the maintainer: 「一并去掉」): its balance is asked
for and typed like any balance no file carries, the balance already recorded stays, and so do
the pictures an earlier version kept under .firetoad/shots/. Nothing in the register changes
shape. Made-up data on a copy of the demo."""
import json
import os
import shutil
import sys
import tempfile
import unittest

import _paths
import layout

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
import balance  # noqa: E402
import identify  # noqa: E402
import panel  # noqa: E402
import status  # noqa: E402


class FromAPhoneApp(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="firetoad-capture-")
        self.addCleanup(shutil.rmtree, self.root, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.root, d))
        os.makedirs(os.path.join(self.root, "inbox"))
        day = "2026-11-02"
        json.dump({"asof": day, "currency": "EUR", "symbol": "€", "label": "Abroad", "total": 800.0,
                   "accounts": [{"inst": "N26", "name": "Main", "type": "cash", "value": 800.0}],
                   "summary": {"cash": 800.0, "invested": 0, "cash_share_pct": 100.0}},
                  open(layout.path(self.root, "foreign.json"), "w", encoding="utf-8"), indent=2)
        p = layout.path(self.root, "accounts.json")
        reg = json.load(open(p, encoding="utf-8"))
        reg["accounts"].append({"key": "n26-main", "inst": "N26", "name": "Main", "kind": "Savings", "id": "—", "cur": "EUR",
                                "src": "foreign.json", "side": "asset", "role": "buffer", "reach": "abroad", "value": "statement",
                                "balance": 800.0, "asof": day, "capture": "N26 app · Main — balance"})
        reg["documents"].append({"key": "Abroad balances", "ep": "Abroad", "file": "<screenshot>", "closes": "any time",
                                 "from": "2026-11", "covers": ["n26-main"], "tags": ["ABROAD_SCREENSHOT"], "into": "foreign.json"})
        json.dump(reg, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        self.shot = os.path.join(layout.state_dir(self.root), "shots", "n26-main-20261102-101500.png")
        os.makedirs(os.path.dirname(self.shot), exist_ok=True)
        open(self.shot, "wb").write(b"\x89PNG kept by an earlier version")

    def test_the_balance_is_asked_and_typed(self):
        st = status.run(self.root, read=False)
        self.assertIn("n26-main", [s["account"] for s in st["screenshots"]])
        more = panel.balances("zh", st, panel.need_groups("zh", st))
        self.assertIn('data-key="n26-main"', more)            # the typed-balance form
        self.assertNotIn('type="file"', more)                 # and no picture to read
        # the day it was last given, and where to read it, in the account's own words (#243)
        self.assertIn("截至 11月2日", more)
        self.assertIn("余额查看位置：N26 app · Main — balance", more)

    def test_a_typed_balance_is_written_and_the_old_ones_stay(self):
        r = balance.run(self.root, "n26-main", "1,234.50", asof="2026-12-01", write=True)
        self.assertTrue(r["written"], r["lines"])
        self.assertEqual((r["before"]["balance"], r["after"]["balance"]), (800.0, 1234.5))
        self.assertTrue(os.path.exists(self.shot))            # what an earlier version kept is left alone


    def test_a_picture_in_the_folder_is_no_accounts(self):
        # put there another way than the app's upload, named after the account's bank: still no
        # document's, never importable, and not the account's file (2026-12-18, the maintainer: 「改成乙」)
        open(os.path.join(self.root, "inbox", "N26 balance.png"), "wb").write(b"\x89PNG")
        r = identify.inbox(self.root, read=True)[0]
        self.assertEqual((r["doc"], r["code"], r["kind"]), (None, "unread", "image"))
        self.assertTrue(identify.never(r, identify.load_register(self.root)))
        st = status.run(self.root, read=False)
        row = next(s for s in st["screenshots"] if s["account"] == "n26-main")
        self.assertEqual(row["inbox"], [])
        self.assertNotEqual(row["state"], "inbox")


if __name__ == "__main__":
    unittest.main()
