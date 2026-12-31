"""What the monthly panel and the setup say is what is true on the screen (DESIGN.md 6a, 2026-12-11).

The usability review found five sentences that had stopped being true, each left behind by a
later change: Done said "December's import is done" over three accounts' missing statements;
"2 answered" under one card that stood for two e-Transfers; the note about skipped cards shown
with none skipped; step 1's button said "Import 3 files" and opened the step that looks first;
the setup said "these five screens" after a sixth was added. Each is now worked out from what the
screen draws. The selftest's panel_words_check reads the same things back in a browser.
"""
import os
import re
import sys
import unittest

import _paths

SCRIPTS = os.path.join(_paths.SKILLS, "local-app", "scripts")
for _skill in ("local-app", "fetch-statements", "monthly-import"):
    sys.path.insert(0, os.path.join(_paths.SKILLS, _skill, "scripts"))
import panel  # noqa: E402
import identify  # noqa: E402
import strings  # noqa: E402

TEMPLATES = os.path.join(_paths.ROOT, "templates", "panel")


def read(name):
    with open(os.path.join(TEMPLATES, name), encoding="utf-8") as fh:
        return fh.read()


class ABankAtATime(unittest.TestCase):
    """The list a bank at a time, How to download beside what is missing (2026-12-15)."""
    ST = {"statements": [
        {"bank": "BMO", "state": "todo", "docs": [
            {"key": "Chequing 4471", "shown": "Primary Chequing \u00b74471", "missing": ["2026-11"], "gaps": [], "parser": "bmo_banking"},
            {"key": "MasterCard 5518", "shown": "MasterCard \u00b75518", "missing": [], "gaps": []}]},
        {"bank": "Tangerine", "state": "ok", "docs": [{"key": "Savings 1", "shown": "Savings \u00b70001", "missing": [], "gaps": []}]}],
        "exports": [{"from": "Wealthsimple", "key": "Holdings", "state": "inbox"}]}

    def setUp(self):
        self.html = "".join(panel.bank_block("zh", b, g) for b, g in panel.need_groups("zh", self.ST).items())

    def test_only_a_row_still_to_fetch_says_how_to_download(self):
        self.assertEqual(self.html.count('class="hq"'), 1)
        row = re.search(r'<li class="todo" data-check-need="todo">.*?<span class="nm" data-check-name>Primary Chequing \u00b74471</span>'
                        r'<div class="sub">缺少 11月<span class="hq">(.*?)</span></span></div>', self.html)
        self.assertIsNotNone(row)
        self.assertIn(">如何下载</button>", row.group(1))
        self.assertIn("Statements", row.group(1))                # the bank's own way, from parsers/support.py
        self.assertNotIn("BMO", row.group(1))                    # its name is the heading above

    def test_up_to_date_is_a_green_check_beside_a_row_still_to_fetch(self):
        self.assertRegex(self.html, r'<li class="done" data-check-need="done"><span class="mk" aria-hidden="true"><svg .*?</svg></span><div>'
                                    r'<span class="nm" data-check-name>MasterCard \u00b75518</span><div class="sub">已是最新</div></div></li>')

    def test_months_in_a_row_are_one_span(self):
        self.assertEqual(strings.months("zh", ["2026-10", "2026-11", "2026-12"]), "10\u201312月")
        self.assertEqual(strings.months("en", ["2026-10", "2026-11", "2026-12"]), "Oct\u2013Dec")
        self.assertEqual(strings.months("zh", ["2026-09", "2026-11"]), "9月、11月")
        self.assertEqual(strings.months("zh", ["2026-10", "2026-11"]), "10月、11月")          # two are said one by one
        self.assertEqual(strings.months("zh", ["2025-11", "2025-12", "2026-01"]), "11月\u20131月")   # across a year, each its 月

    def test_how_to_download_opens_a_box_over_the_page(self):
        page = read("panel.html")
        self.assertIn(".hq .pop{position:absolute;", page)          # under its row, over the page: nothing below moves
        self.assertIn("document.querySelectorAll('.hq .q[aria-expanded=\"true\"]')", page)
        self.assertIn("if (ev.key === 'Escape') shutAll(null);", page)


