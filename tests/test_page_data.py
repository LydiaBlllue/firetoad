"""The page takes what the files say from the app after a change (GET /api/data, 2026-12-16).

The dashboard used to be loaded again after every change it made. It now asks the app for the
values rebuild.py writes into its file and draws itself again where it is (appRefresh). These hold
the three to one another: what the app hands out, what the file carries, and what the page takes
in. Whether the page drawn again shows what the page loaded again shows is measured in a browser,
by the selftest (*page drawn again*).
"""
import json
import os
import re
import shutil
import tempfile
import sys
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import rebuild  # noqa: E402
import server  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()


class WhatThePageTakes(unittest.TestCase):
    def test_every_constant_but_the_words_is_taken_again(self):
        body = re.search(r"^function refreshData\(d\)\{\n(.*?)^\}", PAGE, re.M | re.S).group(1)
        taken = set(re.findall(r"^  ([A-Z_][A-Z0-9_]*) = d\.\1;$", body, re.M))
        built = set(rebuild.derive(rebuild.load(_paths.ROOT)))
        self.assertEqual(taken, built - {"STR"})

    def test_every_constant_is_declared_so_it_can_be_taken_again(self):
        for name in rebuild.derive(rebuild.load(_paths.ROOT)):
            self.assertRegex(PAGE, r"(?m)^let " + name + r" = ", name)

    def test_the_page_is_drawn_again_not_loaded_again(self):
        fn = re.search(r"^function appRefresh\(\)\{.*?^\}", PAGE, re.M | re.S).group(0)
        self.assertIn('fetch("api/data")', fn)
        self.assertIn("hideTip(); refreshData(d); redrawAll(curPage)", fn)
        self.assertIn(".catch(() => location.reload())", fn)        # never old numbers: an app that cannot answer loads it


class WhatTheAppHandsOut(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-data-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))
        rebuild.run(self.tmp, write=True)
        self.app = server.App(self.tmp)

    def test_it_is_what_the_file_carries_but_the_words(self):
        data = self.app.do_data()
        src = open(os.path.join(self.tmp, "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        self.assertNotIn("STR", data)
        for name, value in data.items():
            self.assertEqual(json.loads(json.dumps(value)), rebuild.baked(src, name), name)

    def test_nothing_while_a_job_writes(self):
        class Running:
            class done:
                is_set = staticmethod(lambda: False)
        self.app.job = Running()
        self.assertIsNone(self.app.do_data())                       # the page is loaded again instead


if __name__ == "__main__":
    unittest.main()
