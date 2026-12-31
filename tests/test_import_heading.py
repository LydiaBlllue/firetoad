# -*- coding: utf-8 -*-
"""The import's one button says which stage the import is at (DESIGN.md 6a).

Until 2026-12-07 one sentence, "Import 2 files" / 「导入 2 个文件」, stood over the step before the
import, while it ran and after it. Chinese has no tense, so once the import had ended it could be
read as the thing still to do. It also counted every file in the folder: with the one file held
back it said "Import 1 file" over "There is nothing new to import."

What the page shows in a browser is walked by the selftest (panel_stays_check). This holds the
words the maintainer chose.
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _month
import _paths

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402
import strings  # noqa: E402

PANEL = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")


class TheHeading(unittest.TestCase):
    AGREED = {                                   # the maintainer, 2026-12-07: imperative before, then the stage; 份 since 2026-12-30
        "v2_h_one": ("Import {n} file", "导入 {n} 份文件"),
        "v2_h_many": ("Import {n} files", "导入 {n} 份文件"),
        "v2_run_one": ("Importing {n} file…", "正在导入 {n} 份文件…"),
        "v2_run_many": ("Importing {n} files…", "正在导入 {n} 份文件…"),
        "v2_done_one": ("{n} file imported", "已导入 {n} 份文件"),
        "v2_done_many": ("{n} files imported", "已导入 {n} 份文件"),
    }

    def test_the_words_are_the_ones_agreed(self):
        for k, (en, zh) in self.AGREED.items():
            self.assertEqual((strings.S[k]["en"], strings.S[k]["zh"]), (en, zh), k)

    def test_every_language_has_each_stage(self):
        for k in self.AGREED:
            for lang in strings.S["save"]:                     # every language the panel is written in
                self.assertTrue(strings.S[k].get(lang), f"{k} has no {lang}")

    def test_the_button_says_each_stage(self):
        # "Import 2 files", the same in progress while it runs (the page puts the words beside it)
        look = {"filed": 2, "held": [], "per": {}}
        root = tempfile.mkdtemp(prefix="ft_head_")
        self.addCleanup(shutil.rmtree, root, True)
        with mock.patch.object(panel, "place_files", return_value={"top": [], "ready": 2, "pending": False}):
            html = _month.month(root, look=look)
        self.assertIn('data-busy="正在导入 2 份文件…">导入 2 份文件</button>', html)
        self.assertIn("go.textContent = go.getAttribute('data-busy')", open(PANEL, encoding="utf-8").read())

    def test_the_questions_end_on_finish(self):
        # the setup's last step; the month's import asks none (2026-12-30)
        q = {"items": [{"n": 1, "key": "m:X"}]}
        left = panel.questions("zh", q)
        self.assertIn('id="qdeck"', left)
        self.assertIn('id="save">' + strings.S["finish"]["zh"] + "</button>", left)
        self.assertEqual(panel.questions("zh", {"items": []}), "")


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
