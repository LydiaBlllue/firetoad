"""Where the reader was on the dashboard survives a launch (2026-12-18).

The page keeps the page, the month, the sidebar folded and the Drawdown ages in its address
(#p=…&ym=…) and, until then, in the browser's storage too. A browser keeps that storage per
address, and the app takes a free port at every launch: every launch was a new address, so the
app always opened on Home (seen: Settings open, the app quit and opened again, Home). The app
now keeps the page's own string under "view" in .firetoad/settings.json (POST /api/view) and puts
it into the dashboard as it sends it; the page reads it under its address. Held here: the app's
three parts, and the page's reading and writing of it.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import layout  # noqa: E402
import server  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
VIEW = "p=set&ym=2026-09&stop=49&side=1&ak=bmo-chq-4471"


class TheApp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-view-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        self.app = server.App(self.tmp)
        self.app.import_waits = lambda: False      # the mark beside Monthly import is tested below
        self.settings = os.path.join(layout.state_dir(self.tmp), "settings.json")

    def test_nothing_kept_is_nothing_put_into_the_page(self):
        self.assertEqual(self.app.view(), "")
        self.assertEqual(self.app.with_view(b"<html><script>x</script>"), b"<html><script>x</script>")

    def test_kept_in_the_app_s_own_settings_beside_what_is_there(self):
        os.makedirs(os.path.dirname(self.settings), exist_ok=True)
        json.dump({"lang": "zh"}, open(self.settings, "w", encoding="utf-8"))
        self.assertEqual(self.app.do_view(VIEW), {"view": VIEW})
        kept = json.load(open(self.settings, encoding="utf-8"))
        self.assertEqual(kept, {"lang": "zh", "view": VIEW})          # the language is not lost
        self.assertEqual(self.app.view(), VIEW)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "findata", "view")))

    def test_put_before_the_page_s_first_script(self):
        self.app.do_view(VIEW)
        out = self.app.with_view(b"<html><head></head><body><div></div><script>const ST = 1;</script></body>")
        self.assertIn('<script>window.FIRETOAD_VIEW = "' + VIEW + '";</script>\n<script>const ST', out)

    def test_the_month_s_import_due_is_said_to_the_page(self):
        # the dashboard marks "Monthly import" when the import waits (server.import_waits)
        self.app.import_waits = lambda: True
        out = self.app.with_view(b"<html><script>x</script>")
        self.assertIn("<script>window.FIRETOAD_DUE = true;</script>\n<script>x", out)
        self.app.do_view(VIEW)
        out = self.app.with_view(b"<html><script>x</script>")
        self.assertIn('window.FIRETOAD_VIEW = "' + VIEW + '";window.FIRETOAD_DUE = true;</script>', out)

    def test_a_folder_it_cannot_read_has_no_mark(self):
        def broken():
            raise OSError("unreadable")
        self.app.import_waits = broken
        with self.assertLogs("firetoad.app", "ERROR"):
            self.assertEqual(self.app.with_view(b"<html><script>x</script>"), b"<html><script>x</script>")

    def test_only_the_page_s_own_string_is_kept(self):
        for bad in ('";alert(1)//', "</script><script>", "p=set\n", 3, None, "x" * 4001):
            with self.assertRaises(ValueError, msg=repr(bad)[:40]):
                self.app.do_view(bad)
        self.assertEqual(self.app.view(), "")

    def test_a_string_edited_by_hand_into_something_else_is_not_sent(self):
        os.makedirs(os.path.dirname(self.settings), exist_ok=True)
        json.dump({"view": "</script><script>alert(1)"}, open(self.settings, "w", encoding="utf-8"))
        self.assertEqual(self.app.view(), "")

    def test_the_dashboard_route_sends_it(self):
        with open(server.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn('app.dressed(app.with_view(open(p, "rb").read()), q["lang"][0])', src)
        self.assertIn('elif path == "/api/view":', src)


class ThePage(unittest.TestCase):
    def test_in_the_app_it_reads_what_the_app_kept_under_its_address(self):
        st = re.search(r"function readState\(\)\{(.*?)\n\}", PAGE, re.S).group(1)
        self.assertIn('if(servedByApp){ if(typeof window.FIRETOAD_VIEW === "string") readView(window.FIRETOAD_VIEW, st); }', st)
        self.assertLess(st.index("FIRETOAD_VIEW"), st.index("location.hash"))     # the address wins

    def test_in_the_app_it_hands_a_change_to_the_app_not_to_the_browser(self):
        save = re.search(r"function saveState\(\)\{(.*?)\n\}", PAGE, re.S).group(1)
        self.assertIn('if(!servedByApp){ try{ localStorage.setItem("ly_state"', save)
        self.assertIn('appPost("api/view", {view})', save)
        self.assertIn("window.FIRETOAD_VIEW = view;", save)                              # read again on a redraw
        self.assertIn("if(view !== viewSent)", save)                                   # only what changed


if __name__ == "__main__":
    unittest.main()
