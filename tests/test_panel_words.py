"""What the monthly panel and the setup say is what is true on the screen (DESIGN.md 6a, 2026-12-11).

The usability review found five sentences that had stopped being true, each left behind by a
later change: Done said "December's import is done" over three accounts' missing statements;
"2 answered" under one card that stood for two e-Transfers; the note about skipped cards shown
with none skipped; step 1's button said "Import 3 files" and opened the step that looks first;
the setup said "these five screens" after a sixth was added. Each is now worked out from what the
screen draws. The selftest's panel_words_check reads the same things back in a browser.
"""
import html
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
REC = {"date": "2026-12-11"}
SHORT = {"statements": [{"bank": "BMO", "state": "todo", "docs": [
    {"key": "Chequing 4471", "shown": "Primary Chequing ·4471", "missing": ["2026-10", "2026-11"], "gaps": []},
    {"key": "MasterCard 5518", "shown": "MasterCard ·5518", "missing": [], "gaps": [{"from": "2026-05-21", "to": "2026-06-20"}]},
    {"key": "Savings 9032", "shown": "Savings Amplifier ·9032", "missing": [], "gaps": []}]}]}


def read(name):
    with open(os.path.join(TEMPLATES, name), encoding="utf-8") as fh:
        return fh.read()


class Done(unittest.TestCase):

    def test_a_month_with_nothing_missing_says_done(self):
        h = html.unescape(panel.done_head("en", REC, [], []))
        self.assertIn("December's import is done.", h)
        self.assertNotIn("doneshort", h)

    def test_what_is_still_missing_is_said_first_and_named(self):
        _, need, _ = panel.need_table("en", SHORT)
        self.assertEqual([x[1] for x in need], ["Primary Chequing \u00b74471", "MasterCard \u00b75518"])
        h = html.unescape(panel.done_head("en", REC, [], need))
        self.assertIn("Imported. 2 things are still missing.", h)
        self.assertNotIn("is done", h)
        self.assertIn('data-go="1"', h)                 # the way back to step 1

    def test_done_lists_exactly_step_1s_rows_still_needed(self):
        st = dict(SHORT, exports=[{"from": "Wealthsimple", "key": "Holdings", "state": "todo"}])
        step1, need, _ = panel.need_table("zh", st)
        done = panel.done_head("zh", REC, [], need)
        todo = lambda h: re.findall(r'<li class="todo" data-check-need="todo">(.*?)</li>', h)
        self.assertEqual(todo(step1), todo(done))
        self.assertEqual(len(todo(done)), 3)
        self.assertIn("尚缺 3 项", done)


class ABankAtATime(unittest.TestCase):
    """Step 1 a bank at a time, How to download a ? beside the row it is for (2026-12-15)."""
    ST = {"statements": [
        {"bank": "BMO", "state": "todo", "docs": [
            {"key": "Chequing 4471", "shown": "Primary Chequing \u00b74471", "missing": ["2026-11"], "gaps": [], "parser": "bmo_banking"},
            {"key": "MasterCard 5518", "shown": "MasterCard \u00b75518", "missing": [], "gaps": []}]},
        {"bank": "Tangerine", "state": "ok", "docs": [{"key": "Savings 1", "shown": "Savings \u00b70001", "missing": [], "gaps": []}]}],
        "exports": [{"from": "Wealthsimple", "key": "Holdings", "state": "inbox"}]}

    def test_each_bank_is_a_heading_over_its_rows(self):
        h, need, _ = panel.need_table("zh", self.ST)
        self.assertEqual(re.findall(r'<div class="grp">(.*?)</div>', h), ["BMO", "Tangerine", "Wealthsimple"])
        self.assertEqual(len(need), 1)

    def test_only_a_row_still_to_fetch_carries_the_question_mark(self):
        h, _, _ = panel.need_table("zh", self.ST)
        self.assertEqual(h.count('class="hq"'), 1)
        row = re.search(r'<li class="todo" data-check-need="todo">.*?<span class="nm" data-check-name>Primary Chequing \u00b74471</span><span class="hq">(.*?)</span></span>'
                        r'<div class="sub">缺少 11月</div>', h)
        self.assertIsNotNone(row)
        self.assertIn('aria-label="如何下载？"', row.group(1))
        self.assertIn("Statements", row.group(1))                # the bank's own way, from parsers/support.py
        self.assertNotIn("BMO", row.group(1))                    # its name is the heading above
        self.assertNotIn("<details", h)                           # nothing folds open under the table

    def test_up_to_date_is_a_green_check_and_a_bank_all_up_to_date_is_one_line(self):
        h, _, _ = panel.need_table("zh", self.ST)
        item = lambda cls, rest: re.search(r'<li class="' + cls + r'" data-check-need="' + cls + r'"><span class="mk" aria-hidden="true"><svg [^>]*>.*?</svg></span><div>' + rest + '</div></li>', h)
        self.assertTrue(item("done", '<span class="nm" data-check-name>MasterCard \u00b75518</span><div class="sub">已是最新</div>'))
        self.assertTrue(item("done", '<span class="nm">已是最新</span>'))     # Tangerine, all up to date: one row
        self.assertNotIn("Savings \u00b70001", h)
        self.assertTrue(item("in", '<span class="nm" data-check-name>Holdings</span><div class="sub">已添加</div>'))

    def test_months_in_a_row_are_one_span(self):
        self.assertEqual(strings.months("zh", ["2026-10", "2026-11", "2026-12"]), "10\u201312月")
        self.assertEqual(strings.months("en", ["2026-10", "2026-11", "2026-12"]), "Oct\u2013Dec")
        self.assertEqual(strings.months("zh", ["2026-09", "2026-11"]), "9月、11月")
        self.assertEqual(strings.months("zh", ["2026-10", "2026-11"]), "10月、11月")          # two are said one by one
        self.assertEqual(strings.months("zh", ["2025-11", "2025-12", "2026-01"]), "11月\u20131月")   # across a year, each its 月

    def test_the_question_mark_opens_a_box_over_the_page(self):
        page = read("panel.html")
        self.assertIn(".hq .pop{position:absolute;left:28px;top:calc(100% - 2px);", page)   # under its row, over the page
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
        self.assertIn("table.tbl tr.asks td.is{color:var(--warn)", page)
        self.assertIn("table.tbl tr.never td.is,table.tbl tr.later td.is{color:var(--muted)", page)
        self.assertNotIn("not_read", strings.S)

    def test_done_names_what_went_to_the_trash(self):
        job = {"verb": "import", "done": True, "result": {"trashed": ["a.png", "b.csv"]}}
        self.assertEqual(panel.binned("zh", job), '<p class="note">以下文件无法导入，已移到废纸篓：a.png、b.csv。</p>')
        self.assertEqual(panel.binned("zh", dict(job, done=False)), "")
        self.assertEqual(panel.binned("zh", dict(job, verb="sync")), "")
        self.assertEqual(panel.binned("zh", None), "")


