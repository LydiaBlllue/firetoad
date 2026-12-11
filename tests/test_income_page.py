"""Investment income on Income (DESIGN.md §4, Income; FINANCE.md §2), since 2026-12-11.

It was a page of its own, which summed every year under a card named for this one (#147) and
averaged only the months that paid (#148). These hold the parts in place: the page is gone and
its link opens Income, every figure reads the year on the pills, and the cards that averaged are
not there to come back. What it looks like is walked in a browser.
"""
import json
import os
import re
import unittest

import _paths

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
WORDS = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))


def fn(name):
    i = PAGE.index("function " + name + "(")
    return PAGE[i:PAGE.index("\n}\n", i)]


class ThePageIsGone(unittest.TestCase):
    def test_no_investment_income_page(self):
        self.assertNotIn('data-pg="wsinc"', PAGE)
        self.assertNotIn('{k:"wsinc"', PAGE)
        self.assertNotIn("renderWsInc", PAGE)
        self.assertIn('wsinc:"income"', PAGE)                             # an old link opens Income
        self.assertFalse([k for k in WORDS if k.startswith("wsinc.") or k == "nav.wsinc"])

    def test_no_average_and_no_share_of_spending(self):
        # an average over the months that paid came out too high (#148); what investment income
        # covers is a FIRE question, not a record's
        for gone in ("card_month_avg", "card_share", "closed_months", "usualMonth() ?"):
            self.assertNotIn(gone, fn("renderIncHold") + fn("invSplit"), gone)


class EveryFigureIsTheYears(unittest.TestCase):
    def test_both_read_the_year_on_the_pills(self):
        self.assertIn("const invYear = () => WSINC.filter(m => m.ym.startsWith(viewYear));", PAGE)
        for name in ("invSplit", "renderIncHold"):
            body = fn(name)
            self.assertIn("invYear()", body, name)
            self.assertNotIn("WSINC.reduce", body, name)                  # nothing summed across years (#147)
            self.assertNotIn("WSINC.forEach", body, name)

    def test_the_split_sits_under_the_investment_row_and_the_card_follows_the_year(self):
        self.assertIn('(x[0] === "Investment" ? invSplit() : "")', PAGE)
        self.assertIn("renderIncHold();\n  renderChq();", fn("renderYr"))
        self.assertIn('$("secIncHold").hidden = !all.length;', fn("renderIncHold"))   # no dividend, no card


class TheWords(unittest.TestCase):
    def test_every_key_the_two_read_is_there_in_every_language(self):
        keys = set(re.findall(r'"(income\.inv\.[a-z_]+)"', fn("invSplit") + fn("renderIncHold")))
        self.assertIn("income.inv.by_holding", keys)
        for k in keys:
            for lang in ("en", "zh", "fr"):
                self.assertTrue(WORDS[k][lang], (k, lang))


if __name__ == "__main__":
    unittest.main()
