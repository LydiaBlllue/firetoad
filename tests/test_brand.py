"""The product's name on a screen is one string, `shell.brand`, in the page's language (DESIGN.md §1).

Until 2026-12-11 the dashboard said FIRE蛙 in Chinese while the monthly import and the setup
beside it said "FIRE Toad", typed into their markup. The maintainer: FIRE蛙 inside the app. The
app's file, its folder and its logs keep the one name the system shows (app.py APP_NAME).
"""
import glob
import os
import re
import sys
import unittest

import _paths

TEMPLATES = os.path.join(_paths.ROOT, "templates", "panel")
SCRIPTS = os.path.join(_paths.SKILLS, "local-app", "scripts")
sys.path.insert(0, SCRIPTS)
import strings  # noqa: E402


def code_lines(text):
    """The lines that are not comments: what can reach a screen."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return [ln for ln in text.splitlines() if not ln.strip().startswith(("//", "#"))]


class Brand(unittest.TestCase):

    def test_the_panel_says_the_dashboards_name_in_each_language(self):
        self.assertEqual(strings.t("zh", "brand"), "FIRE蛙")
        self.assertEqual(strings.t("en", "brand"), "FIRE Toad")

    def test_no_screen_template_types_the_name(self):
        for p in glob.glob(os.path.join(TEMPLATES, "*.html")):
            typed = [ln.strip()[:90] for ln in code_lines(open(p, encoding="utf-8").read()) if "FIRE Toad" in ln]
            self.assertEqual(typed, [], os.path.basename(p) + " types the name; it reads `brand`")

    def test_no_screen_is_drawn_with_the_name_typed(self):
        # markup the panel builds: ">FIRE Toad<" or a fill value of "FIRE Toad"
        for name in ("panel.py", "server.py"):
            text = open(os.path.join(SCRIPTS, name), encoding="utf-8").read()
            self.assertIsNone(re.search(r'>FIRE Toad<|": "FIRE Toad"', text), name + " types the name into a screen")


if __name__ == "__main__":
    unittest.main()
