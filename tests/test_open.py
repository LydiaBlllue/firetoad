"""Where the app opens (server.py /open; 2026-12-04): on the panel when the month's import
waits for the user, on the dashboard otherwise — and the panel and the dashboard go back and forth
in one tab. Since 2026-12-19 the import waits from its day (profile.json importDay) until an
import has run, or whenever files the user put in inbox/ can be imported (panel.import_waits).

"Something to do" is the panel's own judgement, panel.current_step, so each test puts a copy of
the demo (with `demo` taken off, never anyone's folder) in one of the states current_step knows
and reads where /open sends the browser. The copy's "today" is the demo's own newest date, as in
tools/demo.py, so what is due does not grow with the calendar. What must not change is pinned
too: a folder not set up gets the setup, Skip gets the empty dashboard, /panel asked for by name
is the panel even with nothing to do, and a launch with a line of its own to say (updated to a
new version) says it on the panel once.
"""
import contextlib
import datetime
import functools
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse

import _paths  # noqa: F401
sys.path.insert(0, _paths.ROOT)
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
import app  # noqa: E402
import server  # noqa: E402
import strings  # noqa: E402
from clock import clock  # noqa: E402

LONG = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
        "October", "November", "December")


def started(ws, **kw):
    """A server on `ws` in a thread: (the App, host, port, the path under which its routes are)."""
    u = {}
    threading.Thread(target=lambda: server.serve(ws, 0, ready=lambda url, a: u.update(u=url, a=a), **kw), daemon=True).start()
    for _ in range(200):
        if "u" in u:
            break
        time.sleep(0.05)
    p = urllib.parse.urlparse(u["u"])
    return u["a"], p.hostname, p.port, p.path.rsplit("/panel", 1)[0]


class Asks:
    def get(self, path):
        c = http.client.HTTPConnection(self.host, self.port, timeout=30)
        c.request("GET", self.root + path)
        r = c.getresponse()
        out = r.status, r.getheader("Location"), r.read().decode("utf-8", "replace")
        c.close()
        return out

    def opens(self):
        """Where /open sends the browser: "panel", "dashboard" — or the answer, when neither."""
        st, loc, _ = self.get("/open")
        if st == 302 and loc == self.root + "/panel":
            return "panel"
        if st == 302 and re.fullmatch(re.escape(self.root) + r"/\?lang=(en|zh)", loc or ""):
            return "dashboard"
        return st, loc


