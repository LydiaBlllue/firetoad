"""A file that can never be imported goes to the Trash once the app's import has written
(update.bin_unreadable, identify.never, 2026-12-15); the chat's import stops and asks instead."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _paths
import host
import update


class AfterTheAppsImport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-bin-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))
        with open(os.path.join(self.tmp, "inbox", "screen.png"), "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\n" + b"\0" * 64)          # a picture; the demo keeps no account from one
        self.binned = []
        trash = mock.patch.object(host, "trash", side_effect=lambda p: self.binned.append(os.path.basename(p)) or os.remove(p))
        trash.start()
        self.addCleanup(trash.stop)

    def run_import(self, **kw):
        with _paths.after_write(), mock.patch.object(update.jlock, "held_by_other", return_value=None):
            return update.run(self.tmp, write=True, **kw)

    def test_the_app_moves_it_to_the_trash_and_says_so(self):
        r = self.run_import(leave_unnamed=True)
        self.assertEqual(r["trashed"], ["screen.png"])
        self.assertEqual(self.binned, ["screen.png"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "inbox", "screen.png")))
        self.assertIn("to the Trash, as they cannot be imported: screen.png", "\n".join(r["lines"]))

    def test_the_chat_stops_and_the_file_stays(self):
        r = self.run_import()
        self.assertNotIn("trashed", r)
        self.assertEqual(self.binned, [])
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "inbox", "screen.png")))


if __name__ == "__main__":
    unittest.main()
