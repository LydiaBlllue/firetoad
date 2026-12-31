"""Four things testing main 329ba79 found on the import panel (2026-12-22):

1. The page left while its look ran and came back: the second look was refused (409), and the
   page stayed on "Checking the files…" with 「正在进行：import」 and an English sentence. The look
   already running is now the one the page follows, and a run is named in the page's language.
2. Step 2 said a broker's files in English (「Holdings report of Oct 7」): the import's result now
   carries each file's key (files_t), which the page says them by.
3. A typed balance was 「截至 2026-09-06」 where the rest of the page says 「9月6日」.
4. Step 1 with nothing to do said 「下次导入日 1」: now the date it next comes.
"""
import datetime
import os
import shutil
import sys
import tempfile
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402
import server  # noqa: E402
import strings  # noqa: E402

PANEL = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")
UPDATE = os.path.join(_paths.SKILLS, "update-dashboard", "scripts", "update.py")


class TheLookRunning(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-look-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        self.app = server.App(self.tmp)

    def running(self, verb, write):
        job = server.Job(verb, write)
        self.app.job = job
        self.addCleanup(job.finish)
        return job

    def test_a_second_look_follows_the_one_running(self):
        job = self.running("import", False)
        self.assertEqual(self.app.do_import(False), (job, None))

    def test_a_look_with_a_balance_or_an_import_waits_as_before(self):
        job = self.running("import", False)
        self.assertEqual(self.app.do_import(False, balance={"x": "1"})[0], None)
        job.finish()
        self.running("import", True)
        self.assertEqual(self.app.do_import(False), (None, "import"))

    def test_the_page_following_it_has_no_busy_line(self):
        st = {"statements": [], "exports": [], "screenshots": [], "balances": [], "inbox": 0, "unnamed": [], "today": "2026-12-22"}
        look = {"verb": "import", "write": False, "done": False}
        page = panel.render("/t/x", self.tmp, st, {}, None, look, None, None, "zh")
        self.assertNotIn('class="busy"', page)
        page = panel.render("/t/x", self.tmp, st, {}, None, dict(look, write=True), None, None, "zh")
        # nor has the import itself: its own button says it is running (2026-12-30)
        self.assertNotIn('class="busy"', page)
        self.assertIn('data-writing="1"', page)
        page = panel.render("/t/x", self.tmp, st, {}, None, {"verb": "balance", "write": True, "done": False}, None, None, "zh")
        self.assertIn("正在进行：余额保存。", page)

    def test_a_run_is_named_in_the_page_s_language(self):
        self.assertEqual(panel.busy_said("zh", "import"), "导入尚未完成，请在完成后重试。")
        self.assertEqual(panel.busy_said("zh", "nothing (this folder's data is newer)"), "另一项操作尚未完成，请在完成后重试。")
        self.assertEqual(panel.verb_word("zh", "import", write=False), "文件检查")
        self.assertEqual(panel.verb_word("en", "balance"), "saving the balance")
        for v in panel.VERBS + ("look", "other"):
            for lang in ("en", "zh", "fr"):
                self.assertIn(lang, strings.S[f"verb_{v}"], v)

    def test_the_page_says_the_refusal_in_its_language(self):
        page = open(PANEL, encoding="utf-8").read()
        self.assertIn("e.said || e.text", page)
        src = open(server.__file__, encoding="utf-8").read()
        self.assertIn('"said": panel.busy_said(app.lang(), busy)', src)


class FilesInTheLanguage(unittest.TestCase):

    def test_the_result_carries_each_file_s_key(self):
        src = open(UPDATE, encoding="utf-8").read()
        self.assertIn("files_t=[plan.files_t.get(i) for i in range(len(plan.files))]", src)


class Dates(unittest.TestCase):

    def test_a_typed_balance_s_day_as_the_page_says_days(self):
        x = {"account": "k", "shown": "Main", "asof": "2026-09-06"}
        self.assertIn("<small>截至 9月6日</small>", panel.typed_balance("zh", x, "2026-12-22"))
        self.assertIn("<small>截至 2025年9月6日</small>", panel.typed_balance("zh", dict(x, asof="2025-09-06"), "2026-12-22"))
        self.assertIn("<small>as of Sep 6</small>", panel.typed_balance("en", x, "2026-12-22"))

    def test_the_next_import_day_is_a_date(self):
        D = datetime.date
        self.assertEqual(panel.next_import_day(1, D(2026, 12, 22)), D(2027, 1, 1))
        self.assertEqual(panel.next_import_day(20, D(2026, 12, 19)), D(2026, 12, 20))
        self.assertEqual(panel.next_import_day(20, D(2026, 12, 20)), D(2027, 1, 20))

    def test_the_page_says_it(self):
        st = {"statements": [], "exports": [], "screenshots": [], "balances": [], "inbox": 0, "unnamed": [],
              "today": "2026-12-22", "importDay": 1}
        with tempfile.TemporaryDirectory() as tmp:
            page = panel.render("/t/x", tmp, st, {}, None, None, None, None, "zh")
        self.assertIn("下次导入日：1月1日", page)


if __name__ == "__main__":
    unittest.main()
