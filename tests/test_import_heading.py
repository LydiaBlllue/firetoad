# -*- coding: utf-8 -*-
"""Step 2 of the monthly panel says which stage the import is at (DESIGN.md 6a).

Until 2026-12-07 its heading was one sentence, "Import 2 files" / 「导入 2 个文件」, before the
import, while it ran and after it. Chinese has no tense, so once the import had ended the heading
could be read as the thing still to do. It also counted every file in the folder: with the one
file held back it said "Import 1 file" over "There is nothing new to import." And the label of
the files held back said "everything else was written" in the look, before anything was.

What the page shows in a browser is walked by the selftest (panel_stays_check). This holds the
words the maintainer chose, and that the page still has the three places that set the heading.
"""
import os
import sys
import unittest

import _paths

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import strings  # noqa: E402

PANEL = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")


class TheHeading(unittest.TestCase):
    AGREED = {                                   # the maintainer, 2026-12-07: imperative before, then the stage
        "v2_h_one": ("Import {n} file", "导入 {n} 个文件"),
        "v2_h_many": ("Import {n} files", "导入 {n} 个文件"),
        "v2_run_one": ("Importing {n} file…", "正在导入 {n} 个文件…"),
        "v2_run_many": ("Importing {n} files…", "正在导入 {n} 个文件…"),
        "v2_done_one": ("{n} file imported", "已导入 {n} 个文件"),
        "v2_done_many": ("{n} files imported", "已导入 {n} 个文件"),
        "v2_none_h": ("Nothing to import", "没有可导入的文件"),
        "r_held": ("Kept in the inbox ({n})", "留在文件夹中的文件（{n} 个）"),
        "r_none_read": ("nothing to import", "没有可导入的文件"),
        "go_done": ("The page is rebuilt.", "页面已重建。"),
    }

    def test_the_words_are_the_ones_agreed(self):
        for k, (en, zh) in self.AGREED.items():
            self.assertEqual((strings.S[k]["en"], strings.S[k]["zh"]), (en, zh), k)

    def test_every_language_has_each_stage(self):
        for k in self.AGREED:
            for lang in strings.S["go"]:                     # every language the panel is written in
                self.assertTrue(strings.S[k].get(lang), f"{k} has no {lang}")

    def test_the_page_is_sent_the_three_headings(self):
        sent = strings.js_strings("zh")
        for k in ("v2_h_one", "v2_h_many", "v2_run_one", "v2_run_many", "v2_done_one", "v2_done_many", "v2_none_h"):
            self.assertIn(k, sent, k)

    def test_the_page_sets_the_heading_at_each_stage(self):
        page = open(PANEL, encoding="utf-8").read()
        self.assertIn('<h2 id="v2h">{{V2_H}}</h2>', page)
        for call in ("head('idle', lookN)", "head('run', lookN)", "head('done', (job.result || {}).filed || 0)", "head('none', 0)"):
            self.assertIn(call, page, "the heading is no longer set here: " + call)
        self.assertIn("lookN = res.filed || 0", page, "the number is no longer the files that go to the archive")

    def test_nothing_to_import_is_said_once(self):
        # the heading says it; the line under it and the Files row said it twice more (2026-12-07)
        page = open(PANEL, encoding="utf-8").read()
        self.assertNotIn("dry_none", strings.S)
        self.assertNotIn("dry_none", page)
        self.assertIn("var nothing = !written && !files.length && !Object.keys(counts).length;", page)
        self.assertIn("if (!nothing) rbox.appendChild(el('div', 'qh'", page, "'This will be added' is drawn over nothing again")
        self.assertIn("if (!nothing) rbox.appendChild(el('div', 'kv', '<span class=\"k\">' + esc(T.r_files)", page,
                      "the Files row says 'nothing to import' under the heading that says it")
        self.assertIn("{ ihint.textContent = ''; head('none', 0);", page, "the line under the heading is written again")

    def test_with_nothing_to_import_the_way_on_is_a_button(self):
        # the step had only the bar at the top to leave by (2026-12-07); step 1's rule, one function
        import panel
        asks = panel.way_on("zh", [{"id": 1}], "归类 1 项", "/t/x")
        self.assertIn('data-go="3"', asks)
        self.assertIn("归类 1 项", asks)
        none = panel.way_on("zh", [], "没有要归类的", "/t/x")
        self.assertIn('href="/t/x/"', none)
        self.assertIn(strings.S["open_dash"]["zh"], none)
        page = open(PANEL, encoding="utf-8").read()
        self.assertIn("{{V2_NEXT}}", page)
        self.assertIn("head('none', 0); if (v2next) v2next.hidden = false; return; }", page,
                      "the look that finds nothing no longer shows the way on")

    def test_with_nothing_to_categorize_the_way_on_is_a_button(self):
        import panel
        done = panel.step4("zh", {"items": []}, {"date": "2026-09-05"}, "/t/x")
        self.assertIn('data-go="4"', done)
        self.assertIn(">" + strings.S["save_answers"]["zh"] + "</button>", done)
        never = panel.step4("zh", {"items": []}, None, "/t/x")      # the Done view would say only "no import yet"
        self.assertNotIn("data-go", never)
        self.assertIn('href="/t/x/"', never)
        self.assertIn(strings.S["open_dash"]["zh"], never)
        asks = panel.step4("zh", {"items": [{"id": 1}]}, None, "/t/x")
        self.assertNotIn("v3next", asks, "the cards have their own button at the end")

    def test_the_label_of_held_files_says_nothing_of_the_others(self):
        # it is shown in the look too, before anything is written
        for lang, text in strings.S["r_held"].items():
            self.assertNotRegex(text, r"[;；，,]", f"r_held ({lang}) is two statements again: {text}")


class OneNameForTheFolder(unittest.TestCase):
    """The Chinese panel called the folder "inbox" in three sentences and 收件箱 in two. It is 文件夹,
    the word on the button that opens it (the maintainer, 2026-12-07)."""

    def test_the_button_that_opens_it_says_the_word(self):
        self.assertEqual(strings.S["open_inbox"]["zh"], "打开文件夹")

    def test_no_chinese_sentence_says_inbox(self):
        for table in (strings.S, strings.HOLD, strings.W):
            for k, row in table.items():
                if isinstance(row, dict) and isinstance(row.get("zh"), str):
                    self.assertNotIn("inbox", row["zh"], k)
                    self.assertNotIn("收件箱", row["zh"], k)


if __name__ == "__main__":
    unittest.main()
