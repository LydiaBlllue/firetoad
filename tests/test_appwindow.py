"""The packaged Mac app's own window (appwindow.py, 2026-12-06): the rules that need no window.

Which address opens in the window and which in the browser, the zoom steps, the question asked
when the window is closed while something is written, the menu's shortcuts and words, the
pages' window mark, and that the server does not quit by itself while the window is its
client. The window itself (AppKit, WebKit) is checked by opening the packaged app.
"""
import os
import re
import sys
import time
import unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import appwindow  # noqa: E402
import strings  # noqa: E402

PORT = 51234


class Where(unittest.TestCase):
    def test_the_servers_own_pages_open_in_the_window(self):
        self.assertEqual(appwindow.where(f"http://127.0.0.1:{PORT}/t/abc/panel", PORT), "here")
        self.assertEqual(appwindow.where(f"http://127.0.0.1:{PORT}/t/abc/?lang=zh#home", PORT), "here")

    def test_the_web_opens_in_the_browser(self):
        for u in ("https://firetoad.app/", "https://github.com/x/y/releases", "http://example.com/a?b=1",
                  "mailto:someone@example.com"):
            self.assertEqual(appwindow.where(u, PORT), "browser", u)

    def test_another_local_port_or_a_file_goes_nowhere(self):
        # a page on another local port is not this app's, and a file: never opens from a page
        self.assertEqual(appwindow.where("http://127.0.0.1:9999/x", PORT), "ignore")
        self.assertEqual(appwindow.where("file:///etc/hosts", PORT), "ignore")
        self.assertEqual(appwindow.where("javascript:alert(1)", PORT), "ignore")
        self.assertEqual(appwindow.where("http://127.0.0.1/x", None), "ignore")

    def test_the_pages_own_blank_and_data_addresses_stay(self):
        for u in ("about:blank", "data:text/plain,hi", "blob:http://127.0.0.1:51234/0a1b"):
            self.assertEqual(appwindow.where(u, PORT), "here", u)

    def test_a_broken_address_is_ignored_not_raised(self):
        self.assertEqual(appwindow.where("http://[::1", PORT), "ignore")
        self.assertEqual(appwindow.where("", PORT), "ignore")


class Zoom(unittest.TestCase):
    def test_in_and_out_walk_the_steps(self):
        self.assertEqual(appwindow.zoom_step(1.0, +1), 1.1)
        self.assertEqual(appwindow.zoom_step(1.0, -1), 0.9)
        self.assertEqual(appwindow.zoom_step(1.13, +1), 1.25)   # a level between two steps

    def test_it_stops_at_both_ends_and_resets_to_one(self):
        self.assertEqual(appwindow.zoom_step(appwindow.ZOOMS[-1], +1), appwindow.ZOOMS[-1])
        self.assertEqual(appwindow.zoom_step(appwindow.ZOOMS[0], -1), appwindow.ZOOMS[0])
        self.assertEqual(appwindow.zoom_step(2.5, 0), 1.0)


class Quitting(unittest.TestCase):
    def test_an_import_and_the_setup_are_named(self):
        self.assertEqual(appwindow.busy_key("import"), "quit_busy_import")
        self.assertEqual(appwindow.busy_key("account"), "quit_busy_import")   # a statement attached is imported
        self.assertEqual(appwindow.busy_key("setup"), "quit_busy_setup")
        self.assertEqual(appwindow.busy_key("answers"), "quit_busy_save")

    def test_every_question_and_button_is_in_both_languages(self):
        for k in ("quit_busy_import", "quit_busy_setup", "quit_busy_save", "quit_when_done", "quit_keep",
                  "win_ok", "win_cancel"):
            self.assertIn(k, strings.S, k)
            self.assertTrue(re.search(r"[一-鿿]", strings.t("zh", k)), k)
            self.assertFalse(re.search(r"[一-鿿]", strings.t("en", k)), k)

    def test_the_title_is_the_products_name_in_the_pages_language(self):
        self.assertEqual(strings.t(appwindow.lang_of("zh-CN"), "win_title"), "FIRE蛙")
        self.assertEqual(strings.t(appwindow.lang_of("zh"), "win_title"), "FIRE蛙")
        self.assertEqual(strings.t(appwindow.lang_of("en"), "win_title"), "FIRE Toad")
        self.assertEqual(strings.t(appwindow.lang_of(None), "win_title"), "FIRE Toad")


