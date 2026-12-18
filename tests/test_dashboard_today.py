"""A dashboard left open past midnight brings itself to today (2026-12-04).

The page's "today" is the day it was built, and the app builds it for today before serving it
(tests/test_today.py). A tab that stays open is not served again, so the page loads itself again
the next time it is looked at on a later day — only when the app serves it, only after the app
has answered, never for the demo — and says nothing. A page that arrives already behind is one
the app could not build for today: it says so in one line and does not reload itself.

Whether a day really passes this way is measured in a browser with its clock moved (by hand:
the tests here use no browser); this only fails if the page loses a part of the rule, or the
sentence it says.
"""
import json
import os
import re
import unittest

import _paths

TEMPLATES = os.path.join(_paths.ROOT, "templates", "dashboards")


class Today(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(TEMPLATES, "finance_dashboard.html"), encoding="utf-8") as fh:
            cls.page = fh.read()
        with open(os.path.join(TEMPLATES, "strings.json"), encoding="utf-8") as fh:
            cls.words = json.load(fh)
        m = re.search(r"const dayBehind = \(\) => ([^;]+);", cls.page)
        cls.behind = m.group(1) if m else ""
        m = re.search(r'addEventListener\("DOMContentLoaded", \(\) => \{\n  if\(dayBehind\(\)\)\{(.*?)\n\}\);', cls.page, re.S)
        cls.block = m.group(0) if m else ""

    def test_behind_means_the_page_s_day_is_before_the_browser_s(self):
        self.assertTrue(self.behind, "the rule is gone")
        self.assertIn('TODAY < new Date().toLocaleDateString("en-CA")', self.behind)

    def test_only_a_page_the_app_serves(self):
        # the live demo on the website has nothing to reload from (and a page opened from disk is not drawn)
        self.assertRegex(self.page, r'const SERVED = location\.protocol\.startsWith\("http"\) && /\\/t\\/\[\^/\]\+\\//\.test\(location\.pathname\);')
        self.assertTrue(self.behind.startswith("SERVED &&"))

    def test_never_the_demo_whose_today_is_its_own_newest_data(self):
        # a folder not set up is marked demo too, and is built for the calendar's today: it counts
        self.assertIn("!(PROFILE.demo && !PROFILE.blank)", self.behind)

    def test_a_template_s_empty_day_is_not_behind(self):
        self.assertIn(r"/^\d{4}-\d{2}-\d{2}$/.test(TODAY)", self.behind)

    def test_it_reloads_only_after_the_app_has_answered(self):
        # a reload from an app that has quit would put the browser's error where the page was
        self.assertTrue(self.block, "the block is gone")
        self.assertRegex(self.block, r'fetch\("api/ping"\)\.then\(r => \{ if\(!r\.ok\) throw new Error\(r\.status\); location\.reload\(\); \}\)')
        self.assertEqual(self.block.count("location.reload()"), 1)

    def test_it_looks_when_the_page_is_looked_at_and_not_while_hidden(self):
        for event in ('document.addEventListener("visibilitychange", look)', 'addEventListener("focus", look)', 'addEventListener("pageshow", look)'):
            self.assertIn(event, self.block)
        self.assertIn("document.hidden", self.block)

    def test_a_page_that_arrives_behind_says_so_and_does_not_reload_itself(self):
        # the app could not build it for today; loading it again would only ask again
        first = self.block.split("let asking")[0]
        self.assertIn('noteBox(T("shell.day_behind", {date: dShort(TODAY)}))', first)
        self.assertRegex(first, r"n\.hidden = false;\s*return;")
        self.assertNotIn("reload", first)
        self.assertIn('<div id="dayNote" hidden', self.page)

    def test_the_sentence_is_there_in_both_languages_with_the_day(self):
        s = self.words["shell.day_behind"]
        for lang in ("en", "zh"):
            self.assertIn("{date}", s[lang])
        # "data as of" / 截至 is the header's, for how far the statements reach: not this line's
        self.assertNotIn("as of", s["en"].lower())
        self.assertNotIn("截至", s["zh"])


if __name__ == "__main__":
    unittest.main()
