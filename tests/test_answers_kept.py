"""An answer given on a card is kept while the page holds no question (testing 1.14.0).

The import page asked them too then: adding a file loaded it again, and until its look had ended it
held no question. It took every kept answer for one whose question was gone and dropped it, so the
questions were filed as their defaults. Now the setup's last step has the cards, and an answer is
still dropped only when it is sent or forgotten; the import sends none (2026-12-30).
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
        self.assertIn("/api/import", PAGE)
        self.assertIsNone(re.search(r"\banswers: ", PAGE))          # an import carries no answer
        self.assertIn("{set: given(), ok: true}", PAGE)
        self.assertIsNone(re.search(r"(?:answers|set): pending\b", PAGE))

    def test_is_drawn_as_answered_when_the_page_loads_again(self):
        # the cards began again at the first, none answered, and the end called them skipped (issue 287)
        self.assertIn("if (answers[i.n] && !i.auto) mark(i, answers[i.n]);", PAGE)
        self.assertIn("while (idx < deckItems.length && deckItems[idx].done) idx++;", PAGE)
        self.assertEqual(PAGE.count("answered++"), 2)      # in mark() alone: the card, and those it answers


if __name__ == "__main__":
    unittest.main()
