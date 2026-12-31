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
        html, *_ = panel.drop_zone("zh", {}, self.tmp)
        self.assertIn('data-check-file="asks"', html)
        self.assertIn("data-switch", html)
        self.assertIn(">改用 OFX 下载<", html)             # the button names the kind after
        # both kinds named from the data, no "this kind" (2026-12-18, the maintainer); one confirm.
        # The kind before is the line's, the kind after the button's (2026-12-30: the line said both)
        self.assertIn("<small>原为 PDF 对账单。</small>", html)
        for word in ("这种", "这个", "那个"):
            self.assertNotIn(word, html[html.index('data-check-file="asks"'):].split("</tr>")[0])
        self.assertIn('data-acct="', html)

    def test_the_kind_before_is_read_never_assumed(self):
        # an account whose only file so far is read by hand: no kind before is said, PDF least of all
        reg = self.reg()
        for d in reg["documents"]:
            if "bmo-chq-4471" in (d.get("covers") or []):
                d["parser"] = "by_hand"
        r = identify.inbox(self.tmp, read=True)[0]
        row = panel.new_format_row("zh", r, reg, "")
        self.assertNotIn("PDF", row)
        self.assertIn(">改用 OFX 下载<", row)                # the kind after, on the button alone
        self.assertNotIn("原为", row)

    def test_every_language_names_both_kinds(self):
        r = identify.inbox(self.tmp, read=True)[0]
        for lang, before, after in (("en", "PDF statements", "OFX downloads"), ("fr", "relevés PDF", "téléchargements OFX")):
            row = panel.new_format_row(lang, r, self.reg(), "")
            self.assertIn(before, row)
            self.assertIn(after, row.split("data-switch>")[1])          # on the button
            self.assertNotIn("this kind", row.lower())
            self.assertNotIn("ce type", row.lower())

    def test_from_now_on_the_account_comes_as_ofx(self):
        with mock.patch("update.run", return_value={"rc": 0, "lines": [], "written": True}) as imp:
            r = add_account.switch_format(self.tmp, "download.ofx", write=True)
        self.assertEqual((r["rc"], r["done"]), (0, "switched"))
        # nothing is imported here: the check reads the file, its questions on their cards
        # (2026-12-16, testing 1.11.3: it imported at once, past every card)
        imp.assert_not_called()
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


class StepOneNamesTheAccount(FromNowOn):
    """After the switch, step 1 names the account and its bank, as every screen does: the OFX
    draft's bank is "OFX" and its document's key "Primary Chequing 4471 OFX" (2026-12-19, testing
    1.11.4, #242)."""

    def need(self):
        sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
        import status
        st = status.run(self.tmp, read=False)
        h, _, _ = panel.need_table("en", st)
        return st, h

    def test_the_new_document_is_the_accounts_bank(self):
        with mock.patch("update.run"):
            add_account.switch_format(self.tmp, "download.ofx", write=True)
        ofx = next(d for d in self.reg()["documents"] if d.get("parser") == "ofx" and d.get("covers") == ["bmo-chq-4471"])
        self.assertEqual(ofx["ep"], "BMO")
        st, h = self.need()
        row = next(x for x in st["exports"] if x["key"] == ofx["key"])
        self.assertEqual((row["from"], row["shown"]), ("BMO", "Primary Chequing \u00b74471"))
        self.assertNotIn('<div class="grp">OFX</div>', h)
        self.assertNotIn(ofx["key"], h)

    def test_a_register_switched_by_1_11_4_is_named_the_same(self):
        # written with the reader's bank before the fix: read under the account's own
        with mock.patch("update.run"):
            add_account.switch_format(self.tmp, "download.ofx", write=True)
        reg = self.reg()
        for d in reg["documents"]:
            if d.get("parser") == "ofx" and d.get("covers") == ["bmo-chq-4471"]:
                d["ep"] = "OFX"
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2)
        _, h = self.need()
        self.assertNotIn('<div class="grp">OFX</div>', h)
        self.assertIn("Primary Chequing \u00b74471", h)


class TheCheckReadsIt(FromNowOn):
    """After the switch the check reads the file like any other, and a payee a bank's download
    names alone is a purchase: a new one asked on its card, a known one filed by its category, both
    in spending (2026-12-16, testing 1.11.3: both rows were left untyped, out of spending, and
    nothing asked)."""

    def test_the_downloads_purchases_are_asked_and_spent(self):
        import csv
        import update
        last = float(list(csv.reader(open(layout.path(self.tmp, "chequing.csv"), encoding="utf-8")))[-1][3])
        open(os.path.join(self.tmp, "inbox", "download.ofx"), "w", encoding="utf-8").write(
            OFX.replace("7494.93", f"{last - 62.34:.2f}").replace(
                "</BANKTRANLIST>", "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260920<TRNAMT>-12.34<FITID>A2<NAME>NEW PAPER PLACE</STMTTRN></BANKTRANLIST>"))
        add_account.switch_format(self.tmp, "download.ofx", write=True)
        with _paths.after_write():
            look = update.run(self.tmp, write=False, leave_unnamed=True)
            asked = [q.get("key") for q in (look.get("questions") or {}).get("items") or []]
            self.assertIn("m:NEW PAPER PLACE", asked)
            w = update.run(self.tmp, write=True, leave_unnamed=True, answers=[], ok=True, only=look["seen"])
        self.assertTrue(w.get("written"), w.get("lines"))
        self.assertEqual(w.get("untyped"), [])
        spend = open(layout.path(self.tmp, "spending.csv"), encoding="utf-8").read()
        self.assertIn("CORNER BAKERY (debit)", spend)
        self.assertIn("NEW PAPER PLACE (debit)", spend)

    def test_the_panel_goes_on_to_the_check(self):
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        block = page[page.index("document.querySelectorAll('.fmt[data-file]')"):page.index("function wireAsk")]
        self.assertIn("accountRun(box, 'switch'", block)           # its end is the attach's (test_link_then_check)
        self.assertNotIn("location.reload", block)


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
