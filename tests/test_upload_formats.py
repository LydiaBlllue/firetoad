"""What a file may be to come in: identify.ACCEPTS, held at the app's upload (server.save_inbox).

A Word file or a spreadsheet dropped on the panel used to go into inbox/, be listed as not read,
and wait there for the user to take it out again (2026-12-10). One list says what comes in, and
the one route every page uploads through holds to it.
"""
import os
import shutil
import sys
import tempfile
import unittest

import _paths  # noqa: F401

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import identify  # noqa: E402


class Accepts(unittest.TestCase):
    def test_what_something_reads_is_accepted_whatever_its_case(self):
        for n in ("May 5, 2026.pdf", "chequing.CSV", "download.qfx", "Bank.ofx"):
            self.assertTrue(identify.accepted(n), n)

    def test_what_nothing_reads_is_not(self):
        # a picture among them: the app reads no screenshot (2026-12-18, the maintainer: 「一并去掉」)
        for n in ("statement.docx", "budget.xlsx", "statements.zip", "notes.txt", "pdf", "", "IMG_0042.HEIC", "shot.png"):
            self.assertFalse(identify.accepted(n), n)


class Upload(unittest.TestCase):
    def setUp(self):
        import server
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "findata", "register"))
        h = server.App.__new__(server.App)
        h.root, h.via = self.root, {}
        h.fill_inbox = lambda: None
        self.h = h

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_a_kind_nothing_reads_never_reaches_inbox(self):
        out = self.h.save_inbox([("budget.xlsx", b"PK\x03\x04"), ("chequing.csv", b"Date,Amount\n")])
        by = {o["name"]: o for o in out}
        self.assertEqual((by["budget.xlsx"]["state"], by["budget.xlsx"].get("code")), ("refused", "format"))
        self.assertEqual(by["chequing.csv"]["state"], "saved")
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "inbox"))), ["chequing.csv"])


if __name__ == "__main__":
    unittest.main()
