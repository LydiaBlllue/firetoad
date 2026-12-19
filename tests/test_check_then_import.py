"""The questions before the write (2026-12-10). The import used to write first and ask after, so
a wrong answer or an unwanted file needed an Undo; the look now returns the questions, the user
answers them, and Import writes the files and the answers together. What is left of the copy in
.undo/ is only for a write that fails (snapshots.py), and the app keeps the look while the folder
is what it looked at, so step 2 is drawn from it (server.py fresh_look).

The whole run — a look that changes nothing, an answer refused taking the write back, the
answers written with the import — is the selftest's write_check, on the demo.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

import _paths
import layout
import snapshots

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))


class TheCopy(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_copy_")
        layout.ensure(self.ws)
        os.makedirs(os.path.join(self.ws, "inbox")); os.makedirs(os.path.join(self.ws, "archive"))
        self.f = layout.path(self.ws, "banks.json")
        json.dump({"a": 1}, open(self.f, "w", encoding="utf-8"))
        self.src = os.path.join(self.ws, "inbox", "s.pdf"); open(self.src, "w", encoding="utf-8").write("x")
        self.dst = os.path.join(self.ws, "archive", "s.pdf")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_a_failed_write_is_put_back(self):
        d = snapshots.take(self.ws, [(self.src, self.dst)], [])
        json.dump({"a": 2}, open(self.f, "w", encoding="utf-8")); shutil.move(self.src, self.dst)
        snapshots.restore(self.ws, d)
        self.assertEqual(json.load(open(self.f, encoding="utf-8")), {"a": 1})
        self.assertTrue(os.path.exists(self.src))
        self.assertFalse(os.path.exists(self.dst))

    def test_nothing_is_kept_after_a_finished_write(self):
        snapshots.take(self.ws, [], [])
        snapshots.drop(self.ws)
        self.assertFalse(os.path.exists(os.path.join(self.ws, ".undo")))

    def test_a_copy_an_older_version_kept_is_cleared(self):
        old = os.path.join(self.ws, ".undo", "20261201-000000-000000")
        os.makedirs(old)
        snapshots.take(self.ws, [], [])
        self.assertFalse(os.path.exists(old))
        self.assertEqual(len(os.listdir(os.path.join(self.ws, ".undo"))), 1)

    def test_undo_is_gone_from_the_tool(self):
        import update
        self.assertFalse(hasattr(update, "undo"))
        for name in ("follow", "stamp", "newest", "edited"):
            self.assertFalse(hasattr(snapshots, name), name)


class TheKeptLook(unittest.TestCase):
    def setUp(self):
        import server
        self.ws = tempfile.mkdtemp(prefix="ft_look_")
        layout.ensure(self.ws)
        os.makedirs(os.path.join(self.ws, "inbox"))
        open(os.path.join(self.ws, "inbox", "a.pdf"), "w", encoding="utf-8").write("x")
        self.app = server.App.__new__(server.App)
        self.app.root, self.app.job, self.app.look = self.ws, None, None
        self.server = server

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_the_look_holds_while_the_folder_is_what_it_looked_at(self):
        self.app.look = {"fp": self.app.look_fp(), "result": {"questions": {"items": []}}}
        self.assertIsNotNone(self.app.fresh_look())

    def test_a_file_added_and_the_look_is_run_again(self):
        self.app.look = {"fp": self.app.look_fp(), "result": {}}
        open(os.path.join(self.ws, "inbox", "b.pdf"), "w", encoding="utf-8").write("y")
        self.assertIsNone(self.app.fresh_look())

    def test_a_balance_typed_and_the_look_is_run_again(self):
        self.app.look = {"fp": self.app.look_fp(), "result": {}}
        json.dump({"b": 1}, open(layout.path(self.ws, "banks.json"), "w", encoding="utf-8"))
        self.assertIsNone(self.app.fresh_look())

    def test_the_answers_reach_confirm_by_key(self):
        self.assertEqual(self.server.App._sets({"m:CAFE": "Dining", "t:x": " "}), ["key:m:CAFE=Dining"])
        with self.assertRaises(ValueError):
            self.server.App._sets(["m:CAFE=Dining"])


class ThePage(unittest.TestCase):
    def test_three_steps_and_no_undo(self):
        import panel
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        self.assertEqual(sorted(set(panel.VIEW_OF.values())), [1, 2, 3])
        self.assertEqual(page.count('class="card view"'), 3)
        self.assertNotIn("/api/undo", page)
        self.assertIn("{write: true, answers: pending, shown: (Q.items || []).length}", page, "Import no longer carries the answers")


if __name__ == "__main__":
    unittest.main()
