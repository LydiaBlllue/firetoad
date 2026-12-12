"""Switching the language never leaves the built page stale (DESIGN.md §5b″; 2026-12-07).

In 1.6.0 the page had the language menu's choice built in (`LANG_DEFAULT`, read from
.firetoad/settings.json). A user's app rebuilt the page while the choice was English; half a
minute later she chose Chinese in the menu, settings.json said zh, nothing rebuilt, and
check_data's T1 said the page was not what templates/ and findata/ build. The choice is no longer
built in: the app opens the dashboard with ?lang= that choice, and sends an address without it on
with it. Held here on a copy of the demo, never anyone's folder, with FIRETOAD_OFFLINE=1.
"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import rebuild  # noqa: E402
import server  # noqa: E402

CHECK_DATA = os.path.join(_paths.SKILLS, "workspace-checks", "scripts", "check_data.py")
PAGE = os.path.join("dashboards", "finance_dashboard.html")


class SwitchingTheLanguage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["FIRETOAD_OFFLINE"] = "1"
        cls.base = tempfile.mkdtemp(prefix="ft_lang_")
        cls.ws = os.path.join(cls.base, "ws")
        for d in ("findata", "dashboards", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(cls.ws, d))
        u = {}
        threading.Thread(target=lambda: server.serve(cls.ws, 0, ready=lambda url, a: u.update(u=url, a=a)),
                         daemon=True).start()
        for _ in range(200):
            if "u" in u:
                break
            time.sleep(0.05)
        cls.a = u["a"]
        p = urllib.parse.urlparse(u["u"])
        cls.host, cls.port, cls.root = p.hostname, p.port, p.path.rsplit("/panel", 1)[0]

    @classmethod
    def tearDownClass(cls):
        cls.a.httpd.shutdown()
        shutil.rmtree(cls.base, ignore_errors=True)

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection(self.host, self.port, timeout=120)
        c.request(method, self.root + path, body=json.dumps(body) if body is not None else None,
                  headers={"Content-Type": "application/json", "Origin": f"http://{self.host}:{self.port}"})
        r = c.getresponse()
        out = r.status, r.getheader("Location"), r.read().decode("utf-8", "replace")
        c.close()
        return out

    def page(self):
        with open(os.path.join(self.ws, PAGE), encoding="utf-8") as fh:
            return fh.read()

    def t1(self):
        r = subprocess.run([sys.executable, CHECK_DATA, self.ws], capture_output=True, encoding="utf-8", errors="replace",
                           env=dict(os.environ, FIRETOAD_OFFLINE="1"))
        return [line.strip() for line in r.stdout.splitlines() if "[T1]" in line]

    def test_a_switch_after_a_build_leaves_the_page_what_the_build_makes(self):
        # what happened on her Mac: the page built while the choice was English, then Chinese
        st, _, body = self.req("POST", "/api/lang", {"lang": "en"})
        self.assertEqual(st, 200, body)
        rebuild.run(self.ws, write=True, say=lambda *a: None)
        built = self.page()
        self.assertEqual(self.t1(), [])
        for lang in ("zh", "fr", "en"):
            st, _, body = self.req("POST", "/api/lang", {"lang": lang})
            self.assertEqual(st, 200, body)
            self.assertEqual(self.t1(), [], f"after switching to {lang}")
            self.assertEqual(self.page(), built, "a switch does not touch the page")
        self.assertEqual(rebuild.run(self.ws, write=False, say=lambda *a: None)["changes"], 0)

    def test_the_choice_is_not_built_into_the_page(self):
        self.assertNotIn("LANG_DEFAULT", self.page())
        tmpl = open(os.path.join(self.ws, "templates", PAGE), encoding="utf-8").read()
        self.assertNotIn("LANG_DEFAULT", tmpl)

    def test_the_dashboard_is_opened_in_the_choice(self):
        self.assertEqual(self.req("POST", "/api/lang", {"lang": "zh"})[0], 200)
        st, loc, _ = self.req("GET", "/")                    # a link from the panel, a bookmark
        self.assertEqual((st, loc), (302, self.root + "/?lang=zh"))
        st, loc, _ = self.req("GET", "/?lang=xx")            # not a language here
        self.assertEqual((st, loc), (302, self.root + "/?lang=zh"))
        st, _, page = self.req("GET", "/?lang=zh")
        self.assertEqual(st, 200)
        self.assertIn("const STR", page)


if __name__ == "__main__":
    unittest.main()