class TheWayOn(unittest.TestCase):
    """A step's way on is bottom right and says it goes on (2026-12-15)."""

    def test_it_says_next_and_what(self):
        self.assertEqual(strings.t("zh", "next_to", what=strings.t("zh", "v_name_2")), "下一步：检查并导入 \u2192")
        self.assertIn(">下一步：检查并导入 \u2192<", panel.way_on("zh", [{}], "归类 1 笔转账", ""))   # the step's name, not its heading
        self.assertNotIn("下一步", panel.way_on("zh", [], "", ""))       # the dashboard is not a step

    def test_it_is_on_the_right(self):
        page = read("panel.html")
        self.assertIn(".act.end{justify-content:flex-end}", page)
        self.assertIn('<div class="act end">\n      <button type="button" class="btn primary big" id="go"', page)
        self.assertIn('<div class="act end" id="qend"', panel.questions("zh", {"items": [{"n": 1}]}, False))


class Steps(unittest.TestCase):

    def test_the_step_line_counts_the_steps_and_the_bar_names_each_segment(self):
        # the step's name is the bar's and step 1's button's: the line says only where (2026-12-30)
        self.assertEqual(strings.t("zh", "v_step", i=2, n=panel.STEPS), "第 2 步，共 2 步")
        bars = panel.bars(2, "zh")
        self.assertEqual(re.findall(r'aria-label="([^"]+)"', bars), ["获取文件", "检查并导入"])

    def test_done_is_the_end_of_step_2_not_a_third_step(self):
        # 2026-12-19, the maintainer: Continue after Import, to a Done step, was one press too many
        self.assertEqual(re.findall(r'class="([^"]*)"', panel.bars(3, "zh")), ["done", "done"])
        self.assertNotIn("v_name_3", strings.S)
        page = read("panel.html")
        self.assertNotIn("goTo('after')", page)
        self.assertIn("function ended(){", page)
        self.assertIn("'/api/done?lang='", page)

    def test_step_1s_button_names_the_step_it_opens(self):
        self.assertEqual(strings.t("en", "next_to", what=strings.t("en", "v_name_2")), "Next: Check and import \u2192")
        self.assertNotIn("v1_go_one", strings.S)


class Cards(unittest.TestCase):
    """The deck is drawn by the page; these hold the lines the count and the note depend on."""

    def setUp(self):
        self.page = read("panel.html")

    def test_answered_counts_cards_not_rows(self):
        m = re.search(r"function answer\(it, ch\)\{.*?\n    \}", self.page, re.S)
        self.assertIsNotNone(m, "answer(it, ch) is gone")
        body = m.group(0)
        self.assertIn("if (!it.done) { it.done = true; answered++; }", body)
        self.assertNotRegex(body, r"members \|\| \[it\]\)\.forEach\(function\(m\)\{[^}]*answered\+\+",
                            "the count is of rows again: one card for two e-Transfers says 2 answered")

    def test_the_skip_note_is_said_only_with_something_skipped(self):
        self.assertIn("skipped ? TN('unanswered_keep', {n: skipped}) : ''", self.page)
        self.assertIsNone(re.search(r'id="qkeep">[^<]', panel.questions("en", {"items": [{"kind": "merchant"}]}, False)),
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
