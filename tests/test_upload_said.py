"""What became of an uploaded file is said by the app (panel.upload_said, 2026-12-26), in the
page's language; the page shows it and has no wording of its own. What the pages then do in a
browser is walked by the selftest (file_refused_check).
"""
import os
import shutil
import sys
import tempfile
import unittest

import _paths

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402
import server  # noqa: E402

DASH = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
PANEL = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()


class WhatBecameOfAFile(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-upload-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        self.app = server.App(self.tmp)
        self.app.fill_inbox = lambda: None

    def said(self, name, data=b"a,b\n", lang="zh"):
        f, = self.app.save_inbox([(name, data)])
        return f["state"], panel.upload_said(lang, f)

    def test_each_in_the_page_s_language(self):
        self.assertEqual(self.said("one.csv"), ("saved", "已保存"))
        self.assertEqual(self.said("one.csv"), ("already there", "已存在"))
        state, zh = self.said("photo.png")
        # what is read is listed in the drop zone above: the refusal names the kind alone (2026-12-30)
        self.assertEqual((state, zh), ("refused", "未添加：无法读取 PNG 文件。"))
        for name, data in (("one.csv", b"other"), ("README", b"x"), (".csv", b"x")):
            for lang in ("zh", "fr"):
                state, text = self.said(name, data, lang)
                self.assertEqual(state, "refused")
                self.assertNotRegex(text, r"a different file|no usable|not a kind of file", name)
                self.assertGreater(len(text), 8, name)

    def test_a_different_file_of_the_same_name_is_named(self):
        self.said("one.csv")
        self.assertIn("one.csv", self.said("one.csv", b"other")[1])


class ThePages(unittest.TestCase):

    def test_the_import_page_words_nothing_itself(self):
        self.assertIn("f.name + T.label_colon + f.said", PANEL)
        self.assertNotIn("f.code", PANEL)

    def test_a_file_let_go_on_the_dashboard_is_stopped(self):
        self.assertIn('["dragover", "drop"].forEach(ev => document.addEventListener(ev', DASH)


if __name__ == "__main__":
    unittest.main()
