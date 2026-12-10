"""Every register has the pay stub document (schema 26, 2026-12-10). At 25 only a setup that
brought a stub wrote it, and the maintainer's own stub, dropped into a folder set up before
stubs existed, was listed as "not recognised". The row covers no account and is never due.
"""
import datetime
import json
import os
import sys
import tempfile
import unittest

import _paths  # noqa: F401
import layout
import scaffold

sys.path.insert(0, os.path.join(_paths.ROOT, "tools"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "update-dashboard"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
import identify  # noqa: E402
import status  # noqa: E402
from pdfgen import write_pdf  # noqa: E402

try:
    import pypdf  # noqa: F401
    HAVE_PDF = True
except ImportError:
    HAVE_PDF = False

TODAY = "2026-12-10"
ACCOUNT = {"inst": "Bank", "name": "Chequing", "kind": "Chequing", "id": "…123", "balance": 10.0,
           "ledger": "chequing.csv", "feeds": "Spending",
           "doc": {"key": "Chequing 123", "file": "<statement>.pdf", "into": "chequing.csv"}}
STUB = ["ACME LTD Pay Statement", "Pay Date: Aug 29, 2026", "Pay Period: Aug 16, 2026 - Aug 29, 2026",
        "Gross Pay 4,100.00", "Federal Income Tax 520.00", "Provincial Income Tax 260.00",
        "CPP 232.00", "EI 67.00", "Net Pay 3,021.00"]


def folder():
    """A folder set up with one statement and no pay stub."""
    root = tempfile.mkdtemp()
    for path, text in scaffold.build({"user": "Test User", "accounts": [ACCOUNT]}, TODAY).items():
        os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
        with open(os.path.join(root, path), "w", encoding="utf-8") as fh:
            fh.write(text)
    os.makedirs(os.path.join(root, "inbox"), exist_ok=True)
    return root


def register(root):
    with open(layout.path(root, "accounts.json"), encoding="utf-8") as fh:
        return json.load(fh)


class Registered(unittest.TestCase):
    def test_a_setup_with_no_stub_has_the_document(self):
        stubs = [d for d in register(folder())["documents"] if d.get("parser") == "paystub"]
        self.assertEqual(len(stubs), 1)
        self.assertEqual((stubs[0]["covers"], stubs[0]["into"], stubs[0]["optional"]), ([], "funds.json", True))

    @unittest.skipUnless(HAVE_PDF, "pypdf is not installed")
    def test_a_stub_dropped_later_is_named(self):
        root = folder()
        p = os.path.join(root, "inbox", "Pay-Stub.pdf")
        write_pdf(p, [STUB])
        got = identify.name_file(p, register(root))
        self.assertEqual(got["doc"], "Pay stub", got)

    def test_it_is_never_asked_for(self):
        st = status.status(folder(), datetime.date(2026, 12, 10), read=False)
        listed = [x.get("key") for part in st.values() if isinstance(part, list) for x in part
                  if isinstance(x, dict)]
        self.assertNotIn("Pay stub", listed)


if __name__ == "__main__":
    unittest.main()
