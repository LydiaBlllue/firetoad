"""Once step 1 is told whose a file is, step 2 checks the files (2026-12-26, testing 1.11.5).

Attached to an account typed at setup, added as a new account, or its account switched to this
kind of file: each writes the register, and the page was not told it was older than the data, so
"Next" and the bar opened step 2 as it was before, with no check. What the page then does in a
browser is walked by the selftest (file_taken_check). This holds the two things it rests on: a
look taken before is no longer the folder's, and the three end the same way in the page.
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
import identify
import layout

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import server  # noqa: E402

PANEL = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")
# made-up numbers
OFX = ("OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>CAD<BANKACCTFROM><BANKID>001"
       "<ACCTID>%s<ACCTTYPE>CHECKING</BANKACCTFROM><BANKTRANLIST><DTSTART>20260906<DTEND>20261005"
       "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260910<TRNAMT>-50.00<FITID>A1<NAME>CORNER BAKERY</STMTTRN></BANKTRANLIST>"
       "<LEDGERBAL><BALAMT>1200.00<DTASOF>20261005</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n")


class TheLookBefore(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-link-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))

    def after(self, number, choice, typed=False):
        """The look kept from before `choice` was written for a file of account `number`."""
        with open(os.path.join(self.tmp, "inbox", "download.ofx"), "w", encoding="utf-8") as fh:
            fh.write(OFX % number)
        if typed:
            p = layout.path(self.tmp, "accounts.json")
            reg = json.load(open(p, encoding="utf-8"))
            reg["accounts"].append({"key": "typed", "inst": "Other Bank", "name": "Everyday", "kind": "Chequing", "id": None, "cur": "CAD",
                                    "side": "asset", "src": "banks.json", "value": "stated", "balance": None, "asof": None,
                                    "role": "buffer", "reach": "today"})
            json.dump(reg, open(p, "w", encoding="utf-8"))
        identify.inbox(self.tmp, read=True)
        app = server.App(self.tmp)
        app.look = {"fp": app.look_fp(), "result": {"files": ["before"]}}
        self.assertEqual(app.fresh_look(), {"files": ["before"]})
        with mock.patch("update.run", return_value={"rc": 1, "lines": [], "written": False}):
            job, busy = app.do_account("download.ofx", choice)
            self.assertIsNone(busy)
            self.assertTrue(job.done.wait(60))
        self.assertTrue((job.result or {}).get("written"), job.lines)
        return app.fresh_look()

    def test_attached(self):
        self.assertIsNone(self.after("000555556666", "attach:typed", typed=True))

    def test_added_as_a_new_account(self):
        self.assertIsNone(self.after("000555556666", "new"))

    def test_switched_to_this_kind_of_file(self):
        self.assertIsNone(self.after("000123454471", "switch"))


class ThePage(unittest.TestCase):

    def setUp(self):
        self.page = open(PANEL, encoding="utf-8").read()

    def test_the_three_are_written_and_end_in_one_place(self):
        self.assertEqual(self.page.count("api('POST', '/api/account', "), 1)
        self.assertEqual(len(re.findall(r"\baccountRun\(box, ", self.page)), 3)          # defined, and called by the two kinds of question

    def test_the_page_knows_it_is_older_than_the_data(self):
        run = self.page[self.page.index("function accountRun("):self.page.index("document.querySelectorAll('.fmt[data-file]')")]
        # whatever the run came to: the register may be written before what follows it fails
        self.assertLess(run.index("stale = true;"), run.index("if (job.error || !res.written)"))
        self.assertIn("goTo(asks ? 'v1' : 'v2')", run)

    def test_the_run_s_lines_are_not_step_2_s(self):
        run = self.page[self.page.index("function accountRun("):self.page.index("document.querySelectorAll('.fmt[data-file]')")]
        self.assertIn("}, lines);", run)


if __name__ == "__main__":
    unittest.main()