class Menu(unittest.TestCase):
    def shortcuts(self):
        out = {}
        for _, items in appwindow.MENU:
            for it in items:
                if it and it[2]:
                    out[(it[2], it[3])] = it[1]
        return out

    def test_the_keys_a_browser_had_are_here(self):
        k = self.shortcuts()
        for key, action in ((("q", "cmd"), "terminate:"), (("w", "cmd"), "performClose:"), (("p", "cmd"), "printPage:"),
                            (("+", "cmd"), "zoomIn:"), (("-", "cmd"), "zoomOut:"), (("0", "cmd"), "actualSize:"),
                            (("[", "cmd"), "goBack:"), (("]", "cmd"), "goForward:"), (("r", "cmd"), "reload:"),
                            (("c", "cmd"), "copy:"), (("v", "cmd"), "paste:"), (("x", "cmd"), "cut:"),
                            (("a", "cmd"), "selectAll:"), (("z", "cmd"), "undo:")):
            self.assertEqual(k.get(key), action, key)

    def test_no_shortcut_is_given_twice(self):
        seen = []
        for _, items in appwindow.MENU:
            seen += [(it[2], it[3]) for it in items if it and it[2]]
        self.assertEqual(len(seen), len(set(seen)))

    def test_every_word_of_the_menu_is_in_both_languages(self):
        for title, items in appwindow.MENU:
            for k in [title] + [it[0] for it in items if it]:
                if k:
                    self.assertIn(k, strings.S, k)
                    self.assertTrue(re.search(r"[一-鿿]|FIRE", strings.t("zh", k)), k)


class Pages(unittest.TestCase):
    """The tab notes are a browser's: in the window they are never shown."""

    def test_the_panel_keeps_its_tab_notes_out_of_the_window(self):
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        self.assertIn("var inWindow = !!window.FIRETOAD_WINDOW;", page)
        self.assertIn("if (!inWindow) try {\n    var bc = new BroadcastChannel", page)
        self.assertIn("if (++missed >= 2 && !inWindow) tabNote(T.tab_closed)", page)

    def test_the_dashboard_keeps_its_closed_note_out_of_the_window(self):
        page = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        m = re.search(r"if\(location\.protocol[^\n]*\n(?:[^\n]*\n){0,4}?[^\n]*shell\.app_closed", page)
        self.assertIsNotNone(m)
        self.assertIn("!window.FIRETOAD_WINDOW", page[m.start():m.end()].splitlines()[0])

    def test_the_mark_is_what_the_pages_read(self):
        self.assertEqual(appwindow.MARK, "window.FIRETOAD_WINDOW = true;")


class Server(unittest.TestCase):
    def test_the_window_turns_the_idle_exit_off(self):
        import inspect
        import server
        self.assertEqual(inspect.signature(server.serve).parameters["idle_exit"].default, server.IDLE_EXIT)
        src = inspect.getsource(server.serve)
        self.assertIn("if idle_exit:", src)

    def test_busy_names_a_writing_verb_and_not_a_dry_run(self):
        import server
        app = server.App.__new__(server.App)
        app.job = None
        self.assertIsNone(app.busy())
        app.job = server.Job("import", False)
        self.assertIsNone(app.busy())                  # a dry run writes nothing
        app.job = server.Job("import", True)
        self.assertEqual(app.busy(), "import")
        app.job.finish({})
        self.assertIsNone(app.busy())


class Launcher(unittest.TestCase):
    def test_python3_app_py_keeps_the_browser(self):
        sys.path.insert(0, _paths.ROOT)
        import app
        import argparse
        a = argparse.Namespace(no_browser=False, window=False)
        self.assertIsNone(app.own_window(a, None, lambda: None))          # not packaged: the browser
        a = argparse.Namespace(no_browser=True, window=True)
        self.assertIsNone(app.own_window(a, None, lambda: None))          # --no-browser: neither


if __name__ == "__main__":
    unittest.main()