class FilesNothingNames(unittest.TestCase):
    """A file nothing names is one of three, said apart (2026-12-15)."""
    REG = {"documents": [{"key": "Chequing 4471", "parser": "bmo_banking"}], "accounts": []}

    def row(self, code, kind="pdf", name="x.pdf"):
        return {"name": name, "path": "/nowhere/" + name, "code": code, "kind": kind, "label": None, "pending": False}

    def test_what_can_never_be_imported(self):
        never = lambda *a: identify.never(self.row(*a), self.REG)
        self.assertTrue(never("empty", "csv", "x.csv"))
        self.assertTrue(never("not_yet", "csv", "x.csv"))
        self.assertTrue(never("unread", "image", "x.png"))                # a picture: nothing reads one
        self.assertTrue(never("no_ofx_doc", "ofx", "x.ofx"))             # no OFX document to be
        self.assertFalse(never("unread"))                                # a PDF document it could be: asked
        self.assertTrue(identify.never(self.row("unread"), {"documents": []}))
        self.assertFalse(never("pypdf"))                                 # this computer, not the file
        self.assertFalse(never("new_account"))
        self.assertFalse(never("ambiguous"))
        self.assertFalse(identify.never(dict(self.row("empty"), label="Chequing"), self.REG))

    def test_the_three_are_said_apart_and_none_in_red(self):
        for cls, said in (("never", "不会导入"), ("later", "暂时无法读取"), ("asks", "请选择账户")):
            self.assertEqual(strings.t("zh", "file_" + cls), said)
        page = read("panel.html")
        self.assertIn(".file .is{color:var(--muted)}", page)
        self.assertIn(".file.asks .is{color:var(--warn)", page)
        self.assertNotRegex(page, r"\.file\.(never|later) \.is")
        self.assertNotIn("not_read", strings.S)

    def test_the_end_names_what_went_to_the_trash(self):
        job = {"verb": "import", "done": True, "result": {"trashed": ["a.png", "b.csv"]}}
        self.assertEqual(panel.binned("zh", job), '<p class="note">以下文件无法导入，已移到废纸篓：a.png、b.csv。</p>')
        self.assertEqual(panel.binned("zh", dict(job, done=False)), "")
        self.assertEqual(panel.binned("zh", dict(job, verb="sync")), "")
        self.assertEqual(panel.binned("zh", None), "")


class Cards(unittest.TestCase):
    """The deck is drawn by the page; these hold the lines the count and the note depend on."""

    def setUp(self):
        self.page = read("panel.html")

    def test_answered_counts_cards_not_rows(self):
        m = re.search(r"function answer\(it, ch\)\{.*?\n    \}", self.page, re.S)
        self.assertIsNotNone(m, "answer(it, ch) is gone")
        body = m.group(0)
        # counted in mark(), once for the card, whether answered now or before the page loaded again
        mark = re.search(r"function mark\(it, ch\)\{.*?\n    \}", self.page, re.S).group(0)
        self.assertIn("if (!it.done) { it.done = true; answered++; }", mark)
        self.assertEqual(body.count("mark(it, ch);"), 1)
        self.assertNotRegex(body, r"members \|\| \[it\]\)\.forEach\(function\(m\)\{[^}]*answered\+\+",
                            "the count is of rows again: one card for two e-Transfers says 2 answered")
        self.assertNotRegex(body, r"forEach\([^;]*mark\(")

    def test_the_skip_note_is_said_only_with_something_skipped(self):
        self.assertIn("skipped ? TN('unanswered_keep', {n: skipped}) : ''", self.page)
        self.assertIsNone(re.search(r'id="qkeep">[^<]', panel.questions("en", {"items": [{"kind": "merchant"}]})),
                          "the note is in the frame before anything was skipped")


class Setup(unittest.TestCase):

    def test_the_screens_are_counted_from_the_rail(self):
        self.assertIn("fmt(W.w_long_2, {n: NAMES.length - 1})", read("setup.html"))
        self.assertNotRegex(strings.t("zh", "w_long_2"), r"[一二三四五六七八九]屏")


class PageStrings(unittest.TestCase):

    def test_each_key_the_page_needs_is_listed_once_and_has_words(self):
        keys = strings.JS_KEYS
        self.assertEqual(sorted(k for k in set(keys) if keys.count(k) > 1), [])
        self.assertEqual([k for k in keys if not any(f in strings.S for f in (k, k + "_one", k + "_many"))], [])


if __name__ == "__main__":
    unittest.main()
