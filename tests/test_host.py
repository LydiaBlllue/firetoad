"""host.py — the four things the core asks of the system, and a host app handing in its own.

The native app runs the core where `security`, `defaults`, PyObjC and ocrmac are not there (a
sandbox, iOS), so the core asks host.py and Swift provides each one (2026-12-12). These pin that:
every caller goes through host, `provide` replaces what it is given and nothing else, the
defaults stay out of a system they cannot serve, and no other script calls the system for these.

Nothing here reaches the real Trash or Keychain: _paths puts functions in their place that fail
a test, and each test hands in its own.
"""
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths
import ai  # noqa: E402
import host  # noqa: E402
import languages  # noqa: E402
import ocr  # noqa: E402

SCRIPTS = os.path.join(_paths.SKILLS, "update-dashboard", "scripts")


class Provide(unittest.TestCase):
    def test_it_replaces_what_it_is_given_and_hands_back_the_old(self):
        mine = lambda: ["fr-CA"]  # noqa: E731
        trash_before = host.trash
        old = host.provide(languages=mine)
        try:
            self.assertIs(host.languages, mine)
            self.assertEqual(list(old), ["languages"])
            self.assertIs(host.trash, trash_before)   # the others are left as they were
        finally:
            host.provide(**old)
        self.assertIsNot(host.languages, mine)

    def test_a_name_it_does_not_have_is_refused(self):
        with self.assertRaises(TypeError):
            host.provide(trash_can=print)
        self.assertNotIn("trash_can", vars(host))

    def test_a_test_cannot_reach_the_computers_trash_or_keychain(self):
        for name in ("trash", "secret_get", "secret_set", "secret_delete"):
            with self.assertRaises(AssertionError, msg=name):
                getattr(host, name)("x")


