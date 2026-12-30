"""statements.py — one row per statement, and the gaps between them (FINANCE.md §4a). One test
per rule."""
import unittest
import _paths  # noqa: F401
import statements as st


def rec(stmt, frm, to, opening, closing, account="chq"):
    return st.record(account, stmt, frm, to, opening, closing)


JAN = rec("C/20260105", "2025-12-06", "2026-01-05", 100, 200)
FEB = rec("C/20260205", "2026-01-06", "2026-02-05", 200, 300)
APR = rec("C/20260405", "2026-03-06", "2026-04-05", 450, 500)
# a bank whose statements share the boundary day
JUL = rec("R/20260724", "2026-06-25", "2026-07-24", 400, 500, "rbc")
AUG = rec("R/20260825", "2026-07-24", "2026-08-25", 500, 700, "rbc")
SEP = rec("R/20260925", "2026-08-25", "2026-09-25", 700, 650, "rbc")


class Judge(unittest.TestCase):

    def test_equal_balances_meet_whatever_the_dates(self):
        quiet = rec("C/20260605", "2026-05-06", "2026-06-05", 500, 520)
        self.assertEqual(st.judge(APR, quiet), "continuous")
        self.assertEqual(st.judge(JAN, rec("C/20260405", "2026-03-06", "2026-04-05", 200, 210)), "continuous")

    def test_unequal_with_more_than_seven_days_between_is_a_gap(self):
        self.assertEqual(st.judge(FEB, APR), "gap")

    def test_unequal_and_touching_is_a_mismatch(self):
        self.assertEqual(st.judge(JAN, rec("C/20260205", "2026-01-06", "2026-02-05", 250, 300)), "mismatch")

    def test_seven_days_or_fewer_between_is_still_a_mismatch(self):
        self.assertEqual(st.hole(JAN, rec("X", "2026-01-13", "2026-02-05", 250, 300)), 7)
        self.assertEqual(st.judge(JAN, rec("X", "2026-01-13", "2026-02-05", 250, 300)), "mismatch")
        self.assertEqual(st.judge(JAN, rec("X", "2026-01-14", "2026-02-05", 250, 300)), "gap")

    def test_a_missing_balance_is_not_compared(self):
        self.assertIsNone(st.judge(rec("K/1", "2026-01-01", "2026-01-31", None, None), FEB))


class Gaps(unittest.TestCase):

    def test_a_gap_carries_its_days_its_balances_and_the_difference(self):
        g, = st.gaps([JAN, FEB, APR])
        self.assertEqual((g["from"], g["to"], g["before"], g["after"], g["diff"]),
                         ("2026-02-06", "2026-03-05", 300, 450, 150))
        self.assertEqual((g["prev"], g["next"]), ("C/20260205", "C/20260405"))

    def test_every_month_a_gap_touches(self):
        g, = st.gaps([JAN, FEB, APR])
        self.assertEqual(st.months(g), ["2026-02", "2026-03"])
        self.assertEqual(st.months({"from": "2025-12-20", "to": "2026-01-02"}), ["2025-12", "2026-01"])

    def test_a_late_statement_that_meets_both_sides_closes_it(self):
        mar = rec("C/20260305", "2026-02-06", "2026-03-05", 300, 450)
        self.assertEqual(st.gaps([JAN, FEB, APR, mar]), [])

    def test_one_that_meets_one_side_shrinks_it(self):
        feb_end = rec("C/20260220", "2026-02-06", "2026-02-20", 300, 400)
        g, = st.gaps([JAN, FEB, APR, feb_end])
        self.assertEqual((g["from"], g["to"], g["before"]), ("2026-02-21", "2026-03-05", 400))

    def test_one_that_meets_neither_side_splits_it(self):
        mid = rec("C/20260225", "2026-02-15", "2026-02-25", 350, 360)
        self.assertEqual([(g["from"], g["to"]) for g in st.gaps([JAN, FEB, APR, mid])],
                         [("2026-02-06", "2026-02-14"), ("2026-02-26", "2026-03-05")])

    def test_the_days_a_download_covers_are_not_missing(self):
        # an account that keeps only its balance: a download over months its statements cover too
        dl = rec("C_OFX/20260420", "2026-01-20", "2026-04-20", 210, 640)
        self.assertEqual([(g["from"], g["to"]) for g in st.gaps([JAN, FEB, APR])], [("2026-02-06", "2026-03-05")])
        self.assertEqual(st.gaps([JAN, FEB, APR, dl]), [])
        late = rec("C_OFX/20260420", "2026-02-20", "2026-04-20", 350, 640)               # from February 20 only
        self.assertEqual([(g["from"], g["to"]) for g in st.gaps([JAN, FEB, APR, late])], [("2026-02-06", "2026-02-19")])

    def test_accounts_are_never_compared_with_each_other(self):
        self.assertEqual(st.gaps([JAN, rec("S/20260405", "2026-03-06", "2026-04-05", 9, 9, account="sav")]), [])

    def test_where_a_ledger_chain_may_jump(self):
        self.assertEqual(st.breaks([JAN, FEB, APR]), {("C/20260205", "C/20260405")})


