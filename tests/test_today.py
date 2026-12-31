"""The dashboard the app serves is built for today (server.py App.fresh; 2026-11-16:
"does the app know the date?").

The page reads nothing at runtime, so its "today" is the day it was built; the app rebuilds it
first when that day is not today's. From 1.2.0 to 1.3.0 it never did: the day was looked for in
the page's first 200,000 characters, the page's words in two languages had moved it past them,
and "no day found" was taken for "nothing to do" without a word (found 2026-12-04). Two things
are pinned so that cannot happen quietly again: the day is read by rebuild.py, beside the code
that writes it (`built_for`), and a day that cannot be read means rebuild, said in the log.

The rule and its edges are held on a page made by hand, with the rebuild counted and not run;
then once for real, on a copy of the demo with `demo` taken off — never anyone's folder.
"""
import datetime
import http.client
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import rebuild  # noqa: E402
import server  # noqa: E402
from clock import clock  # noqa: E402

DAY = re.compile(r'(?m)^let TODAY = "(\d{4}-\d{2}-\d{2})"')     # as rebuild.py writes it (rebuild.DECL)


def page_at(d, day, before=0):
    """A page whose day sits `before` characters in."""
    os.makedirs(os.path.join(d, "dashboards"), exist_ok=True)
    p = os.path.join(d, "dashboards", "finance_dashboard.html")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("<script>\n" + "/" * before + f'\nconst TODAY = "{day}";\n</script>\n')
    return p


