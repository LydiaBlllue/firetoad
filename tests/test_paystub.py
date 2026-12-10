"""parsers/paystub.py — what a pay stub says, read only when it adds up.

A pay stub is read for gross, the deductions and net, and nothing is kept that does not close:
gross less the deductions has to be net, to the cent. These are synthetic stubs written with
tools/pdfgen.py in the shape payroll sites print; no real stub is in the repository.
"""
import os
import sys
import tempfile
import unittest

import _paths  # noqa: F401

sys.path.insert(0, os.path.join(_paths.ROOT, "tools"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "update-dashboard"))
from pdfgen import write_pdf  # noqa: E402

try:
    import pypdf  # noqa: F401
    from parsers import ParseError, parse  # noqa: E402
    HAVE_PDF = True
except ImportError:
    HAVE_PDF = False

STUB = ["ACME LTD Pay Statement", "Employee: TEST PERSON  SIN: 000 000 000",
        "Pay Date: Aug 29, 2026", "Pay Period: Aug 16, 2026 - Aug 29, 2026",
        "Regular 80.00 51.25 4,100.00 57,400.00",
        "Gross Pay 4,100.00 57,400.00",
        "Federal Income Tax 520.00 7,280.00", "Provincial Income Tax 260.00 3,640.00",
        "CPP 232.00 3,248.00", "CPP Pensionable Earnings 4,100.00",
        "EI 67.00 938.00", "EI Insurable Earnings 4,100.00",
        "Group RRSP 121.00 1,694.00", "Union Dues 20.00 280.00",
        "Total Deductions 1,220.00 17,080.00", "Net Pay 2,880.00 40,320.00"]


@unittest.skipUnless(HAVE_PDF, "pypdf is not installed")
class PayStub(unittest.TestCase):
    def read(self, lines):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "stub.pdf")
        write_pdf(p, [lines])
        return parse(p, "paystub")["stub"]

    def test_each_deduction_is_read_and_the_rest_is_other(self):
        s = self.read(STUB)
        self.assertEqual((s["gross"], s["tax"], s["cpp"], s["ei"], s["pension"], s["other"], s["net"]),
                         (4100.0, 780.0, 232.0, 67.0, 121.0, 20.0, 2880.0))

    def test_a_base_printed_beside_a_deduction_is_not_a_deduction(self):
        # "CPP Pensionable Earnings 4,100.00" came after "CPP 232.00": the first is a base, not a charge.
        self.assertEqual(self.read(STUB)["cpp"], 232.0)

    def test_how_often_comes_from_the_period(self):
        s = self.read(STUB)
        self.assertEqual((s["date"], s["every"]), ("2026-08-29", "2weeks"))

    def test_bi_weekly_said_outright_is_not_weekly(self):
        s = self.read(STUB[:3] + ["Pay Frequency: Bi-Weekly"] + STUB[4:])
        self.assertEqual(s["every"], "2weeks")

    def test_a_french_stub_with_decimal_commas(self):
        s = self.read(["Talon de paie", "Date de paie : 2026-08-29", "Période de paie : 2026-08-01 au 2026-08-15",
                       "Salaire brut 3 000,00", "Impôt fédéral 300,00", "Impôt du Québec 350,00", "RRQ 180,00",
                       "Assurance-emploi 40,00", "RQAP 15,00", "Total des retenues 885,00", "Salaire net 2 115,00"])
        self.assertEqual((s["gross"], s["tax"], s["cpp"], s["ei"], s["other"], s["net"], s["every"]),
                         (3000.0, 650.0, 180.0, 40.0, 15.0, 2115.0, "twice"))

    def test_cpp2_on_a_line_of_its_own_is_cpp(self):
        # one payroll site's layout (2026-12-10, a real stub read on the maintainer's computer, its
        # figures not kept): m/d/y dates, a "Taxes" line that is the sum of the four below it, and
        # the second additional CPP contribution printed apart. The figures here are made up.
        s = self.read(["Pay Period 11/16/2026 to 11/30/2026", "Pay Date 12/02/2026", "Pay Total $4,368.00",
                       "Gross income $6,500.00 $71,500.00", "Regular Pay $156,000.00/year $6,500.00 $71,500.00",
                       "Taxes ($2,132.00) ($23,452.00)", "Canada Pension Plan ($361.50) ($3,976.50)",
                       "Employment Insurance ($68.90) ($757.90)", "Federal Tax ($1,100.00) ($12,100.00)",
                       "Provincial Tax ($560.00) ($6,160.00)", "Second additional CPP contribution ($41.60) ($41.60)",
                       "Net income $4,368.00"])
        self.assertEqual((s["date"], s["every"], s["gross"], s["tax"], s["cpp"], s["ei"], s["net"]),
                         ("2026-12-02", "twice", 6500.0, 1660.0, 403.1, 68.9, 4368.0))

    def test_a_stub_that_does_not_close_is_refused(self):
        with self.assertRaises(ParseError):
            self.read(["Pay Date: 2026-08-29", "Gross Pay 4,100.00", "CPP 232.00", "Net Pay 2,900.00"])

    def test_a_bank_statement_is_not_a_pay_stub(self):
        with self.assertRaises(ParseError):
            self.read(["From July 24, 2026 to August 25, 2026", "Opening Balance 1,000.00", "Closing Balance 4.00"])


if __name__ == "__main__":
    unittest.main()
