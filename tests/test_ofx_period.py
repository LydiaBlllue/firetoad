"""An OFX download covers the days the bank says, not only up to its last transaction (issue 222):
its balance is of the last day, and it is filed under that day. The row it leaves in statements.csv
is for the rows it adds (FINANCE.md §4a), so a statement that begins before that day still follows."""
import os
import shutil
import tempfile
import unittest

import _paths
import layout
import update
from parsers import ofx

HEAD = ("OFXHEADER:100\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>CAD<BANKACCTFROM><BANKID>001<ACCTID>000123454471"
        "<ACCTTYPE>CHECKING</BANKACCTFROM><BANKTRANLIST>")
TX = "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>%s<TRNAMT>-50.00<FITID>%s<NAME>CORNER BAKERY</STMTTRN>"
TAIL = "</BANKTRANLIST><LEDGERBAL><BALAMT>1200.00<DTASOF>%s</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n"


class Period(unittest.TestCase):
    def read(self, days, dt="<DTSTART>20260906<DTEND>20261005", asof="20261005"):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.ofx")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(HEAD + dt + "".join(TX % (x, i) for i, x in enumerate(days)) + TAIL % asof)
            return ofx.parse(p)

    def test_the_days_the_bank_says(self):
        self.assertEqual(self.read(["20260910", "20260920"])["period"], {"from": "2026-09-06", "to": "2026-10-05"})
        self.assertEqual(self.read([])["period"], {"from": "2026-09-06", "to": "2026-10-05"})

    def test_never_later_than_its_balance_nor_short_of_a_row(self):
        self.assertEqual(self.read(["20260910"], "<DTSTART>20260906<DTEND>20261231")["period"]["to"], "2026-10-05")
        self.assertEqual(self.read(["20260901", "20261006"])["period"], {"from": "2026-09-01", "to": "2026-10-06"})
        self.assertEqual(self.read(["20260910"], "")["period"]["to"], "2026-10-05")

    def test_the_record_ends_on_the_last_row_it_adds(self):
        part = self.read(["20260910", "20260920"])
        rec = update.download_record({"key": "k", "ledger": "x.csv", "stmtTag": "CHQ", "side": "asset"}, {"parser": "ofx"}, part)
        self.assertEqual((rec["statement"], rec["from"], rec["to"], rec["closing"]), ("CHQ/20261005", "2026-09-10", "2026-09-20", 1200.0))


if __name__ == "__main__":
    unittest.main()
