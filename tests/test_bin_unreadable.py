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

    def test_after_a_write_that_changes_the_register_it_still_goes(self):
        # Every write changes accounts.json, and what was kept about each file was kept for the
        # register before it: read=False saw every file as not read yet, and binned none
        # (2026-12-15, the 1.11.0 test). Read once, as the panel does, then the register changes.
        import json
        import types
        import identify
        import layout
        self.assertTrue(any(identify.never(r, identify.load_register(self.tmp)) for r in identify.inbox(self.tmp)))
        p = layout.path(self.tmp, "accounts.json")
        reg = json.load(open(p, encoding="utf-8"))
        reg["accounts"][0]["asof"] = "2026-12-15"             # what a write does to the register
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(reg, fh)
        self.assertTrue(all(r["pending"] for r in identify.inbox(self.tmp, read=False)))   # stale, as it was
        said = []
        gone = update.bin_unreadable(types.SimpleNamespace(root=self.tmp), said.append)
        self.assertEqual(gone, ["screen.png"])
        self.assertEqual(self.binned, ["screen.png"])


if __name__ == "__main__":
    unittest.main()
