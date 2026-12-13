"""The packaged Windows app's own window (winwindow.py, 2026-12-12): the rules that need no window.

Where a page's link goes, the question when the window is closed while something is written,
the dialog's safe answer where none can be shown, when app.py picks this window, and the
installer's script. The window itself (pywebview, WebView2) is checked by installing the app on
a Windows computer; the calls that need Windows but no person — the WebView2 runtime found,
one window per user — run on the CI's Windows machine and are skipped elsewhere.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
sys.path.insert(0, os.path.join(_paths.ROOT, "build"))
import winwindow  # noqa: E402
import strings  # noqa: E402

PORT = 51234
WIN = sys.platform.startswith("win")


class Links(unittest.TestCase):
    def setUp(self):
        self.shell = winwindow.Shell("en", lambda: None, store=tempfile.mkdtemp())
        self.shell.port = PORT
        self.api = winwindow.Api(self.shell)

    def test_the_web_and_mail_open_outside(self):
        for u in ("https://github.com/x/y", "mailto:someone@example.com"):
            with mock.patch.object(winwindow.webbrowser, "open") as o:
                self.assertTrue(self.api.open(u))
            o.assert_called_once_with(u)

    def test_nothing_else_is_opened_by_the_page(self):
        for u in (f"http://127.0.0.1:{PORT}/t/a/panel", "file:///C:/Windows/notepad.exe", "javascript:alert(1)",
                  "http://127.0.0.1:9/other"):
            with mock.patch.object(winwindow.webbrowser, "open") as o:
                self.assertFalse(self.api.open(u))
            o.assert_not_called()

    def test_the_page_script_marks_the_window_and_sends_other_links_out(self):
        self.assertIn("window.FIRETOAD_WINDOW = true", winwindow.PAGE_JS)
        self.assertIn("pywebview.api.open", winwindow.PAGE_JS)


class Closing(unittest.TestCase):
    def shell(self, verb):
        s = winwindow.Shell("zh", lambda: verb, store=tempfile.mkdtemp())
        s.quit_when_idle = mock.Mock()
        return s

    def test_nothing_written_closes(self):
        self.assertTrue(self.shell(None).closing())

    def test_an_import_running_asks_and_quits_when_it_finishes(self):
        s = self.shell("import")
        when = strings.t("zh", "quit_when_done")
        with mock.patch.object(winwindow, "ask", return_value=when) as ask:
            self.assertFalse(s.closing())
        text, buttons, _ = ask.call_args[0]
        self.assertEqual((text, buttons), (strings.t("zh", "quit_busy_import"), [when, strings.t("zh", "quit_keep")]))
        s.quit_when_idle.assert_called_once()

    def test_keep_using_keeps_the_window(self):
        s = self.shell("save")
        with mock.patch.object(winwindow, "ask", return_value=strings.t("zh", "quit_keep")):
            self.assertFalse(s.closing())
        s.quit_when_idle.assert_not_called()


class Ask(unittest.TestCase):
    def test_where_no_dialog_can_be_shown_the_first_button_the_safe_one(self):
        for err in (AttributeError("no TaskDialogIndirect"), OSError("refused")):
            with mock.patch.object(winwindow, "_task_dialog", side_effect=err):
                self.assertEqual(winwindow.ask("?", ["Create my folder", "Quit"]), "Create my folder")

    def test_the_chosen_button_and_none_for_closed(self):
        with mock.patch.object(winwindow, "_task_dialog", return_value=1):
            self.assertEqual(winwindow.ask("?", ["a", "b"]), "b")
        with mock.patch.object(winwindow, "_task_dialog", return_value=None):
            self.assertIsNone(winwindow.ask("?", ["a", "b"]))


class AppPicksTheWindow(unittest.TestCase):
    def setUp(self):
        import app
        self.app = app
        self.a = mock.Mock(no_browser=False, window=False)

    def test_the_packaged_windows_app_uses_its_window(self):
        with mock.patch.object(self.app.sys, "platform", "win32"), mock.patch.object(self.app, "FROZEN", True), \
             mock.patch.object(winwindow, "available", return_value=True), \
             mock.patch.object(strings.languages, "system", return_value="en"):
            self.assertTrue(self.app.windows_window(self.a))
            shell = self.app.own_window(self.a, mock.Mock(), lambda: None)
        self.assertIsInstance(shell, winwindow.Shell)

    def test_without_webview2_the_browser_as_before(self):
        slog = mock.Mock()
        with mock.patch.object(self.app.sys, "platform", "win32"), mock.patch.object(self.app, "FROZEN", True), \
             mock.patch.object(winwindow, "available", return_value=False):
            self.assertIsNone(self.app.own_window(self.a, slog, lambda: None))
        slog.warning.assert_called_once()

    def test_python3_app_py_and_no_browser_keep_the_browser(self):
        with mock.patch.object(self.app.sys, "platform", "win32"), mock.patch.object(self.app, "FROZEN", False):
            self.assertFalse(self.app.windows_window(self.a))
        self.a.no_browser = True
        with mock.patch.object(self.app.sys, "platform", "win32"), mock.patch.object(self.app, "FROZEN", True):
            self.assertFalse(self.app.windows_window(self.a))

    def test_the_first_question_is_a_windows_dialog_with_a_pc_sentence(self):
        with mock.patch.object(self.app.sys, "platform", "win32"), \
             mock.patch.object(winwindow, "ask", return_value="x") as ask:
            self.assertEqual(self.app.ask_choice("?", ["x", "y"]), "x")
        ask.assert_called_once()
        self.assertNotIn("Mac", strings.t("en", "welcome_pc"))
        self.assertNotIn("Mac", strings.t("zh", "welcome_pc"))


class Installer(unittest.TestCase):
    def test_per_user_x64_and_the_folder_left_alone(self):
        import build
        s = build.inno_script("1.9.0", r"C:\w\dist\FIRE Toad", r"C:\w\dist", r"C:\w\build\icon.ico")
        for line in ("PrivilegesRequired=lowest", r"DefaultDirName={localappdata}\Programs\FIRE Toad",
                     "ArchitecturesAllowed=x64compatible", "AppVersion=1.9.0", "OutputBaseFilename=FIRE-Toad-1.9.0-Setup",
                     "AppId=" + build.APP_ID):
            self.assertIn(line, s)
        self.assertNotIn("Documents", s)          # the user's FIRE Toad folder is never the installer's
        self.assertEqual(build.installer_name("1.9.0"), "FIRE-Toad-1.9.0-Setup.exe")

    def test_the_icon_is_there(self):
        self.assertTrue(os.path.getsize(os.path.join(_paths.ROOT, "build", "icon.ico")) > 1000)


@unittest.skipUnless(WIN, "Windows only: runs on the CI's Windows machine")
class OnWindows(unittest.TestCase):
    def test_the_webview2_runtime_is_found(self):
        self.assertRegex(winwindow.webview2_version() or "", r"^\d+\.\d+")

    def test_one_window_per_user(self):
        pid_file = os.path.join(tempfile.mkdtemp(), "window.pid")
        self.assertFalse(winwindow.another_running(pid_file))
        with open(pid_file, encoding="utf-8") as f:
            self.assertEqual(f.read(), str(os.getpid()))
        with mock.patch.object(winwindow, "bring_forward") as fwd:
            self.assertTrue(winwindow.another_running(pid_file))
        fwd.assert_called_once_with(os.getpid())


if __name__ == "__main__":
    unittest.main()
