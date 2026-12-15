"""The marks the selftest reads the panel by are the marks the panel writes.

The selftest's panel checks read rows, files and the result in a real browser. Until 2026-12-15
they found them by class (tr.todo); step 1's list became li, the check found no rows, took that
for "nothing missing" and reported Done wrong. Now the panel writes data-check-* attributes that
say what a thing is, not how it looks, and the selftest reads only those. This test ties the two
sides: every data-check-* name (and value) the selftest asks for is one the panel writes, so a
rename on one side fails here in a second instead of in a ten-minute selftest, or not at all.
"""
import os
import re
import sys
import unittest

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402

SELFTEST = os.path.join(_paths.SKILLS, "workspace-checks", "scripts", "selftest.py")
PANEL_PY = os.path.join(_paths.SKILLS, "local-app", "scripts", "panel.py")
PANEL_HTML = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")

ASKED = re.compile(r'\[(data-check-[a-z-]+)(?:=\\*"([a-z]+)\\*")?\]')


def read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


class SameMarks(unittest.TestCase):

    def setUp(self):
        self.asked = set(ASKED.findall(read(SELFTEST)))
        rows = {"BMO": {"rows": [("Chequing", "a newer one", "todo", "how"), ("Visa", "", "done", ""),
                                 ("Savings", "", "in", "")]}}
        self.written = read(PANEL_PY) + read(PANEL_HTML) + panel.by_bank("en", rows)

    def test_the_selftest_reads_the_panel_by_marks(self):
        names = {n for n, _ in self.asked}
        self.assertTrue({"data-check-list", "data-check-need", "data-check-name", "data-check-file",
                         "data-check-result", "data-check-done"} <= names, names)

    def test_every_mark_the_selftest_reads_is_written(self):
        for name, value in sorted(self.asked):
            with self.subTest(mark=name, value=value):
                self.assertIn(f'{name}="{value}"' if value else name, self.written)

    def test_no_class_is_read_for_step_1s_rows_or_done(self):
        # in a selector the check passes to the page (quoted), not in the prose that tells the story
        quoted = re.findall(r"""['"][^'"\n]*(?:li\.todo|tr\.todo|tr\.wait|\.rcard \.kv)""", read(SELFTEST))
        self.assertEqual(quoted, [])


if __name__ == "__main__":
    unittest.main()
