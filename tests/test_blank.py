"""A folder the app made and nobody has set up (profile.json `blank`, no findata/register/
accounts.json), and the setup's Skip (1.3.0; 2026-12-02).

Such a folder has to build, check and keep its update switches like any other: rebuild builds its
dashboard from an empty register held in memory and writes nothing into findata/; check_data says
there is nothing to check and passes; the update switches read and write as usual. Skip is
remembered: /panel opens the dashboard from then on, until /panel?setup=1 brings the setup back.
"""
import contextlib
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse

import _paths  # noqa: F401
sys.path.insert(0, _paths.ROOT)
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "workspace-checks", "scripts"))
import app  # noqa: E402
import rebuild  # noqa: E402
import updates  # noqa: E402
import check_data  # noqa: E402


def files_under(d):
    return sorted(os.path.relpath(os.path.join(a, f), d).replace(os.sep, "/") for a, _, fs in os.walk(d) for f in fs)


class BlankFolder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="ft_blank_")
        with contextlib.redirect_stdout(io.StringIO()):
            cls.ws = app.make_workspace(os.path.join(cls.base, "FIRE Toad"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def test_it_has_no_register(self):
        self.assertFalse(os.path.exists(os.path.join(self.ws, "findata", "register", "accounts.json")))
        self.assertTrue(rebuild.blank(self.ws))

    def test_rebuild_builds_a_dashboard_and_writes_nothing_into_findata(self):
        before = files_under(os.path.join(self.ws, "findata"))
        res = rebuild.run(self.ws, write=True, say=lambda *a: None)
        self.assertEqual(res["rc"], 0)
        page = open(os.path.join(self.ws, "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        self.assertIn('"blank": true', page)
        self.assertEqual(files_under(os.path.join(self.ws, "findata")), before)

    def test_check_data_has_nothing_to_check(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(check_data.main([self.ws]), 0)
        self.assertIn("not set up yet", out.getvalue())

    def test_the_update_switches_work(self):
        self.assertTrue(updates.status(self.ws, "1.3.0")["auto"])
        updates.set_count(self.ws, False)
        st = updates.status(self.ws, "1.3.0")
        self.assertEqual((st["auto"], st["count"]), (True, False))
        updates.set_count(self.ws, True)

    def test_a_set_up_folder_is_not_blank(self):
        d = tempfile.mkdtemp(prefix="ft_notblank_")
        try:
            os.makedirs(os.path.join(d, "findata", "register"))
            json.dump({"schema": 19}, open(os.path.join(d, "findata", "register", "profile.json"), "w", encoding="utf-8"))
            self.assertFalse(rebuild.blank(d))
            self.assertFalse(check_data.not_set_up(d))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Skip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["FIRETOAD_OFFLINE"] = "1"
        cls.base = tempfile.mkdtemp(prefix="ft_skip_")
        with contextlib.redirect_stdout(io.StringIO()):
            cls.ws = app.make_workspace(os.path.join(cls.base, "FIRE Toad"))
        import server
        u = {}
        threading.Thread(target=lambda: server.serve(cls.ws, 0, ready=lambda url, a: u.update(u=url, a=a)),
                         daemon=True).start()
        for _ in range(200):
            if "u" in u:
                break
            time.sleep(0.05)
        p = urllib.parse.urlparse(u["u"])
        cls.host, cls.port, cls.root = p.hostname, p.port, p.path.rsplit("/panel", 1)[0]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection(self.host, self.port, timeout=30)
        c.request(method, self.root + path, body=json.dumps(body) if body is not None else None,
                  headers={"Content-Type": "application/json", "Origin": f"http://{self.host}:{self.port}"})
        r = c.getresponse()
        out = r.status, r.getheader("Location"), r.read().decode("utf-8", "replace")
        c.close()
        return out

    def test_skip_is_remembered_until_set_up_is_asked_for(self):
        st, _, page = self.req("GET", "/panel")
        self.assertEqual(st, 200)
        self.assertIn('id="skip"', page)
        # before Skip, the dashboard's address leads to the setup
        st, loc, _ = self.req("GET", "/")
        self.assertEqual((st, loc), (302, self.root + "/panel"))
        st, _, body = self.req("POST", "/api/setup/skip", {})
        self.assertEqual(st, 200, body)
        self.assertTrue(json.loads(body)["ok"])
        # the app opens on /panel: from now on that is the dashboard
        st, loc, _ = self.req("GET", "/panel")
        self.assertEqual(st, 302)
        self.assertTrue(loc.startswith(self.root + "/?lang="), loc)
        st, _, page = self.req("GET", "/?lang=en")
        self.assertEqual(st, 200)
        self.assertIn("shell.to_setup", page)
        # Set up on the dashboard brings the setup back, and it stays back
        st, _, page = self.req("GET", "/panel?setup=1")
        self.assertEqual(st, 200)
        self.assertIn('id="skip"', page)
        st, _, _ = self.req("GET", "/panel")
        self.assertEqual(st, 200)
        self.assertEqual(files_under(os.path.join(self.ws, "findata")), ["register/profile.json"])


if __name__ == "__main__":
    unittest.main()
