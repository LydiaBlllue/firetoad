"""Settings › Software Update through the app (server.py do_updates, app.py relaunch_later,
appwindow.py's Check for Updates…; 2026-12-06).

Check for Updates says up to date, a new version, or not reached; Update Now downloads and checks
the new version, then the app quits and opens again so the launch installs it — after an import
that is writing has finished, and only in the packaged app. The network and the app's own hooks
are stood in for: nothing is downloaded, nothing quits.
"""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import appwindow  # noqa: E402
import server  # noqa: E402
import updates  # noqa: E402
from test_updates import Release  # noqa: E402

sys.path.insert(0, _paths.ROOT)
import app as app_py  # noqa: E402


def wait_for(cond, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


class FakeHttpd:
    def __init__(self):
        self.stopped = threading.Event()

    def shutdown(self):
        self.stopped.set()


class Base(unittest.TestCase):
    hooks = True

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ft_swu_")
        os.makedirs(os.path.join(self.d, "findata", "register"))
        self.staged, self.relaunched = [], []
        hooks = {"stage": self.stage, "relaunch": lambda: self.relaunched.append(True)} if self.hooks else {}
        self.app = server.App(self.d, tool_hooks=hooks)
        self.app.version = lambda: "1.4.0"
        self.app.httpd = FakeHttpd()
        updates.set_count(self.d, False)     # counting is not what is tested here
        self.net = Release()
        self.real = updates.urllib.request.urlopen
        updates.urllib.request.urlopen = self.net
        self.offline = os.environ.pop("FIRETOAD_OFFLINE", None)

    def tearDown(self):
        updates.urllib.request.urlopen = self.real
        if self.offline is not None:
            os.environ["FIRETOAD_OFFLINE"] = self.offline
        self.app.lock.release()
        shutil.rmtree(self.d, ignore_errors=True)

    def stage(self, version):
        self.staged.append(version)
        updates.staged_result(self.d, version, True)
        return True


class CheckForUpdates(Base):
    def test_up_to_date(self):
        self.net.latest = "v1.4.0"
        st = self.app.do_updates({"check": True})
        self.assertEqual((st["reached"], st["newer"]), (True, False))
        self.assertTrue(st["checkedAt"])

    def test_a_new_version_with_its_notes_and_update_now(self):
        updates.set_auto(self.d, False)
        st = self.app.do_updates({"check": True})
        self.assertEqual((st["newer"], st["latest"], st["canSelf"]), (True, "1.4.1", True))
        self.assertTrue(st["notes"])
        self.assertEqual(self.staged, [])     # automatic updates off: nothing downloads until Update Now

    def test_with_automatic_updates_on_a_found_version_starts_downloading(self):
        self.app.do_updates({"check": True})
        self.assertTrue(wait_for(lambda: self.staged == ["1.4.1"]))
        self.assertEqual(self.relaunched, [])  # the automatic way installs at the next launch, by itself

    def test_offline(self):
        self.net.fail = ("api.github.com",)
        st = self.app.do_updates({"check": True})
        self.assertIs(st["reached"], False)
        self.assertFalse(st["newer"])

    def test_under_firetoad_offline_nothing_is_sent(self):
        os.environ["FIRETOAD_OFFLINE"] = "1"
        try:
            st = self.app.do_updates({"check": True})
        finally:
            os.environ.pop("FIRETOAD_OFFLINE", None)
        self.assertIs(st["reached"], False)
        self.assertEqual(self.net.calls, [])


class UpdateNow(Base):
    def setUp(self):
        super().setUp()
        updates.set_auto(self.d, False)
        self.app.do_updates({"check": True})

    def test_downloads_then_quits_and_opens_again(self):
        st = self.app.do_updates({"install": True})
        self.assertTrue(st["installing"])
        self.assertTrue(wait_for(self.app.httpd.stopped.is_set))
        self.assertEqual(self.staged, ["1.4.1"])
        self.assertEqual(self.relaunched, [True])

    def test_already_downloaded_quits_at_once(self):
        updates.staged_result(self.d, "1.4.1", True)
        self.app.do_updates({"install": True})
        self.assertTrue(wait_for(self.app.httpd.stopped.is_set))
        self.assertEqual(self.staged, [])
        self.assertEqual(self.relaunched, [True])

    def test_waits_for_an_import_that_is_writing(self):
        busy = [True]
        self.app.busy = lambda: "import" if busy[0] else None
        self.app.do_updates({"install": True})
        self.assertTrue(wait_for(lambda: self.staged == ["1.4.1"]))
        time.sleep(0.6)
        self.assertEqual(self.relaunched, [])
        busy[0] = False
        self.assertTrue(wait_for(self.app.httpd.stopped.is_set))
        self.assertEqual(self.relaunched, [True])

    def test_a_download_that_fails_does_not_quit(self):
        def bad(version):
            updates.staged_result(self.d, version, False, "signed by someone else")
            return False
        self.app.tool_hooks["stage"] = bad
        self.app.do_updates({"install": True})
        self.assertTrue(wait_for(lambda: not self.app.updates_status()["installing"]))
        self.assertFalse(self.app.httpd.stopped.is_set())
        self.assertEqual(self.relaunched, [])
        self.assertTrue(self.app.updates_status()["stageFailed"])

    def test_nothing_newer_is_refused(self):
        self.net.latest = "v1.4.0"
        self.app.do_updates({"check": True})
        with self.assertRaises(ValueError):
            self.app.do_updates({"install": True})


class LeftOpen(Base):
    """An app left open looks again on a later day, when its window is come back to (2026-12-30:
    1.11.4, open since Dec 22, never heard of 1.11.5)."""

    def setUp(self):
        super().setUp()
        self.day = "2026-12-22"
        real = updates._today
        updates._today = lambda: self.day
        self.addCleanup(lambda: setattr(updates, "_today", real))
        self.net.latest = "v1.4.0"
        self.app.start_check()                      # the launch
        self.assertTrue(wait_for(lambda: not self.app._checking))
        self.asked = len(self.net.calls)

    def settle(self):
        """What the page does: ask until the check and the download are over."""
        out = []
        self.assertTrue(wait_for(lambda: not out.append(self.app.came_back("en")) and not out[-1]["wait"]))
        return out[-1]["toast"]

    def test_the_same_day_asks_nothing_more(self):
        self.net.latest = "v1.4.1"
        self.assertIsNone(self.settle())
        self.assertEqual(len(self.net.calls), self.asked)

    def test_a_later_day_checks_downloads_and_says_so_once_with_its_link(self):
        self.day, self.net.latest = "2026-12-26", "v1.4.1"
        self.assertTrue(self.app.came_back("en")["wait"])
        said = self.settle()
        self.assertEqual(self.staged, ["1.4.1"])
        self.assertIn("FIRE Toad 1.4.1 is downloaded.", said)
        self.assertIn("#p=set&amp;ss=update", said)
        self.assertEqual(len(self.net.calls), self.asked + 1)
        self.assertIsNone(self.settle(), "said once a launch")
        self.assertEqual(len(self.net.calls), self.asked + 1, "asked once a day")

    def test_offline_the_page_stops_asking(self):
        # under FIRETOAD_OFFLINE the day's check leaves no mark, so it stays due
        self.day = "2026-12-26"
        with mock.patch.dict(os.environ, {"FIRETOAD_OFFLINE": "1"}):    # put back before tearDown puts its own
            self.assertIsNone(self.settle())
            self.assertFalse(self.app.came_back("en")["wait"])

    def test_automatic_updates_off_asks_nothing(self):
        updates.set_auto(self.d, False)
        self.day, self.net.latest = "2026-12-26", "v1.4.1"
        self.assertIsNone(self.settle())
        self.assertEqual(len(self.net.calls), self.asked)

    def test_a_download_that_failed_waits_for_the_next_day(self):
        def bad(version):
            self.staged.append(version)
            updates.staged_result(self.d, version, False, "no network")
            return False
        self.app.tool_hooks["stage"] = bad
        self.day, self.net.latest = "2026-12-26", "v1.4.1"
        self.assertIn("could not be downloaded", self.settle())
        self.settle()
        self.assertEqual(self.staged, ["1.4.1"])

    def test_a_check_by_hand_is_not_said_again(self):
        self.net.latest = "v1.4.1"
        self.app.do_updates({"check": True})
        self.assertTrue(wait_for(lambda: self.staged == ["1.4.1"]))
        self.assertIsNone(self.settle())


class CameBack(unittest.TestCase):
    def test_the_app_brought_to_the_front_tells_its_page(self):
        ran = []
        shell = appwindow.Shell("en", lambda: None)
        shell.came_back()                           # before the window is made: nothing to tell
        shell.view = type("View", (), {"evaluateJavaScript_completionHandler_": lambda self, js, done: ran.append(js)})()
        shell.came_back()
        self.assertEqual(ran, ["window.dispatchEvent(new Event('focus'));"])
        self.assertIn('window.addEventListener("focus",back)', server.panel.update_watch("en", "/t/x"))


class NotThePackagedApp(Base):
    hooks = False

    def test_says_where_to_download_and_refuses_update_now(self):
        st = self.app.do_updates({"check": True})
        self.assertTrue(st["newer"])
        self.assertFalse(st["canSelf"])
        self.assertTrue(st["site"]["zh"].startswith("https://"))
        with self.assertRaises(ValueError):
            self.app.do_updates({"install": True})


class Relaunch(unittest.TestCase):
    def test_the_app_and_the_process_are_arguments_never_shell_text(self):
        seen = []
        app_py.relaunch_later("/Applications/FIRE Toad.app", pid=4242, popen=lambda argv, **kw: seen.append((argv, kw)))
        argv, kw = seen[0]
        self.assertEqual(argv[:2], ["/bin/sh", "-c"])
        self.assertNotIn("FIRE Toad", argv[2])
        self.assertEqual(argv[3:], ["sh", "4242", "/Applications/FIRE Toad.app"])
        self.assertTrue(kw["start_new_session"])

    def test_only_the_packaged_app(self):
        with self.assertRaises(RuntimeError):
            app_py.relaunch_later("/usr/bin/python3", pid=1, popen=lambda *a, **k: None)


class Menu(unittest.TestCase):
    def test_check_for_updates_is_in_the_app_menu_after_about(self):
        first = [it[0] if it else None for it in appwindow.MENU[0][1]]
        self.assertEqual(first[:2], ["m_about", "m_check_updates"])

    def test_it_opens_software_update_on_the_dashboard(self):
        self.assertEqual(appwindow.update_url("http://127.0.0.1:5123/t/abc/open"),
                         "http://127.0.0.1:5123/t/abc/#p=set&ss=update")


if __name__ == "__main__":
    unittest.main()
