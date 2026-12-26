"""Settings › Accounts: a file dropped there is a file dropped on the monthly import (2026-12-26).

It goes through the same POST /api/inbox, and what became of each file is said by the app
(panel.upload_said), so the two screens cannot say it two ways. What the pages then do in a
browser is walked by the selftest (settings_upload_check).
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _paths
import identify

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402
import server  # noqa: E402
import strings  # noqa: E402

DASH = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
PANEL = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
WORDS = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))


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
        self.assertEqual((state, zh), ("refused", "未添加：无法读取 PNG 文件。仅支持 PDF、CSV 和 OFX 文件。"))
        for name, data in (("one.csv", b"other"), ("README", b"x"), (".csv", b"x")):
            for lang in ("zh", "fr"):
                state, text = self.said(name, data, lang)
                self.assertEqual(state, "refused")
                self.assertNotRegex(text, r"a different file|no usable|not a kind of file", name)
                self.assertGreater(len(text), 8, name)

    def test_a_different_file_of_the_same_name_is_named(self):
        self.said("one.csv")
        self.assertIn("one.csv", self.said("one.csv", b"other")[1])


class TheTwoScreens(unittest.TestCase):

    def test_neither_words_it_itself(self):
        for page in (DASH, PANEL):
            self.assertIn("f.name + ", page)
            self.assertIn("f.said", page)
            self.assertNotIn("f.code", page)

    def test_a_file_not_taken_is_handed_over_under_one_name(self):
        key = re.search(r"var REFUSED = '([^']+)'", PANEL).group(1)
        self.assertEqual(re.search(r'UP_REFUSED = "([^"]+)"', DASH).group(1), key)

    def test_the_picker_offers_what_the_app_reads(self):
        self.assertEqual(re.search(r'UP_ACCEPT = "([^"]+)"', DASH).group(1), ",".join(identify.ACCEPTS))

    def test_the_zone_reads_as_the_import_s(self):
        for mine, theirs in (("set.accounts.drop", "drop"), ("set.accounts.choose", "or_choose")):
            for lang in ("en", "zh", "fr"):
                self.assertEqual(WORDS[mine][lang], strings.S[theirs][lang])


class TheSection(unittest.TestCase):

    def test_it_is_second_and_an_address_can_name_every_section(self):
        keys = re.findall(r'\["(\w+)", T\("set\.sec_', re.search(r"const SET_SECS = (.*)", DASH).group(1))
        self.assertEqual(keys, ["num", "accounts", "ai", "update", "lang", "about"])
        self.assertIn('let setSec = isSec(ST.ss) ? ST.ss : "num";', DASH)
        self.assertIn('h.p === "set" && isSec(h.ss)', DASH)

    def test_it_opens_the_import_on_step_1(self):
        block = DASH[DASH.index("function addFiles("):DASH.index("// Settings › Language: the one place")]
        self.assertIn('location.href = "panel?lang=" + LANG + "#files"', block)
        self.assertIn("asked === 'files' ? 1 :", PANEL)


if __name__ == "__main__":
    unittest.main()
