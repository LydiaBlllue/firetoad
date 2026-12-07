"""In the monthly panel the step changes only when the owner presses something (DESIGN.md 6a).

Until 2026-12-06 the page forgot which step the owner was on: nine things made it load again and
each time it came back on the first thing left to do, and two timers moved it on without a press.
What the page then does in a browser is walked by the selftest (panel_stays_check). This only
fails if the page loses the three things that walk depends on: the step in the address, no step
changed on a timer, and every step link going through the one function that knows the page may
be older than the folder.
"""
import os
import re
import unittest

import _paths

PANEL = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")


class Steps(unittest.TestCase):
    def setUp(self):
        self.page = open(PANEL, encoding="utf-8").read()

    def test_the_step_shown_is_written_into_the_address(self):
        m = re.search(r"function show\(v\)\{.*?\n  \}", self.page, re.S)
        self.assertIsNotNone(m, "show(v) is gone")
        self.assertIn("history.replaceState(null, '', location.pathname + location.search + '#v' + v)", m.group(0),
                      "show() no longer writes the step into the address: a page that loads again forgets it")

    def test_nothing_takes_the_step_out_of_the_address(self):
        self.assertNotIn("history.replaceState(null, '', location.pathname + location.search)", self.page,
                         "the step is taken out of the address again: the next load lands on the server's step")

    def test_no_step_is_changed_on_a_timer(self):
        for m in re.finditer(r"setTimeout\(function\(\)\{([^\n]*?)\}, *\d+\)", self.page):
            self.assertIsNone(re.search(r"\b(goTo|show|press)\(|location\.href", m.group(1)),
                              "a timer changes the step with no press: " + m.group(0)[:110])

    def test_every_step_link_goes_through_press(self):
        handlers = re.findall(r"querySelectorAll\('\[data-go\]'\)\.forEach\(function\(a\)\{ a\.onclick = function\(e\)\{ e\.preventDefault\(\); ([^;]+);", self.page)
        self.assertGreaterEqual(len(handlers), 2, "the step links' handlers are not where this test reads them")
        for h in handlers:
            self.assertTrue(h.startswith("press("), "a step link shows a step without asking whether the page is stale: " + h)

    def test_no_press_changes_the_step_while_something_runs(self):
        m = re.search(r"function press\(v\)\{ ([^\n]+)", self.page)
        self.assertIsNotNone(m, "press(v) is gone")
        self.assertTrue(m.group(1).startswith("if (running) return;"),
                        "a step can be pressed while an import runs: the page would be drawn from what the run is changing")

    def test_the_look_before_an_import_waits_for_the_reading(self):
        m = re.search(r"function autoDry\(\)\{\n\s*if \(([^\n]+)\) return;", self.page)
        self.assertIsNotNone(m, "autoDry's first line is not where this test reads it")
        self.assertIn("reading()", m.group(1), "the look before the import no longer waits for the files to be read")


if __name__ == "__main__":
    unittest.main()
