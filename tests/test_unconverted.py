"""A folder whose conversion failed, for as long as it is not converted (issues 284, 290, 295):
nothing is written into it, the dashboard still opens, and *Try again* converts it. And a page that
cannot be built is a page, not the API's JSON (issues 127, 291). Over HTTP, as the pages ask."""
import contextlib
import http.server
import io
import json
import logging
import os
import shutil
import sys
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

import _paths  # noqa: F401
sys.path[:0] = [os.path.join(_paths.SKILLS, "local-app", "scripts"), _paths.ROOT]
import app as launcher  # noqa: E402
import convert  # noqa: E402
import server  # noqa: E402
from test_convert import breaks_and_fails, digest, old_workspace  # noqa: E402

WRITES = (("/api/import", {"write": True}), ("/api/answers", {"set": {}}), ("/api/balance", {"key": "k", "amount": 1}),
          ("/api/account", {"file": "a.pdf", "choice": "new"}), ("/api/setup", {"answers": {}}), ("/api/ai/suggest", {}),
          ("/api/confirm", {"keys": ["k"], "answer": "Other"}), ("/api/setting", {"key": "importDay", "value": 5}),
          ("/api/month/skip", {"month": "2026-08"}), ("/api/refile", {"note": "n", "category": "Other", "write": True}),
          ("/api/account/close", {"key": "k", "write": True}), ("/api/account/notmine", {"key": "k", "write": True}),
          ("/api/account/role", {"key": "k", "role": "grow", "write": True}),
          ("/api/account/add", {"name": "n"}), ("/api/account/remove", {"key": "k", "write": True}))


def folder():
    ws = old_workspace()
    with open(os.path.join(ws, "dashboards", "finance_dashboard.html"), "w", encoding="utf-8") as fh:
        fh.write("<html><body><p>the page an older version built</p></body></html>")     # the flag goes before </body>
    return ws


class Over(unittest.TestCase):
    """A folder served over HTTP."""

    def serve(self, ws, tool, hooks=None):
        self.app = server.App(ws, "tok", tool=tool, tool_hooks=hooks)
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("H", (server.Handler,), {"app": self.app}))
        self.httpd.daemon_threads = True
        self.app.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def ask(self, path, body=None):
        """(status, the address answered, text) — redirects followed, as the window does."""
        r = urllib.request.Request(f"http://127.0.0.1:{self.app.port}{self.app.base}{path}",
                                   data=None if body is None else json.dumps(body).encode(), method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(r, timeout=60) as a:
                return a.status, a.url, a.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.url, e.read().decode("utf-8")


class Unconverted(Over):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.ws = folder()
        self.addCleanup(shutil.rmtree, self.ws, ignore_errors=True)
        self.before = digest(os.path.join(self.ws, "findata"))
        with mock.patch.object(convert.migrate, "main", breaks_and_fails(lambda ws: None)):
            tool = self.up()
        self.assertEqual(tool["state"], "migrate")
        self.serve(self.ws, tool, {"convert": lambda: self.up(again=True)})

    def up(self, again=False):
        with contextlib.redirect_stdout(io.StringIO()):
            return launcher.bring_up(self.ws, logging.getLogger("firetoad.test"), again=again)

    def test_nothing_is_written_and_the_page_says_why(self):
        for path, body in WRITES:
            code, _, text = self.ask(path + "?lang=en", body)
            err = json.loads(text)["error"]
            self.assertEqual((code, err["type"]), (409, "Refused"), path)
            self.assertIn(os.path.basename(self.ws), err["said"], path)
            self.assertIn("Try again", err["said"], path)
        self.assertEqual(digest(os.path.join(self.ws, "findata")), self.before)

    def test_the_dashboard_opens_and_its_data_is_answered(self):
        code, _, page = self.ask("/?lang=en")
        self.assertEqual(code, 200)
        self.assertIn("the page an older version built", page)
        self.assertIn("/api/convert", page)
        self.assertEqual(self.ask("/api/data")[0], 409)         # the page is loaded again instead

    def test_the_window_opens_on_the_dashboard_with_an_import_due(self):
        with mock.patch.object(self.app, "import_waits", return_value=True), mock.patch.object(self.app, "is_demo", return_value=False):
            self.assertTrue(self.app.opens_on().startswith("/?lang="))

    def test_try_again_fails_again_and_then_converts(self):
        first = self.app.bugs[0]["id"]
        with mock.patch.object(convert.migrate, "main", breaks_and_fails(lambda ws: None)):
            code, _, text = self.ask("/api/convert", {})
        self.assertEqual((code, json.loads(text)["data"]["converted"]), (200, False))
        self.assertEqual([b["verb"] for b in self.app.bugs], ["convert"])      # one line, not one a try
        self.assertEqual(digest(os.path.join(self.ws, "findata")), self.before)
        self.assertTrue(first)

        code, _, text = self.ask("/api/convert", {})
        self.assertEqual((code, json.loads(text)["data"]["converted"]), (200, True))
        self.assertEqual(self.app.bugs, [])
        self.assertEqual(convert.schema_of_workspace(self.ws), convert.schema_of_tool())
        self.app.refuse()                                                      # writes are taken again
        self.assertEqual(self.ask("/api/convert", {})[0], 400)                 # nothing left to try


class ABrokenPage(Over):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.ws = folder()
        self.addCleanup(shutil.rmtree, self.ws, ignore_errors=True)
        self.serve(self.ws, {"state": "newer", "version": "9.9.9"})
        self.app.is_demo = lambda: False
        self.app.do_status = mock.Mock(side_effect=ValueError("could not convert string to float: 'x'"))
        self.app.notice_said = True
        p = mock.patch.object(server.rebuild, "blank", return_value=False)
        p.start(); self.addCleanup(p.stop)

    def test_the_import_page_says_so_and_leads_to_the_dashboard(self):
        code, _, page = self.ask("/panel?lang=en")
        self.assertEqual(code, 500)
        self.assertTrue(page.startswith("<!doctype html>"), page[:80])
        self.assertIn("“Monthly import” could not be opened", page)
        self.assertIn(f'{self.app.base}/?lang=en', page)
        self.assertIn("FT-API-ValueError", page)                 # the flag carries it

    def test_the_window_opens_on_the_dashboard(self):
        code, url, page = self.ask("/open")
        self.assertEqual(code, 200)
        self.assertIn("/?lang=", url)
        self.assertIn("FT-API-ValueError", page)

    def test_the_api_still_answers_json(self):
        code, _, text = self.ask("/api/status")
        self.assertEqual((code, json.loads(text)["ok"]), (500, False))


if __name__ == "__main__":
    unittest.main()
