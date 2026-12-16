"""A file of an account the register has, of a kind none of its documents reads (2026-12-16, the
maintainer's choice of three drawn, then: confirm, no second question): an OFX download for an
account whose statements were PDFs.

It used to be never importable, and the app's import moved it to the Trash. Now identify names it
`new_format` with the account, the panel offers Import beside it, and
add_account.switch_format adds the document, ends the other kind at its last month filed and
imports the file. Run on a copy of the demo's data; the import itself is the import's and is
replaced here."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths
import identify
import layout

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import add_account  # noqa: E402
import panel  # noqa: E402

OFX = ("OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>CAD<BANKACCTFROM><BANKID>001"
       "<ACCTID>000123454471<ACCTTYPE>CHECKING</BANKACCTFROM><BANKTRANLIST><DTSTART>20260906<DTEND>20261005"
       "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260910<TRNAMT>-50.00<FITID>A1<NAME>CORNER BAKERY</STMTTRN></BANKTRANLIST>"
       "<LEDGERBAL><BALAMT>7494.93<DTASOF>20261005</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n")


class FromNowOn(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-switch-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))
        open(os.path.join(self.tmp, "inbox", "download.ofx"), "w", encoding="utf-8").write(OFX)

    def reg(self):
        return json.load(open(layout.path(self.tmp, "accounts.json"), encoding="utf-8"))

    def test_it_is_named_as_the_accounts_new_kind_and_never_binned(self):
        r = identify.inbox(self.tmp, read=True)[0]
        self.assertEqual((r["code"], r.get("acct")), ("new_format", "bmo-chq-4471"))
        self.assertFalse(identify.never(r, self.reg()))

    def test_the_panel_asks_beside_the_file(self):
        identify.inbox(self.tmp, read=True)              # read in the background, as the server does
        html, _, _ = panel.drop_zone("zh", {}, self.tmp)
        self.assertIn('data-check-file="asks"', html)
        self.assertIn("data-switch", html)
        self.assertIn(">导入<", html)
        self.assertIn("导入后改为按这种文件要", html)        # one confirm: no second question about later

    def test_from_now_on_the_account_comes_as_ofx(self):
        with mock.patch("update.run", return_value={"rc": 0, "lines": [], "written": True}):
            r = add_account.switch_format(self.tmp, "download.ofx", write=True)
        self.assertEqual((r["rc"], r["done"]), (0, "switched"))
        docs = [d for d in self.reg()["documents"] if "bmo-chq-4471" in (d.get("covers") or [])]
        ofx = next(d for d in docs if d.get("parser") == "ofx")
        pdf = next(d for d in docs if d.get("parser") == "bmo_banking")
        self.assertEqual(ofx["into"], "chequing.csv")                     # the account's own ledger
        filed = json.load(open(layout.path(self.tmp, "filings.json"), encoding="utf-8"))["filed"]
        self.assertEqual(pdf["until"], max(filed[pdf["key"]]))           # no longer asked for after its last
        self.assertNotEqual(set(ofx["tags"]) & set(pdf["tags"]), set(pdf["tags"]))

    def test_a_file_that_is_not_a_new_kind_is_refused(self):
        os.remove(os.path.join(self.tmp, "inbox", "download.ofx"))
        open(os.path.join(self.tmp, "inbox", "notes.csv"), "w", encoding="utf-8").write("a,b\n1,2\n")
        r = add_account.switch_format(self.tmp, "notes.csv", write=True)
        self.assertEqual(r["rc"], 1)
        self.assertFalse(any(d.get("parser") == "ofx" for d in self.reg()["documents"]))


if __name__ == "__main__":
    unittest.main()


class TakingTurns(FromNowOn):
    """The two kinds may take turns (2026-12-16, the maintainer): a file of a kind the account
    stopped coming as, for a period after it stopped, is confirmed the same way, and the
    account's own document of that kind goes on — no second one."""

    def test_a_kind_that_ended_and_comes_back_is_confirmed_again(self):
        with mock.patch("update.run", return_value={"rc": 0, "lines": [], "written": True}):
            add_account.switch_format(self.tmp, "download.ofx", write=True)
        # as if the account had gone back to PDFs after October: the OFX document ended then
        reg = self.reg()
        ofx = next(d for d in reg["documents"] if d.get("parser") == "ofx")
        pdf = next(d for d in reg["documents"] if d.get("parser") == "bmo_banking" and d.get("covers") == ["bmo-chq-4471"])
        ofx["until"] = "2026-10"; pdf.pop("until")
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"))
        fp = layout.path(self.tmp, "filings.json"); fl = json.load(open(fp, encoding="utf-8"))
        fl["filed"][ofx["key"]] = ["2026-10"]; json.dump(fl, open(fp, "w", encoding="utf-8"))
        open(os.path.join(self.tmp, "inbox", "december.ofx"), "w", encoding="utf-8").write(
            OFX.replace("20260906", "20261106").replace("20261005", "20261205").replace("20260910", "20261110").replace("A1", "B1"))
        os.remove(os.path.join(self.tmp, "inbox", "download.ofx"))
        r = identify.inbox(self.tmp, read=True)[0]
        self.assertEqual((r["code"], r.get("acct")), ("new_format", "bmo-chq-4471"))
        with mock.patch("update.run", return_value={"rc": 0, "lines": [], "written": True}):
            res = add_account.switch_format(self.tmp, "december.ofx", write=True)
        self.assertEqual(res["done"], "switched")
        docs = [d for d in self.reg()["documents"] if "bmo-chq-4471" in (d.get("covers") or [])]
        self.assertEqual(len([d for d in docs if d.get("parser") == "ofx"]), 1)          # the same one goes on
        self.assertIsNone(next(d for d in docs if d.get("parser") == "ofx").get("until"))
        self.assertTrue(next(d for d in docs if d.get("parser") == "bmo_banking").get("until"))

    def test_an_older_file_of_the_ended_kind_is_still_that_documents(self):
        self.assertIsNone(identify.ended_for({"until": "2026-10", "covers": ["a"]}, "2026-09-30"))
        self.assertEqual(identify.ended_for({"until": "2026-10", "covers": ["a"]}, "2026-11-05"), "a")
        self.assertIsNone(identify.ended_for({"until": "2026-10", "covers": ["a", "b"]}, "2026-11-05"))
