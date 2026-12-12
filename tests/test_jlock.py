"""jlock.py — the one-writer lock asks whether its holder is still running, on every system.

On Windows signal 0 is CTRL_C_EVENT, so `os.kill(pid, 0)` — the usual way to ask on a Mac — would
send the holder a Ctrl+C there. These pin that Windows is asked through its own call and os.kill
is never reached, and, on a Windows machine (the CI's), that the answer is right.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401
import jlock  # noqa: E402


class Alive(unittest.TestCase):
    def test_this_process_is_alive_and_nonsense_is_not(self):
        self.assertTrue(jlock._alive(os.getpid()))
        for bad in (None, "x", 0, -1):
            self.assertFalse(jlock._alive(bad), bad)

    def test_a_process_that_has_ended_is_not(self):
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        self.assertFalse(jlock._alive(p.pid))

    def test_on_windows_os_kill_is_never_used(self):
        asked = []
        with mock.patch.object(jlock.sys, "platform", "win32"), \
             mock.patch.object(jlock.os, "kill", side_effect=AssertionError("os.kill on Windows sends Ctrl+C")), \
             mock.patch.object(jlock, "_alive_windows", lambda pid: asked.append(pid) or True):
            self.assertTrue(jlock._alive(4242))
        self.assertEqual(asked, [4242])

    @unittest.skipUnless(sys.platform.startswith("win"), "asks Windows itself")
    def test_windows_answers_for_a_live_and_an_ended_process(self):
        self.assertTrue(jlock._alive_windows(os.getpid()))
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        self.assertFalse(jlock._alive_windows(p.pid))

    def test_a_dead_holders_lock_is_cleared(self):
        d = tempfile.mkdtemp()
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        with open(jlock.path(d), "w", encoding="utf-8") as fh:
            fh.write('{"pid": %d, "verb": "update", "since": "2026-12-12"}' % p.pid)
        self.assertIsNone(jlock.holder(d))
        self.assertFalse(os.path.exists(jlock.path(d)))


if __name__ == "__main__":
    unittest.main()