class SetUp(Asks, unittest.TestCase):
    """A folder that is set up: /open follows current_step, state by state."""

    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="ft_open_")
        cls.ws = os.path.join(cls.base, "ws")
        for d in ("findata", "dashboards", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(cls.ws, d))
        os.makedirs(os.path.join(cls.ws, "inbox"))
        cls.pin = clock(cls.ws)[0]                       # the demo's newest fact, read while it is still the demo
        prof = os.path.join(cls.ws, "findata", "register", "profile.json")
        p = json.load(open(prof, encoding="utf-8")); p["demo"] = False
        json.dump(p, open(prof, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        cls.dec = os.path.join(cls.ws, "findata", "history", "decisions.json")
        cls.asked = json.load(open(cls.dec, encoding="utf-8"))
        cls.real_run = staticmethod(server.status.run)     # a plain function, not a method of the test
        cls.a, cls.host, cls.port, cls.root = started(cls.ws)

    @classmethod
    def tearDownClass(cls):
        server.status.run = cls.real_run
        cls.a.httpd.shutdown()
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        """Nothing to do: no question open, nothing in inbox/, and today is the demo's own day."""
        self.today(self.pin)
        self.questions(open_=False)
        for n in os.listdir(os.path.join(self.ws, "inbox")):
            os.remove(os.path.join(self.ws, "inbox", n))
        self.a.tool, self.a.notice_said = None, False

    def today(self, day):
        server.status.run = functools.partial(self.real_run, today=day)

    def questions(self, open_):
        d = dict(self.asked)
        if not open_:
            d["decisions"] = [x for x in d["decisions"] if x.get("status") != "open"]
        json.dump(d, open(self.dec, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    def drop(self, name, statement=False):
        """A file in inbox/: the demo's chequing statement a month on when `statement` (a real one:
        a file is named by what it says, identify.py), else bytes nothing reads."""
        p = os.path.join(self.ws, "inbox", name)
        if not statement:
            open(p, "wb").write(b"%PDF-1.4\n")
            return
        sys.path.insert(0, os.path.join(_paths.ROOT, "tools"))
        import fixtures
        from pdfgen import write_pdf
        end = self.pin + datetime.timedelta(days=30)
        write_pdf(p, fixtures.bmo_banking("Primary Chequing", "4471", end - datetime.timedelta(days=30), end, 1000.0,
                                          [{"date": end.isoformat(), "description": "Example", "amount": -10.0, "balance": 990.0}],
                                          "Emma Roy"))

    def step(self, read=True):
        """Where the panel opens once the server has read what is in inbox/ (identify.fill runs
        in the background; read=False is the moment before)."""
        if read:
            server.identify.fill(self.ws)
        return server.panel.current_step(self.a.do_status(), self.a.do_questions())

    # -- the four states, and the fifth current_step knows
    def test_nothing_to_do_opens_the_dashboard(self):
        self.assertEqual(self.step(), 5)
        self.assertEqual(self.opens(), "dashboard")

    def test_a_file_that_can_be_read_opens_the_panel(self):
        self.drop("anything.pdf", statement=True)          # named by what it says, not by its name
        self.assertEqual(self.step(), 3)
        self.assertEqual(self.opens(), "panel")
        self.assertIn('data-view="2"', self.get("/panel")[2])          # the import view

    def test_questions_waiting_open_the_panel_on_the_import_day(self):
        self.assertTrue(any(x.get("status") == "open" for x in self.asked["decisions"]), "the demo keeps one question open")
        self.questions(open_=True)
        self.today(self.day_due())
        self.assertEqual(self.step(), 4)
        self.assertEqual(self.opens(), "panel")
        self.assertIn('data-view="3"', self.get("/panel")[2])          # categorize

    def test_mid_month_questions_waiting_open_the_dashboard(self):
        # 2026-12-19, the maintainer: not asked to import each time the app opens mid-month;
        # the import is once a month, from its day (profile.json importDay)
        self.questions(open_=True)
        self.assertEqual(self.step(), 4)
        self.assertEqual(self.opens(), "dashboard")
        self.assertNotIn("window.FIRETOAD_DUE = true;", self.get("/?lang=en")[2])

    def test_the_dashboard_marks_the_import_due(self):
        self.questions(open_=True)
        self.today(self.day_due())
        self.assertIn("window.FIRETOAD_DUE = true;", self.get("/?lang=en")[2])

    def test_an_import_since_the_import_day_is_the_month_done(self):
        # the demo's last import is 2026-09-06, after its import day, the 1st: September is done
        self.questions(open_=True)
        self.today(self.day_due() - datetime.timedelta(days=1))
        self.assertEqual(self.opens(), "dashboard")

    def day_due(self):
        """The demo's next import day (the 1st), a month after its last import (2026-09-06)."""
        return datetime.date(self.pin.year + (self.pin.month == 12), self.pin.month % 12 + 1, 1)

    def test_a_statement_to_download_opens_the_panel(self):
        self.today(self.pin + datetime.timedelta(days=70))
        self.assertEqual(self.step(), 1)
        self.assertEqual(self.opens(), "panel")
        self.assertIn('data-view="1"', self.get("/panel")[2])          # get the files

    def test_a_file_nobody_can_name_waits_for_the_import_day(self):
        # it stays in the folder and stops nothing (panel.current_step): mid-month it opens nothing
        self.drop("a file nobody can name.txt")
        self.assertEqual(self.step(), 2)
        self.assertEqual(self.opens(), "dashboard")
        self.today(self.day_due())
        self.assertEqual(self.opens(), "panel")

    def test_a_file_not_read_yet_is_the_import(self):
        # the panel never waits on a PDF: a file nothing has read is one the import will read,
        # and the page says it is being read until the server has
        open(os.path.join(self.ws, "inbox", "not read yet.pdf"), "wb").write(f"%PDF-1.4\n% {time.time()}\n".encode())
        self.assertEqual(self.step(read=False), 3)
        self.assertIn(strings.t("en", "reading"), self.get("/panel?lang=en")[2])

    def test_it_is_the_panel_that_decides(self):
        # one judgement of "the import waits", the panel's: whatever it says, /open follows
        real = server.panel.import_waits
        try:
            server.panel.import_waits = lambda root, st, q: True
            self.assertEqual(self.opens(), "panel")
            server.panel.import_waits = lambda root, st, q: False
            self.assertEqual(self.opens(), "dashboard")
        finally:
            server.panel.import_waits = real

    # -- what stays as it was
    def test_the_panel_asked_for_by_name_is_the_panel_with_nothing_to_do(self):
        st, loc, page = self.get("/panel")          # the dashboard's "Monthly import"
        self.assertEqual((st, loc), (200, None))
        self.assertIn('data-cur="5"', page)
        self.assertIn('data-view="3"', page)

    def test_the_last_step_of_the_setup_is_still_the_panel(self):
        st, _, page = self.get("/panel?first=1")
        self.assertEqual(st, 200)
        self.assertIn('data-first="1"', page)

    def test_the_dashboard_opens_in_the_language_the_panel_is_in(self):
        self.get("/panel?lang=zh")
        try:
            self.assertEqual(self.get("/open")[1], self.root + "/?lang=zh")
        finally:
            self.get("/panel?lang=en")

    def test_opening_writes_nothing(self):
        def digest():
            return {os.path.relpath(os.path.join(a, f), self.ws): open(os.path.join(a, f), "rb").read()
                    for a, _, fs in os.walk(os.path.join(self.ws, "findata")) for f in fs}
        before = digest()
        self.assertEqual(self.opens(), "dashboard")
        self.assertEqual(digest(), before)

    # -- a launch with a line of its own to say
    def test_an_update_just_installed_is_a_toast_on_the_page_that_opens_once(self):
        # It was a line above the panel's steps, and a launch went to the panel to show it
        # (2026-12-08, the maintainer: not on the import page, and able to be closed).
        self.a.tool, self.a.toast_said = {"state": "same", "updated": {"from": "1.0.0", "to": "1.0.1"}}, set()
        self.assertEqual(self.step(), 5)
        self.assertEqual(self.opens(), "dashboard")             # nothing to do: the update sends it nowhere
        self.assertEqual(self.opens(), "dashboard")             # asked for twice before any page came: still not said
        said = strings.t("en", "upd_done", to="1.0.1")
        page = self.get("/?lang=en")[2]
        self.assertIn('<div class="toast" role="status"><span>' + said + '</span>', page)
        self.assertIn('aria-label="' + strings.t("en", "dismiss") + '">×</button>', page)
        self.assertLess(page.rindex('class="toast"'), page.rindex("</body>"))
        self.assertNotIn(said, self.get("/?lang=en")[2], "said once: the page loaded again has no toast")
        self.assertNotIn(said, self.get("/panel")[2])
        built = open(self.a.dashboard(), encoding="utf-8").read()
        self.assertNotIn('<div class="toast"', built, "the file is not touched: the toast is in the copy sent")

    def test_the_toast_is_on_the_panel_when_that_is_what_opens_and_in_its_language(self):
        self.a.tool, self.a.toast_said = {"state": "same", "updated": {"from": "1.0.0", "to": "1.0.1"}}, set()
        try:
            page = self.get("/panel?lang=zh")[2]
            self.assertIn('<div class="toast" role="status"><span>' + strings.t("zh", "upd_done", to="1.0.1") + '</span>', page)
            self.assertIn('aria-label="' + strings.t("zh", "dismiss") + '"', page)
            self.assertNotIn('class="newv"', page, "no line above the steps")
            self.assertNotIn(strings.t("zh", "upd_done", to="1.0.1"), self.get("/?lang=zh")[2])
        finally:
            self.get("/panel?lang=en")

    def found(self, **state):
        """The app's answer about updates, stood in for: a newer version out, in `state`."""
        self.a.tool, self.a.toast_said = {"state": "same"}, set()
        self.a.updates_status = lambda: {"newer": True, "latest": "1.0.2", "site": {"en": "https://example.org/"}, **state}
        self.addCleanup(lambda: self.a.__dict__.pop("updates_status", None))

    def test_a_newer_version_is_a_toast_on_whichever_page_is_opened_each_state_once(self):
        # These were lines above the panel's steps (2026-12-08, the maintainer's decision).
        self.found(downloading=True)
        said = strings.t("en", "upd_downloading", latest="1.0.2")
        page = self.get("/?lang=en")[2]
        self.assertIn('<div class="toast" role="status"><span>' + said + '</span><button', page, "the dashboard, and no link")
        self.assertIn("setTimeout(off,6000)", page[page.rindex('class="toast"'):], "nothing to do: gone by itself")
        self.assertNotIn(said, self.get("/?lang=en")[2], "said once")
        panel_page = self.get("/panel")[2]
        self.assertNotIn(said, panel_page)
        self.assertNotIn('class="newv"', panel_page, "no line above the steps")
        self.found(staged=True)                                   # the download went through: a new thing to say
        self.a.toast_said = {"downloading:1.0.2"}
        said = strings.t("en", "upd_staged", latest="1.0.2")
        panel_page = self.get("/panel")[2]
        self.assertIn('<div class="toast" role="status"><span>' + said + '</span><a', panel_page)
        self.assertNotIn('class="newv"', panel_page)
        self.assertNotIn(said, self.get("/?lang=en")[2])

    def test_a_version_to_do_something_about_is_a_toast_with_its_link_and_it_stays(self):
        for state, key in (({"staged": True}, "upd_staged"), ({"stageFailed": True}, "upd_failed"), ({}, "upd_new")):
            self.found(**state)
            page = self.get("/?lang=en")[2]
            link = f'<a href="{self.a.base}/?lang=en#p=set&amp;ss=update">' + strings.t("en", "upd_view") + "</a>"
            self.assertIn('<span>' + strings.t("en", key, latest="1.0.2") + '</span>' + link + '<button', page)
            self.assertNotIn("setTimeout(off,6000)", page[page.rindex('class="toast"'):], "something to do: it stays until closed")
            self.assertNotIn(strings.t("en", key, latest="1.0.2"), self.get("/panel")[2], "once a launch")

    def test_a_page_left_open_is_told_through_the_app(self):
        # every page asks when it is come back to; the answer carries the toast, once a launch
        for path in ("/?lang=en", "/panel"):
            self.assertIn("/api/updates?lang=en", self.get(path)[2])
        self.found(staged=True)
        said = strings.t("en", "upd_staged", latest="1.0.2")
        first, second = self.a.came_back("en"), self.a.came_back("en")
        self.assertIn(said, first["toast"])
        self.assertIsNone(second["toast"])
        self.assertNotIn(said, self.get("/?lang=en")[2])

    def test_one_toast_a_page_the_update_just_installed_first(self):
        self.found(staged=True)
        self.a.tool = {"state": "same", "updated": {"from": "1.0.0", "to": "1.0.1"}}
        first, second, third = self.get("/?lang=en")[2], self.get("/?lang=en")[2], self.get("/?lang=en")[2]
        done, staged = strings.t("en", "upd_done", to="1.0.1"), strings.t("en", "upd_staged", latest="1.0.2")
        self.assertIn(done, first); self.assertNotIn(staged, first)
        self.assertIn(staged, second); self.assertNotIn(done, second)
        self.assertNotIn('<div class="toast"', third)

    def test_one_toast_in_the_app(self):
        # the dashboard, the panel and the setup carry the same rules, and the dashboard's own
        # toast() draws what panel.toast does
        rule = lambda rel: re.findall(r"^\.toast[^\n]*$", open(os.path.join(_paths.ROOT, "templates", rel), encoding="utf-8").read(), re.M)
        dash = rule("dashboards/finance_dashboard.html")
        self.assertEqual(len(dash), 4)
        self.assertEqual(rule("panel/panel.html"), dash)
        self.assertEqual(rule("panel/setup.html"), dash)
        js = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        body = js[js.index("function toast(msg){"):][:900]
        for part in ('el.className = "toast"', 'x.className = "toast-x"', 'T("common.dismiss")', "x.onclick = () => el.remove()", "6000"):
            self.assertIn(part, body)

    def test_a_folder_newer_than_the_app_is_said_on_the_panel_first(self):
        self.a.tool = {"state": "newer", "schema": {"workspace": 99, "app": 19}}
        self.assertEqual(self.opens(), "panel")
        self.get("/panel")
        self.assertEqual(self.opens(), "dashboard")

    def test_nothing_to_say_is_no_reason_for_the_panel(self):
        self.a.tool = {"state": "same"}
        self.assertEqual(self.opens(), "dashboard")

    # -- one tab
    def test_the_panel_opens_the_dashboard_in_its_own_tab(self):
        self.questions(open_=True)
        page = self.get("/panel")[2]
        tags = re.findall(r"<a\b[^>]*>", page)
        ours = [t for t in tags if f'href="{self.root}/' in t]
        to_dash = [t for t in ours if re.search(r'href="' + re.escape(self.root) + r'/(\?[^"]*)?"', t)]
        self.assertGreaterEqual(len(to_dash), 2, tags)          # the header's link and the Done view's button
        for t in ours:
            self.assertNotIn("target=", t)
        # and the links the page makes itself: none to this app in another tab
        for line in page.splitlines():
            if "base + '/" in line:
                self.assertNotIn("_blank", line)

    def test_the_first_view_s_way_on_is_a_link_in_the_same_tab(self):
        page = self.get("/panel")[2]                            # nothing to do: the first view's button is the dashboard
        m = re.search(r'<div class="act end">(<a class="btn primary" href="[^"]*"[^>]*>)', page)
        self.assertTrue(m, "the first view's button")
        self.assertNotIn("target=", m.group(1))

    def test_the_label_carries_no_new_tab_arrow(self):
        for lang in ("en", "zh"):
            self.assertNotIn("↗", strings.t(lang, "open_dash"))
        # a link that leaves the app still opens another tab, and still says so
        self.assertIn("↗", strings.t("en", "upd_get"))

    def test_a_panel_brought_back_by_the_browser_loads_again(self):
        # Back from the dashboard may restore the page as it was left (pageshow, persisted)
        page = self.get("/panel")[2]
        self.assertRegex(page, r"addEventListener\('pageshow',\s*function\(e\)\{\s*if \(e\.persisted\) location\.reload\(\);")


class NotSetUp(Asks, unittest.TestCase):
    """A folder the app made: the setup is the way in, and after Skip the empty dashboard."""

    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="ft_open_blank_")
        with contextlib.redirect_stdout(io.StringIO()):
            cls.ws = app.make_workspace(os.path.join(cls.base, "FIRE Toad"))
        cls.a, cls.host, cls.port, cls.root = started(cls.ws)

    @classmethod
    def tearDownClass(cls):
        cls.a.httpd.shutdown()
        shutil.rmtree(cls.base, ignore_errors=True)

    def test_the_setup_then_skip_then_the_setup_again(self):
        self.assertEqual(self.opens(), "panel")
        st, _, page = self.get("/panel")
        self.assertEqual(st, 200)
        self.assertIn('id="skip"', page)                        # /panel is the setup
        self.a.do_setup_skip()
        self.assertEqual(self.opens(), "panel")                 # /panel's own rule sends a skipped folder on
        st, loc, _ = self.get("/panel")
        self.assertEqual(st, 302)
        self.assertTrue(loc.startswith(self.root + "/?lang="), loc)
        st, _, page = self.get(loc[len(self.root):])           # the dashboard, in the app's language
        self.assertEqual(st, 200)
        self.assertIn('"blank": true', page)                    # the empty dashboard
        st, _, page = self.get("/panel?setup=1")                # "Set up" on that dashboard
        self.assertEqual(st, 200)
        self.assertIn('id="skip"', page)
        self.assertEqual(self.opens(), "panel")
        self.assertEqual(self.get("/panel")[0], 200)            # and the setup stays back


class Launch(unittest.TestCase):
    """app.py opens the entry, not the panel's own address."""

    def test_the_address_app_py_opens_is_the_entry(self):
        base = tempfile.mkdtemp(prefix="ft_open_app_")
        home = os.path.join(base, "home")
        os.makedirs(home)
        with contextlib.redirect_stdout(io.StringIO()):
            ws = app.make_workspace(os.path.join(base, "FIRE Toad"))
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_STATE_HOME=os.path.join(home, ".state"),
                   APPDATA=os.path.join(home, "AppData"), LOCALAPPDATA=os.path.join(home, "AppData"),
                   FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")
        proc = subprocess.Popen([sys.executable, os.path.join(_paths.ROOT, "app.py"), ws, "--no-browser", "--forget", "--port", "0"],
                                cwd=base, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        try:
            m, seen = None, []
            for _ in range(200):
                line = proc.stdout.readline()
                seen.append(line)
                m = re.search(r"http://(127\.0\.0\.1):(\d+)(/t/[^/\s]+)(/\S*)", line)
                if m or not line:
                    break
            self.assertTrue(m, "".join(seen)[-600:])
            self.assertEqual(m.group(4), "/open")
            c = http.client.HTTPConnection(m.group(1), int(m.group(2)), timeout=30)
            c.request("GET", m.group(3) + "/open")
            r = c.getresponse(); r.read()
            self.assertEqual((r.status, r.getheader("Location")), (302, m.group(3) + "/panel"))   # not set up: the setup
            c.close()
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            proc.stdout.close()
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