class Fits(unittest.TestCase):

    def test_a_statement_after_a_gap_fits(self):
        self.assertIsNone(st.fits([JAN, FEB], APR))

    def test_one_that_overlaps_a_statement_filed_does_not(self):
        why, other = st.fits([JAN, FEB], rec("C/20260210", "2026-01-20", "2026-02-10", 250, 320))
        self.assertEqual((why, other["statement"]), ("overlap", "C/20260205"))

    def test_one_that_does_not_meet_its_neighbour_does_not(self):
        why, other = st.fits([JAN], rec("C/20260205", "2026-01-06", "2026-02-05", 250, 300))
        self.assertEqual((why, other["statement"]), ("mismatch", "C/20260105"))

    def test_history_before_the_first_statement_fits_when_it_meets(self):
        self.assertIsNone(st.fits([JAN, FEB], rec("C/20251205", "2025-11-06", "2025-12-05", 50, 100)))

    def test_the_same_statement_again_is_not_an_overlap(self):
        self.assertIsNone(st.fits([JAN, FEB], FEB))

    # a bank that prints the day one statement closes as the day the next opens (2026-12-08)
    def test_a_shared_boundary_day_is_where_two_statements_meet(self):
        self.assertFalse(st.overlaps(JUL, AUG))
        self.assertEqual(st.hole(JUL, AUG), -1)
        self.assertEqual(st.judge(JUL, AUG), "continuous")
        self.assertIsNone(st.fits([JUL], AUG))
        self.assertIsNone(st.fits([AUG], JUL), "and the earlier one arriving late")

    def test_a_late_one_between_two_that_share_its_days_closes_the_gap(self):
        self.assertEqual([(g["from"], g["to"]) for g in st.gaps([JUL, SEP])], [("2026-07-25", "2026-08-24")])
        self.assertIsNone(st.fits([JUL, SEP], AUG))
        self.assertEqual(st.place([JUL, SEP], AUG)[:2], (JUL, SEP))
        self.assertEqual(st.gaps([JUL, AUG, SEP]), [])
        self.assertEqual(st.mismatches([JUL, AUG, SEP]), [])

    def test_a_shared_day_with_unequal_balances_is_a_mismatch(self):
        why, other = st.fits([JUL], rec("R/20260825", "2026-07-24", "2026-08-25", 510, 700, "rbc"))
        self.assertEqual((why, other["statement"]), ("mismatch", "R/20260724"))

    def test_a_shared_day_no_balance_proves_is_held_as_an_overlap(self):
        bare = rec("R/20260825", "2026-07-24", "2026-08-25", None, 700, "rbc")
        why, other = st.fits([JUL], bare)
        self.assertEqual((why, other["statement"]), ("overlap", "R/20260724"))
        self.assertEqual(st.mismatches([JUL, bare]), [(JUL, bare)])

    def test_more_than_the_boundary_day_in_common_is_still_an_overlap(self):
        why, other = st.fits([JUL], rec("R/20260825", "2026-07-23", "2026-08-25", 500, 700, "rbc"))
        self.assertEqual((why, other["statement"]), ("overlap", "R/20260724"))


class FromLedger(unittest.TestCase):

    def test_balances_from_the_rows_the_period_from_the_tags(self):
        rows = [{"date": "2026-01-02", "amount": "50", "balance": "150", "statement": "C/20260105"},
                {"date": "2026-01-20", "amount": "-10", "balance": "140", "statement": "C/20260205"}]
        a, b = st.from_ledger(rows, "chq")
        self.assertEqual((a["from"], a["to"], a["opening"], a["closing"]), ("2025-12-06", "2026-01-05", 100, 150))
        self.assertEqual((b["from"], b["opening"], b["closing"]), ("2026-01-06", 150, 140))


if __name__ == "__main__":
    unittest.main()