class TheDayOfAPage(unittest.TestCase):
    """rebuild.built_for: the reader, kept beside the writer."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ft_day_")
        self.p = os.path.join(self.d, "page.html")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def write(self, text):
        with open(self.p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return self.p

    def test_it_reads_what_a_build_writes(self):
        # the template's line, filled the way every constant is filled
        src, note = rebuild.apply_one('<script>\nconst STR = {};\nconst TODAY = "";\n</script>\n', "TODAY", "2026-03-09")
        self.assertTrue(note)
        self.assertEqual(rebuild.built_for(self.write(src)), "2026-03-09")

    def test_the_demo_s_page_is_built_for_the_demo_s_own_day(self):
        page = os.path.join(_paths.ROOT, "dashboards", "finance_dashboard.html")
        self.assertEqual(rebuild.built_for(page), clock(_paths.ROOT)[0].isoformat())

    def test_spacing_and_position_do_not_matter(self):
        self.assertEqual(rebuild.built_for(self.write('const TODAY="2026-03-09";\n')), "2026-03-09")
        self.assertEqual(rebuild.built_for(self.write("/" * 1_000_000 + '\nconst TODAY   =   "2026-03-09";\n')), "2026-03-09")

    def test_a_template_has_no_day(self):
        self.assertIsNone(rebuild.built_for(self.write('const TODAY = "";\n')))
        self.assertIsNone(rebuild.built_for(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html")))

    def test_what_is_not_a_day_is_no_day(self):
        for text in ("<p>no day here</p>", 'const TODAY = "soon";\n', "const TODAY = 20260309;\n", 'const TODAY = "2026-02-30";\n'):
            self.assertIsNone(rebuild.built_for(self.write(text)), text)

    def test_a_file_that_is_not_there_has_no_day(self):
        self.assertIsNone(rebuild.built_for(os.path.join(self.d, "nothing.html")))


class TheRule(unittest.TestCase):
    """fresh() on a hand-made page: when the rebuild is called for, and when it is not."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ft_today_")
        os.makedirs(os.path.join(self.d, "findata", "register"))
        with open(os.path.join(self.d, "findata", "register", "profile.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": 19}, fh)
        self.app = server.App(self.d)
        self.calls = []
        self.real = server.rebuild.run
        server.rebuild.run = lambda root, write=False, **kw: self.calls.append((root, write)) or {"written": ["x"]}
        self.today = datetime.date.today()
        self.yesterday = (self.today - datetime.timedelta(days=1)).isoformat()

    def tearDown(self):
        server.rebuild.run = self.real
        shutil.rmtree(self.d, ignore_errors=True)

    def test_a_page_built_on_an_earlier_day_is_rebuilt(self):
        self.app.fresh(page_at(self.d, self.yesterday))
        self.assertEqual(self.calls, [(self.d, True)])

    def test_the_day_is_found_wherever_it_sits_in_the_page(self):
        # 1.3.0's page carries it about 230,000 characters in, and a user's rows push it further
        for before in (230_000, 1_000_000):
            self.calls.clear()
            self.app.fresh(page_at(self.d, self.yesterday, before))
            self.assertEqual(self.calls, [(self.d, True)], f"the day {before:,} characters in")

    def test_a_page_built_today_is_left_alone(self):
        self.app.fresh(page_at(self.d, self.today.isoformat(), 230_000))
        self.assertEqual(self.calls, [])

    def no_day(self):
        p = page_at(self.d, self.yesterday)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("<p>no day here</p>")
        return p

    def test_a_page_whose_day_cannot_be_read_is_rebuilt_and_it_is_said(self):
        # not knowing is not "nothing to do": that is how three releases served an old page
        with self.assertLogs("firetoad.app", level="WARNING") as said:
            self.app.fresh(self.no_day())
        self.assertEqual(self.calls, [(self.d, True)])
        self.assertIn("could not be read", said.output[0])

    def test_a_page_a_rebuild_cannot_give_a_day_is_tried_once_a_day(self):
        p = self.no_day()
        with self.assertLogs("firetoad.app", level="WARNING"):
            self.app.fresh(p)
        self.app.fresh(p)
        self.app.fresh(p)
        self.assertEqual(len(self.calls), 1)

    def test_an_unreadable_day_is_tried_again_once_the_folder_is_free(self):
        p = self.no_day()
        self.assertIsNone(self.app.lock.acquire("import"))
        try:
            self.app.fresh(p)                   # held: nothing tried, so nothing marked as tried
        finally:
            self.app.lock.release()
        self.assertEqual(self.calls, [])
        with self.assertLogs("firetoad.app", level="WARNING"):
            self.app.fresh(p)
        self.assertEqual(len(self.calls), 1)

    def test_a_folder_newer_than_the_app_is_not_written_to_even_with_no_day(self):
        self.app.tool = {"state": "newer"}
        self.app.fresh(self.no_day())
        self.assertEqual(self.calls, [])

    def test_a_rebuild_that_refuses_leaves_the_old_page(self):
        # rebuild.py refuses with SystemExit, which is no Exception: after a conversion that failed,
        # the folder is still the older shape, and the dashboard's request ended with no answer
        def refuse(root, write=False, **kw):
            raise SystemExit("findata/ is schema 30 and this tool builds schema 31")
        server.rebuild.run = refuse
        with self.assertLogs("firetoad.app", level="ERROR") as said:
            self.app.fresh(page_at(self.d, self.yesterday))
        self.assertIn("rebuild for today failed", said.output[0])
        self.assertIsNone(self.app.lock.acquire("import"))      # and the folder is free again
        self.app.lock.release()

    def test_the_day_is_asked_of_rebuild(self):
        # one reader, the builder's: whatever it says the page's day is, the rule follows
        real = server.rebuild.built_for
        p = page_at(self.d, self.yesterday)
        try:
            server.rebuild.built_for = lambda page: self.today.isoformat()
            self.app.fresh(p)
            self.assertEqual(self.calls, [])
            server.rebuild.built_for = lambda page: "2000-01-01"
            self.app.fresh(page_at(self.d, self.today.isoformat()))
            self.assertEqual(self.calls, [(self.d, True)])
        finally:
            server.rebuild.built_for = real

    def test_a_folder_newer_than_the_app_is_not_written_to(self):
        self.app.tool = {"state": "newer"}
        self.app.fresh(page_at(self.d, self.yesterday))
        self.assertEqual(self.calls, [])

    def test_nothing_is_rebuilt_while_another_writer_holds_the_folder(self):
        self.assertIsNone(self.app.lock.acquire("import"))
        try:
            self.app.fresh(page_at(self.d, self.yesterday))
        finally:
            self.app.lock.release()
        self.assertEqual(self.calls, [])

    def test_the_lock_is_given_back(self):
        self.app.fresh(page_at(self.d, self.yesterday))
        self.assertIsNone(self.app.lock.holder())

    def asking_rates(self, moved):
        asked, real = [], server.rates.refresh
        def fake(root, timeout=30, **kw):
            asked.append(timeout)
            return 0, "stand-in", moved
        server.rates.refresh = fake
        self.addCleanup(setattr, server.rates, "refresh", real)
        return asked

    def test_the_days_exchange_rates_are_asked_for_once_and_a_rate_that_moved_rebuilds_todays_page(self):
        # the maintainer, 2026-12-06: the rates follow when the app opens, not only at an import
        asked = self.asking_rates(moved=3)
        p = page_at(self.d, self.today.isoformat())
        self.app.fresh(p)
        self.app.fresh(p)
        self.assertEqual(asked, [server.RATES_WAIT])          # once a day, and never for long
        self.assertEqual(self.calls, [(self.d, True)])

    def test_rates_that_did_not_move_leave_todays_page_alone(self):
        asked = self.asking_rates(moved=0)
        self.app.fresh(page_at(self.d, self.today.isoformat()))
        self.assertEqual((len(asked), self.calls), (1, []))

    def test_no_rates_are_asked_for_while_another_writer_holds_the_folder(self):
        asked = self.asking_rates(moved=3)
        self.assertIsNone(self.app.lock.acquire("import"))
        try:
            self.app.fresh(page_at(self.d, self.yesterday))
        finally:
            self.app.lock.release()
        self.assertEqual((asked, self.calls), ([], []))
        self.app.fresh(page_at(self.d, self.yesterday))       # asked once the folder is free
        self.assertEqual((len(asked), self.calls), (1, [(self.d, True)]))

    def test_a_rebuild_that_fails_leaves_the_old_page_and_the_lock_free(self):
        def boom(root, write=False, **kw):
            raise RuntimeError("the build broke")
        server.rebuild.run = boom
        p = page_at(self.d, self.yesterday)
        logging_off = server.log.disabled
        server.log.disabled = True              # the failure is logged with its traceback; not into the test's output
        try:
            self.app.fresh(p)                   # an old page beats no page
        finally:
            server.log.disabled = logging_off
        self.assertIn(self.yesterday, open(p, encoding="utf-8").read())
        self.assertIsNone(self.app.lock.holder())


