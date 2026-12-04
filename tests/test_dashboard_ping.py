"""The dashboard keeps the app alive while it is open.

The app quits five minutes after the last request (server.IDLE_EXIT). The panel and the setup
ping; until 2026-12-04 the dashboard did not, so a dashboard left open and read let the app quit
under it. Whether the ping really keeps the server up is measured by hand (a browser is needed);
this only fails if the page loses the ping, the note, or the sentence it says.
"""
import json
import os
import re
import unittest

import _paths
import sys
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import strings

TEMPLATES = os.path.join(_paths.ROOT, "templates", "dashboards")


class Ping(unittest.TestCase):
    def setUp(self):
        self.page = open(os.path.join(TEMPLATES, "finance_dashboard.html"), encoding="utf-8").read()
        self.words = json.load(open(os.path.join(TEMPLATES, "strings.json"), encoding="utf-8"))

    def test_the_page_pings_only_when_the_app_serves_it(self):
        m = re.search(r'if\(location\.protocol\.startsWith\("http"\) && [^\n]+\n(?:[^\n]*\n){0,4}?[^\n]*fetch\("api/ping"\)', self.page)
        self.assertIsNotNone(m, "the ping is gone, or no longer inside the served-by-the-app test")
        self.assertIn("30000", self.page[m.start():m.end() + 400])

    def test_the_page_pings_more_often_than_the_app_waits(self):
        import server
        self.assertLess(30, server.IDLE_EXIT)

    def test_a_closed_app_is_said_in_the_panels_sentence(self):
        self.assertIn('id="appGone"', self.page)
        self.assertIn('T("shell.app_closed")', self.page)
        self.assertEqual(self.words["shell.app_closed"], strings.S["tab_closed"])


if __name__ == "__main__":
    unittest.main()
