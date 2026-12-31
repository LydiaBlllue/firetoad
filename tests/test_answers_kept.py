"""An answer given on step 2 is kept while a file is added on step 1 (testing 1.14.0).

Adding the file loads the page again, and until its look has ended the page holds no question. The
page took every kept answer for one whose question was gone and dropped it, so Import sent none and
the questions were filed as their defaults. An answer is dropped only when it is sent or forgotten.
"""
import os
import re
import unittest

import _paths

with open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8") as fh:
    PAGE = fh.read()


def body(name):
    return re.search(r"^  function " + name + r"\(\)\{.*?(?:^  \}|\}$)", PAGE, re.M | re.S).group(0)


class AnAnswer(unittest.TestCase):

    def test_outlives_a_page_with_no_question_yet(self):
        self.assertNotIn("delete pending", PAGE)
        self.assertIn("answers[known[k].n] = pending[k]", body("adopt"))

    def test_is_sent_only_for_a_question_the_page_holds(self):
        self.assertIn("(Q.items || []).forEach", body("given"))
        self.assertIn("answers: given(), shown:", PAGE)
        self.assertIn("{set: given(), ok: true}", PAGE)
        self.assertIsNone(re.search(r"(?:answers|set): pending\b", PAGE))


if __name__ == "__main__":
    unittest.main()