class Callers(unittest.TestCase):
    """Each caller asks host, so what a host app provides is what the core uses."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.kept = {}
        env = {k: v for k, v in os.environ.items() if k not in ("FIRETOAD_AI_KEY", "JADE_AI_KEY", "FIRETOAD_AI_NO_KEYCHAIN")}
        self.env = mock.patch.dict(os.environ, env, clear=True)
        self.env.start()
        self.old = host.provide(secret_get=lambda s, a: self.kept.get((s, a)),
                                secret_set=lambda s, a, v: self.kept.__setitem__((s, a), v) is None,
                                secret_delete=lambda s, a: self.kept.pop((s, a), None) and None)

    def tearDown(self):
        host.provide(**self.old)
        self.env.stop()
        shutil.rmtree(self.tmp)

    def test_an_ai_key_is_kept_by_the_host_and_never_in_a_file(self):
        self.assertEqual(ai.key_set(self.tmp, "claude", "k-1"), "keychain")
        self.assertEqual(self.kept, {(ai.SERVICE, "claude"): "k-1"})
        self.assertEqual(ai.key_get(self.tmp, "claude"), "k-1")
        self.assertFalse(any(n.endswith(".key") for _, _, fs in os.walk(self.tmp) for n in fs))
        ai.key_delete(self.tmp, "claude")
        self.assertEqual(self.kept, {})
        self.assertIsNone(ai.key_get(self.tmp, "claude"))

    def test_a_key_kept_under_the_old_name_is_still_found(self):
        self.kept[(ai.SERVICE, "anthropic")] = "k-old"
        self.assertEqual(ai.key_get(self.tmp, "claude"), "k-old")

    def test_a_host_with_no_secrets_leaves_the_key_in_the_owner_only_file(self):
        host.provide(secret_set=lambda s, a, v: False)
        self.assertEqual(ai.key_set(self.tmp, "claude", "k-2"), "file")
        self.assertEqual(ai.key_get(self.tmp, "claude"), "k-2")

    def test_the_rule_stays_with_ai_a_test_switch_means_the_host_is_not_asked(self):
        os.environ["FIRETOAD_AI_NO_KEYCHAIN"] = "1"
        ai.key_set(self.tmp, "claude", "k-3")
        self.assertEqual(self.kept, {})

    def test_the_language_is_the_hosts(self):
        with mock.patch.object(host, "languages", lambda: ["zh-Hans-CA", "en-CA"]):
            self.assertEqual(languages.system(), "zh")
        with mock.patch.object(host, "languages", lambda: ["xx-YY"]):
            self.assertEqual(languages.system(), languages.BASE)

    def test_a_screenshot_is_read_by_the_host(self):
        seen = []
        box = {"text": "余额 $1,234.56", "conf": 1.0, "x": 0.1, "y": 0.2, "w": 0.5, "h": 0.05}
        with mock.patch.object(host, "text_boxes", lambda p, langs: seen.append((p, tuple(langs))) or [box]):
            res = ocr.read("shot.png")
        self.assertEqual(seen, [("shot.png", ("zh-Hans", "en-US"))])
        self.assertEqual((res["boxes"], res["error"]), (1, None))
        self.assertTrue(res["candidates"])

    def test_a_host_with_no_text_reading_falls_back_to_typing(self):
        def none(p, langs):
            raise ImportError("no Vision here")
        with mock.patch.object(host, "text_boxes", none):
            res = ocr.read("shot.png")
        self.assertTrue(res["error"])
        self.assertEqual(res["candidates"], [])


class Defaults(unittest.TestCase):
    """What host.py does by itself, on a system it cannot serve: nothing, and says so."""

    def test_elsewhere_there_is_no_keychain_and_nothing_is_run(self):
        real = _paths.REAL_HOST
        with mock.patch.object(host.sys, "platform", "linux"), \
             mock.patch("subprocess.run", side_effect=AssertionError("ran a command")):
            self.assertIsNone(real["secret_get"]("s", "a"))
            self.assertFalse(real["secret_set"]("s", "a", "v"))
            self.assertIsNone(real["secret_delete"]("s", "a"))
            with self.assertRaises(OSError):
                real["trash"]("/nowhere/file.pdf")

    def test_elsewhere_the_language_is_the_locales(self):
        with mock.patch.object(host.sys, "platform", "linux"), \
             mock.patch.dict(os.environ, {"LC_ALL": "fr_CA.UTF-8"}):
            self.assertEqual(host.languages(), ["fr_CA.UTF-8"])


class OnWindows(unittest.TestCase):
    """Windows is asked through its own calls (ctypes): the Recycle Bin, the Credential Manager —
    where an AI key would otherwise sit in a file Windows does not protect — and the display
    languages. The first three tests run anywhere and pin which call each default makes; the rest
    run only on a Windows machine (the CI's), never on the maintainer's Mac."""

    def test_each_default_goes_to_windows_own_call_and_runs_no_command(self):
        real, seen = _paths.REAL_HOST, []
        with mock.patch.object(host.sys, "platform", "win32"), \
             mock.patch("subprocess.run", side_effect=AssertionError("ran a command")), \
             mock.patch.object(host, "_win_recycle", lambda p: seen.append(("recycle", p))), \
             mock.patch.object(host, "_win_cred", lambda *a: seen.append(a) or "k"), \
             mock.patch.object(host, "_win_languages", lambda: ["zh-CN", "en-US"]):
            real["trash"]("C:\\ws\\inbox\\a.pdf")
            self.assertEqual(real["secret_get"]("s", "a"), "k")
            self.assertEqual(real["secret_set"]("s", "a", "v"), "k")
            real["secret_delete"]("s", "a")
            self.assertEqual(host.languages(), ["zh-CN", "en-US"])
        self.assertEqual(seen, [("recycle", "C:\\ws\\inbox\\a.pdf"), ("get", "s", "a"), ("set", "s", "a", "v"),
                                ("delete", "s", "a")])

    def test_a_windows_language_tag_is_understood(self):
        with mock.patch.object(host, "languages", lambda: ["zh-CN", "en-US"]):
            self.assertEqual(languages.system(), "zh")

    def test_on_windows_an_ai_key_goes_to_the_credential_manager_not_a_file(self):
        tmp, kept = tempfile.mkdtemp(), {}

        def cred(what, s, a, v=None):
            if what == "set":
                kept[(s, a)] = v
                return True
            return kept.get((s, a))
        quiet = {n: "" for n in ("FIRETOAD_AI_KEY", "JADE_AI_KEY", "FIRETOAD_AI_NO_KEYCHAIN")}
        old = host.provide(**{n: _paths.REAL_HOST[n] for n in ("secret_get", "secret_set")})
        try:
            with mock.patch.object(host.sys, "platform", "win32"), mock.patch.object(host, "_win_cred", cred), \
                 mock.patch.dict(os.environ, quiet):
                self.assertEqual(ai.key_set(tmp, "claude", "k-win"), "keychain")
                self.assertEqual(ai.key_get(tmp, "claude"), "k-win")
            self.assertEqual(kept, {(ai.SERVICE, "claude"): "k-win"})
            self.assertFalse(any(n.endswith(".key") for _, _, fs in os.walk(tmp) for n in fs))
        finally:
            host.provide(**old)
            shutil.rmtree(tmp)

    @unittest.skipUnless(sys.platform.startswith("win"), "the real Recycle Bin")
    def test_windows_recycles_a_file_and_it_is_gone_from_the_folder(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "statement.pdf")
            with open(p, "wb") as fh:
                fh.write(b"%PDF-1.4 test")
            self.assertIsNone(_paths.REAL_HOST["trash"](p))
            self.assertFalse(os.path.exists(p))
            with self.assertRaises(OSError):
                _paths.REAL_HOST["trash"](p)          # not there any more: said, not ignored
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(sys.platform.startswith("win"), "the real Credential Manager")
    def test_windows_keeps_a_secret_and_forgets_it(self):
        real, service = _paths.REAL_HOST, "FIRE Toad test " + str(os.getpid())
        try:
            self.assertIsNone(real["secret_get"](service, "acct"))
            self.assertTrue(real["secret_set"](service, "acct", "sk-ü-1"))
            self.assertEqual(real["secret_get"](service, "acct"), "sk-ü-1")
            self.assertTrue(real["secret_set"](service, "acct", "sk-2"))
            self.assertEqual(real["secret_get"](service, "acct"), "sk-2")
        finally:
            real["secret_delete"](service, "acct")
        self.assertIsNone(real["secret_get"](service, "acct"))

    @unittest.skipUnless(sys.platform.startswith("win"), "the real display languages")
    def test_windows_names_its_display_languages(self):
        tags = host.languages()
        self.assertTrue(tags and all(re.match(r"[A-Za-z]{2,3}", t) for t in tags), tags)


class OnlyHostAsksTheSystem(unittest.TestCase):
    """No other script in the core calls the system for these four, so a host that provides them
    has provided all of it. local-app/ is not the core: it is the web app's host (its server, and
    appwindow.py, the packaged app's window, which is AppKit by nature)."""

    SYSTEM = re.compile(r'\[\s*"(security|defaults)"|from ocrmac|from Foundation|NSFileManager|"~/\.Trash"')

    def test_the_four_system_calls_are_in_host_alone(self):
        found = []
        for d in ("update-dashboard", "setup", "monthly-import"):
            sd = os.path.join(_paths.SKILLS, d, "scripts")
            for name in sorted(os.listdir(sd)) if os.path.isdir(sd) else []:
                if name.endswith(".py") and name != "host.py":
                    with open(os.path.join(sd, name), encoding="utf-8") as fh:
                        if self.SYSTEM.search(fh.read()):
                            found.append(f"{d}/{name}")
        self.assertEqual(found, [])

    def test_the_guard_finds_them_in_host(self):
        with open(os.path.join(SCRIPTS, "host.py"), encoding="utf-8") as fh:
            src = fh.read()
        for what in ('["security"', '["defaults"', "from ocrmac", "from Foundation", "NSFileManager", '"~/.Trash"'):
            self.assertTrue(self.SYSTEM.search(what) and what in src, what)


if __name__ == "__main__":
    unittest.main()
