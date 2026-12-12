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