class ForReal(unittest.TestCase):
    """The demo's own page was built for the demo's day. In a folder that is somebody's, the app
    serves it rebuilt for today."""

    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="ft_today_ws_")
        cls.ws = os.path.join(cls.base, "ws")
        for d in ("findata", "dashboards", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(cls.ws, d))
        prof = os.path.join(cls.ws, "findata", "register", "profile.json")
        with open(prof, encoding="utf-8") as fh:
            p = json.load(fh)
        p["demo"] = False
        with open(prof, "w", encoding="utf-8") as fh:
            json.dump(p, fh, indent=2, ensure_ascii=False)
        u = {}
        threading.Thread(target=lambda: server.serve(cls.ws, 0, ready=lambda url, a: u.update(u=url, a=a)), daemon=True).start()
        for _ in range(200):
            if "u" in u:
                break
            time.sleep(0.05)
        cls.a = u["a"]
        q = urllib.parse.urlparse(u["u"])
        cls.host, cls.port, cls.root = q.hostname, q.port, q.path.rsplit("/panel", 1)[0]

    @classmethod
    def tearDownClass(cls):
        cls.a.httpd.shutdown()
        shutil.rmtree(cls.base, ignore_errors=True)

    def test_the_page_served_is_built_for_today(self):
        on_disk = os.path.join(self.ws, "dashboards", "finance_dashboard.html")
        with open(on_disk, encoding="utf-8") as fh:
            text = fh.read()
        m = DAY.search(text)
        today = datetime.date.today().isoformat()
        self.assertLess(m.group(1), today, "the demo's page is built for the demo's own day")
        self.assertGreater(m.start(), 200_000, "and its day sits past the part that used to be read")
        c = http.client.HTTPConnection(self.host, self.port, timeout=120)
        c.request("GET", self.root + "/?lang=en")
        r = c.getresponse()
        page = r.read().decode("utf-8")
        c.close()
        self.assertEqual(r.status, 200)
        self.assertEqual(DAY.search(page).group(1), today)
        self.assertIsNone(self.a.lock.holder())


if __name__ == "__main__":
    unittest.main()
