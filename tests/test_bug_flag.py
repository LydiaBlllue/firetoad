"""Every bug in one place, one look, sent to the maintainer the same way (2026-12-10, the
maintainer): the report's mail link (applog.mailto), the server's list of bugs (App.bug), the flag
every page carries (panel.bug_flag), and the conversion's line that is no longer there."""
import os
import sys
import tempfile
import unittest
import urllib.parse

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import applog
import panel
import server


def rep(verb="import", what="KeyError", run="3fa9c1d2", lines=("  ✗ KeyError: 'x'",)):
    return applog.report(verb, run, what, f"{what}: x", list(lines), "1.8.1")


class Mail(unittest.TestCase):
    def test_it_goes_to_the_maintainer_with_the_code_and_the_report(self):
        r = rep()
        u = urllib.parse.urlparse(r["mail"])
        q = urllib.parse.parse_qs(u.query)
        self.assertEqual((u.scheme, u.path), ("mailto", applog.TELL))
        self.assertEqual(q["subject"], ["FIRE Toad 1.8.1 — FT-IMPORT-KeyError"])
        self.assertEqual(q["body"], [r["text"]])

    def test_a_long_report_is_cut_to_fit_and_says_so(self):
        r = rep(lines=[f"  ✗ 第 {i} 行出了错，" + "很长" * 100 for i in range(10)])
        self.assertLessEqual(len(r["mail"]), applog.MAIL_MAX)
        body = urllib.parse.parse_qs(urllib.parse.urlparse(r["mail"]).query)["body"][0]
        self.assertTrue(body.startswith("App: FIRE Toad 1.8.1"))
        self.assertTrue(body.endswith("…"))

    def test_the_report_says_its_verb_and_kind(self):
        self.assertEqual((rep()["verb"], rep()["kind"]), ("import", "broke"))
        self.assertEqual(rep(what="STOPPED")["kind"], "stopped")


class Kept(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.app = server.App(self.d)

    def test_a_bug_is_kept_newest_first_and_once(self):
        a, b = rep(run="aaaa1111"), rep(verb="check", what="MONEY", run="bbbb2222")
        for r in (a, b, a):
            self.app.bug(r)
        self.assertEqual([x["id"] for x in self.app.bugs], ["bbbb2222", "aaaa1111"])

    def test_the_same_thing_again_is_one_line_with_a_count(self):
        # issue 132: a request that kept failing left one line a try
        for i in range(3):
            self.app.bug(rep(run=f"aaaa000{i}"))
        self.assertEqual([(b["id"], b["n"]) for b in self.app.bugs], [("aaaa0002", 3)])

    def test_a_write_that_landed_and_did_not_reach_the_page_is_a_bug(self):
        # issues 165, 167: said as saved, with the page still showing the figures before it
        r = self.app.after_write("aaaa1111", {"written": True, "rebuilt": False, "findings": ["✗ the rebuild failed: KeyError"]})
        self.assertEqual((r["code"], r["kind"], [b["id"] for b in self.app.bugs]), ("FT-REBUILD-FAILED", "broke", ["aaaa1111"]))
        for res in ({"written": True, "rebuilt": True, "findings": ["⚠ old balance"]}, {"rebuilt": False, "findings": []}, None):
            self.assertIsNone(self.app.after_write("bbbb2222", res))

    def test_figures_that_did_not_add_up_before_are_not_a_second_bug(self):
        bad = {"rebuilt": True, "findings": ["✗ [D1] a chain breaks"]}
        self.assertEqual(self.app.after_write("aaaa1111", bad)["code"], "FT-CHECK-MONEY")
        self.assertIsNone(self.app.after_write("bbbb2222", bad))
        self.assertIsNotNone(self.app.after_write("cccc3333", {"rebuilt": True, "findings": ["✗ [D14] another"]}))

    def test_the_page_that_asked_is_told(self):
        got, busy = self.app._write_now("setting", "x", lambda: {"written": True, "rebuilt": False, "findings": ["✗ the rebuild failed: x"]})
        self.assertIsNone(busy)
        self.assertEqual((got["written"], got["bug"]["code"]), (True, "FT-REBUILD-FAILED"))
        got, _ = self.app._write_now("setting", "x", lambda: {"written": True, "rebuilt": True, "findings": []})
        self.assertNotIn("bug", got)

    def test_a_run_that_stopped_on_purpose_is_not_a_bug(self):
        self.app.bug(rep(what="STOPPED"))
        self.app.bug(None)
        self.assertEqual(self.app.bugs, [])

    def test_a_failed_conversion_is_a_bug_from_the_launch(self):
        # app.py reports it as STOPPED; it was put back, and it is still the program's to fix
        r = rep(verb="convert", what="STOPPED")
        app = server.App(self.d, tool={"state": "same", "converted": {"ok": False, "report": r}})
        self.assertEqual([(b["code"], b["kind"]) for b in app.bugs], [("FT-CONVERT-STOPPED", "broke")])
        # an earlier launch's failure is remembered without its report (convert.last)
        app = server.App(self.d, tool={"state": "migrate", "converted": {"ok": False, "code": "FT-CONVERT-STOPPED",
                                                                         "from": 25, "to": 26, "step": "migrate_25to26"}})
        self.assertEqual([(b["code"], b["kind"]) for b in app.bugs], [("FT-CONVERT-STOPPED", "broke")])

    def test_each_code_is_counted_once_a_launch(self):
        seen = []
        self.app._count_bug = lambda code, version: seen.append(code)
        for r in (rep(run="aaaa1111"), rep(run="bbbb2222"), rep(verb="check", what="MONEY", run="cccc3333")):
            self.app.bug(r)
        import time
        time.sleep(0.1)
        self.assertEqual(sorted(seen), ["FT-CHECK-MONEY", "FT-IMPORT-KeyError"])

    def test_every_page_sent_carries_the_flag(self):
        self.app.bug(rep())
        page = self.app.dressed(b"<html><body><p>x</p></body></html>", "zh")
        self.assertIn('id="ftbug"', page)
        self.assertIn("发送报告", page)
        self.assertIn("FT-IMPORT-KeyError", page)


class Flag(unittest.TestCase):
    def test_no_bug_draws_a_hidden_flag(self):
        self.assertIn('id="ftbug" hidden', panel.bug_flag("en", []))

    def test_a_report_cannot_close_the_script(self):
        r = rep(lines=["  ✗ </script><script>alert(1)</script>"])
        self.assertNotIn("</script><script>alert", panel.bug_flag("en", [r]))


class Conversion(unittest.TestCase):
    def test_a_conversion_says_nothing_on_the_page(self):
        for ok in (True, False):
            self.assertEqual(panel.tool_notice("zh", {"state": "same", "converted": {"ok": ok, "backup": "/b"}}), "")


if __name__ == "__main__":
    unittest.main()
