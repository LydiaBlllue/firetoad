"""Settings › Software Update through the app (server.py do_updates, app.py relaunch_later,
appwindow.py's Check for Updates…; 2026-12-06, the maintainer: 「更新能不能手动看有没有新版本。学习苹果
手机更新的方法。」).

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
