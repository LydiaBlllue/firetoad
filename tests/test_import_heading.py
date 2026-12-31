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
        "r_held": ("Not imported ({n})", "未导入的文件（{n} 个）"),          # 2026-12-08: no folder in the import's words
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
        # and no heading over the card at all: the step's heading says it (2026-12-30)
        self.assertNotIn("T.r_dry_h", page)
        self.assertNotIn("r_dry_h", strings.S)
        self.assertIn("if (!nothing) rbox.appendChild(el('div', 'kv', '<span class=\"k\">' + esc(T.r_files)", page,
                      "the Files row says 'nothing to import' under the heading that says it")
        self.assertIn("ihint.textContent = ''; if (!(Q.items || []).length) head('none', 0);", page, "the line under the heading is written again")

    def test_with_nothing_to_import_the_way_on_is_a_button(self):
        # the step had only the bar at the top to leave by (2026-12-07); step 1's rule, one function
        import panel
        asks = panel.way_on("zh", [{"id": 1}], "归类 1 项", "/t/x")
        self.assertIn('data-go="2"', asks)
        self.assertIn("下一步：检查", asks)                             # the step it opens, by its name (2026-12-15)
        none = panel.way_on("zh", [], "没有要归类的", "/t/x")
        self.assertIn('href="/t/x/"', none)
        self.assertIn(strings.S["open_dash"]["zh"], none)
        page = open(PANEL, encoding="utf-8").read()
        self.assertIn("{{V2_NEXT}}", page)
        self.assertIn("head('none', 0); if (v2next) v2next.hidden = false; dashLink(); return; }", page,
                      "the look that finds nothing no longer shows the way on")

    def test_the_questions_end_on_import_or_on_finish(self):
        # 2026-12-10: the questions are on step 2, answered before the import writes. With files
        # to import, the step's one button is Import and the cards add none; with none, the
        # questions an earlier import left end on Finish
        import panel
        q = {"items": [{"n": 1, "key": "m:X"}]}
        importing = panel.questions("zh", q, True)
        self.assertIn('id="qdeck"', importing)
        self.assertNotIn('id="save"', importing)
        left = panel.questions("zh", q, False)
        self.assertIn('id="save"', left)
        # the questions an earlier import left end on Finish, as the setup's last step does
        self.assertIn(">" + strings.S["finish"]["zh"] + "</button>", left)
        # with files to import the frame is there before any question is: the look's are drawn in
        # it where the page is when the look ends (2026-12-16); with none and nothing left, nothing
        self.assertIn('id="qdeck"', panel.questions("zh", {"items": []}, True))
        self.assertEqual(panel.questions("zh", {"items": []}, False), "")

    def test_the_label_of_held_files_says_nothing_of_the_others(self):
        # it is shown in the look too, before anything is written
        for lang, text in strings.S["r_held"].items():
            self.assertNotRegex(text, r"[;；，,]", f"r_held ({lang}) is two statements again: {text}")


class NoFolderInTheImport(unittest.TestCase):
    """The user adds files to the app and removes them from it; that they wait in a folder is
    not said, in the monthly import or in the setup (the maintainer, 2026-12-08: other apps do
    not make one think of a folder). Before that the Chinese panel had called it "inbox", 收件箱
    and then 文件夹. The folder everything is kept in — the first launch, a folder made by another
    version — is another thing, and is still named."""

    WORKSPACE = ("tool_", "convert_", "refresh_", "welcome", "create_folder", "open_folder", "choose_", "not_a_folder",
                 "your_folder", "w_title", "made_", "folder_", "pick_", "first_")

    def test_no_sentence_of_the_import_or_the_setup_names_a_folder(self):
        for table in (strings.S, strings.HOLD, strings.W):
            for k, row in table.items():
                if not isinstance(row, dict) or k.startswith(self.WORKSPACE):
                    continue
                for lang, text in row.items():
                    if isinstance(text, str):
                        for word in ("inbox", "收件箱", "文件夹", "folder", "dossier"):
                            self.assertNotIn(word, text.lower(), f"{k} ({lang})")

    def test_no_button_opens_the_folder(self):
        self.assertNotIn("open_inbox", strings.S)
        page = open(PANEL, encoding="utf-8").read()
        self.assertNotIn("open-inbox", page)
        self.assertNotIn("openinbox", page)


if __name__ == "__main__":
    unittest.main()
