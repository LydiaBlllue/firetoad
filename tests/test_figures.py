"""dashboards/figures.md: today's figures, written by rebuild.py beside the page (2026-12-15)."""
import unittest

import _paths  # noqa: F401
import rebuild


def out(plan_base=2950, invest=2300, everyday=1500):
    flows = [{"kind": "income", "amount": 6000},
             {"kind": "saving", "to": "broker", "amount": invest},
             {"kind": "everyday", "amount": everyday}]
    return {"INVEST": {"netWorth": 100000, "portfolio": 90000, "dryPct": 16.6},
            "FOREIGN": {"inHome": 3465}, "PLAN_BASE_DEFAULT": plan_base,
            "FUNDS": {"plan": {"flows": flows}},
            "FIRE": {"target": 885000, "pct": 10.2, "gap": 795000}}


class Figures(unittest.TestCase):

    def test_every_row_is_written_once_with_its_value(self):
        text = rebuild.figures_text(out())
        for key, _label, _src in rebuild.FIGURE_ROWS:
            self.assertEqual(text.count(f"| {key} |"), 1, key)
        self.assertIn("| net_worth | Net worth | $103,465 |", text)
        self.assertIn("| progress | Progress | 10.2% |", text)

    def test_no_planning_figure_leaves_its_shares_not_set(self):
        val = rebuild.figure_values(out(plan_base=None))
        for k in ("plan_base", "fire_target", "progress", "gap"):
            self.assertEqual(val[k], rebuild.NOT_SET, k)
        self.assertEqual(val["portfolio"], "$90,000")

    def test_an_amount_never_given_is_not_set_not_zero(self):
        val = rebuild.figure_values(out(invest=None, everyday=None))
        self.assertEqual((val["invest_monthly"], val["everyday"]), (rebuild.NOT_SET, rebuild.NOT_SET))

    def test_the_shares_are_the_two_written_as_a_percentage(self):
        val = rebuild.figure_values(out())
        self.assertEqual({k for k, v in val.items() if v.endswith("%")}, rebuild.FIGURE_SHARES)


if __name__ == "__main__":
    unittest.main()
