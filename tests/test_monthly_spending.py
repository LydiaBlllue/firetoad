"""Monthly spending's headline (DESIGN.md §4, Spending), since 2026-12-12.

The headline was what was left of the everyday amount, a number that needs a plan first and
says again what the Budget page says. It is what the month cost now, fixed costs and everyday
spending under it, and the allowance is one row below, only for a user who has set one. These
hold the parts in place; what it looks like is walked in a browser.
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


def section(pg):
    i = PAGE.index('<section data-pg="' + pg + '"')
    return PAGE[i:PAGE.index("</section>", i)]


class TheHeadlineIsWhatTheMonthCost(unittest.TestCase):
    def test_the_headline_comes_first_and_the_allowance_under_it(self):
        s = section("cat")
        self.assertLess(s.index('id="spentBig"'), s.index('id="allowRow"'))
        self.assertNotIn('id="freeBig"', PAGE)                    # the old headline is gone
        self.assertNotIn('id="catTotal"', PAGE)                   # and the sentence it said again

    def test_the_headline_needs_no_plan(self):
        f = fn("renderCatPage")
        self.assertIn('$("spentBig")', f)
        self.assertNotIn("EVERYDAY", f)

    def test_the_allowance_shows_only_when_set(self):
        f = fn("renderFree")
        self.assertIn('$("allowRow").hidden = !set', f)
        self.assertLess(f.index("if(!set) return"), f.index("everydayOf("))

    def test_the_old_words_are_gone(self):
        for gone in ("cat.everyday.label", "cat.everyday.left_of", "cat.everyday.over"):
            self.assertNotIn(gone, WORDS)
        self.assertFalse([k for k in WORDS if k.startswith("cat.spent_line")])

    def test_every_key_it_reads_is_there_in_every_language(self):
        keys = set(re.findall(r'"(cat\.(?:allow|spent)\.[a-z_]+|cat\.committed)"', fn("renderFree") + fn("renderCatPage")))
        self.assertEqual(keys, {"cat.allow.label", "cat.allow.left", "cat.allow.over",
                                "cat.spent.label", "cat.spent.refunds", "cat.committed"})
        for k in keys:
            self.assertEqual(set(WORDS[k]), {"en", "zh", "fr"}, k)


if __name__ == "__main__":
    unittest.main()
