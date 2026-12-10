"""Undo of the last import (snapshots.py, update.undo): what belongs with the import — the answers
to its questions, a merchant filed again — follows it, so Undo still works after step 3 and
takes them back too; anything else changed since stops it, and step 4 says why beside the
button. Until 2026-12-10 every answer took Undo away, and the refusal was said on step 2."""
import csv
import json
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import _paths
import sys
sys.path.insert(0, os.path.join(_paths.ROOT, ".claude", "skills", "local-app", "scripts"))
import confirm
import layout
import snapshots
import update

TEMPLATE = os.path.join(_paths.ROOT, "templates", "panel", "panel.html")


class Undo(unittest.TestCase):

    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="jt_undo_")
        self.addCleanup(shutil.rmtree, self.ws, ignore_errors=True)
        layout.ensure(self.ws)
        os.makedirs(os.path.join(self.ws, "inbox")); os.makedirs(os.path.join(self.ws, "archive"))
        self.w("accounts.json", {"accounts": [{"key": "chq", "inst": "Bank", "name": "Chequing", "ledger": "chq.csv"}]})
        self.w("merchants.json", {"merchants": []})
        self.w("decisions.json", {"decisions": []})
        self.w("plan.json", {"planBase": 2000})
        self.spend([["2026-03-07", "9.00", "CAD", "Dining", "BAKERY [V1/20260319]"]])
        self.before = snapshots.findata_hashes(self.ws)
        # an import: the copy first, then what it writes, the statement archived, then the note
        stmt = os.path.join(self.ws, "inbox", "March.pdf")
        with open(stmt, "w") as fh:
            fh.write("%PDF")
        filed = os.path.join(self.ws, "archive", "20260419_V1_March.pdf")
        self.snap = snapshots.take(self.ws, [(stmt, filed)], [])
        shutil.move(stmt, filed)
        self.spend([["2026-03-07", "9.00", "CAD", "Dining", "BAKERY [V1/20260319]"],
                    ["2026-03-21", "60.00", "CAD", "Other", "SHOP [V1/20260419]"]])
        self.w("decisions.json", {"decisions": [
            {"kind": "merchant", "match": "SHOP", "what": "SHOP, seen for the first time.", "default": "Other", "status": "open"}]})
        snapshots.stamp(self.ws, self.snap)
        self.imported = snapshots.findata_hashes(self.ws)
        for p in (mock.patch.object(confirm, "_after_write", lambda root: None),     # no page in a five-file workspace
                  mock.patch.object(update, "_script", lambda *a: (0, ""))):
            p.start(); self.addCleanup(p.stop)

    def w(self, n, o):
        with open(layout.path(self.ws, n), "w", encoding="utf-8") as fh:
            json.dump(o, fh)

    def spend(self, rows):
        with open(layout.path(self.ws, "spending.csv"), "w", encoding="utf-8", newline="") as fh:
            cw = csv.writer(fh); cw.writerow(["date", "amount", "currency", "category", "note"]); cw.writerows(rows)

    def test_undo_right_after_the_import_puts_it_all_back(self):
        r = update.undo(self.ws)
        self.assertEqual(r["rc"], 0, r["lines"])
        self.assertEqual(snapshots.findata_hashes(self.ws), self.before)
        self.assertEqual(os.listdir(os.path.join(self.ws, "inbox")), ["March.pdf"])

    def test_the_answers_on_step_3_leave_undo_working_and_go_with_it(self):
        r = confirm.run(self.ws, write=True, sets=["SHOP=Shopping"])
        self.assertEqual(r["rc"], 0, r["lines"])
        self.assertNotEqual(snapshots.findata_hashes(self.ws), self.imported)      # the answer was written
        r = update.undo(self.ws)
        self.assertEqual(r["rc"], 0, r["lines"])
        self.assertEqual(snapshots.findata_hashes(self.ws), self.before)           # the answer went with it
        self.assertEqual(os.listdir(os.path.join(self.ws, "inbox")), ["March.pdf"])

    def test_a_merchant_filed_again_follows_too(self):
        confirm.run(self.ws, write=True, sets=["SHOP=Shopping"])
        r = confirm.refile(self.ws, "SHOP", "Family", write=True)
        self.assertEqual(r["rc"], 0, r["lines"])
        self.assertEqual(update.undo(self.ws)["rc"], 0)
        self.assertEqual(snapshots.findata_hashes(self.ws), self.before)

    def test_a_setting_changed_after_the_import_stops_undo_and_says_so(self):
        confirm.run(self.ws, write=True, sets=["SHOP=Shopping"])
        self.w("plan.json", {"planBase": 2500})                                    # not the import's
        now = snapshots.findata_hashes(self.ws)
        r = update.undo(self.ws)
        self.assertEqual((r["rc"], r["undone"], r["why"]), (1, None, "edited"))
        self.assertEqual(r["edited"], [os.path.relpath(layout.path(self.ws, "plan.json"), os.path.join(self.ws, "findata"))])
        self.assertEqual(snapshots.findata_hashes(self.ws), now)                   # nothing was changed

    def test_an_answer_does_not_cover_a_file_the_user_had_already_edited(self):
        # merchants.json edited by hand, then an answer writes it again: Undo would lose the edit
        self.w("merchants.json", {"merchants": [{"match": "CAFE", "category": "Dining"}]})
        confirm.run(self.ws, write=True, sets=["SHOP=Shopping"])
        r = update.undo(self.ws)
        self.assertEqual((r["rc"], r["why"]), (1, "edited"))
        self.assertIn(os.path.relpath(layout.path(self.ws, "merchants.json"), os.path.join(self.ws, "findata")), r["edited"])

    def test_with_no_finished_import_there_is_nothing_to_undo(self):
        shutil.rmtree(os.path.join(self.ws, ".undo"))
        r = update.undo(self.ws)
        self.assertEqual((r["rc"], r["undone"], r["why"]), (1, None, "none"))


class Follow(unittest.TestCase):
    def test_follow_without_an_import_changes_nothing(self):
        ws = tempfile.mkdtemp(prefix="jt_follow_")
        self.addCleanup(shutil.rmtree, ws, ignore_errors=True)
        layout.ensure(ws)
        self.assertFalse(snapshots.follow(ws, snapshots.findata_hashes(ws)))
        self.assertFalse(os.path.exists(os.path.join(ws, ".undo")))


class Step4(unittest.TestCase):
    """The panel says what Undo did beside it, on step 4, in the user's words."""

    def test_the_note_is_beside_the_button(self):
        import panel
        html = panel.step5("zh", {"date": "2026-12-10", "facts": {"files": 1}, "changed": []}, "/t/x")
        self.assertLess(html.index('id="undo"'), html.index('id="undonote"'))

    def test_the_handler_says_it_there_and_by_the_reason(self):
        page = open(TEMPLATE, encoding="utf-8").read()
        h = page[page.index("if (undo) undo.onclick"):]
        h = h[:h.index("}, note);")]
        self.assertIn("$('undonote')", h)
        self.assertNotIn("ihint", h)
        for key in ("undo_edited", "undo_none", "undo_failed", "undo_done"):
            self.assertIn("T." + key, h)

    def test_every_sentence_the_panel_reads_is_sent_to_it(self):
        # the Undo sentences were written but not put in js_strings, so the page said nothing
        import strings
        page = open(TEMPLATE, encoding="utf-8").read()
        used = set(re.findall(r"\bT\.([a-z_0-9]+)", page))
        self.assertEqual(sorted(used - set(strings.js_strings("en"))), [])

    def test_every_language_has_the_sentences_and_none_points_at_lines(self):
        import strings
        for key in ("undo_edited", "undo_none", "undo_failed"):
            for lang in ("en", "zh", "fr"):
                self.assertTrue(strings.t(lang, key), (key, lang))
        self.assertNotIn("lines", strings.t("en", "undo_none"))
        self.assertNotRegex(strings.t("zh", "undo_none"), re.escape("上面的行"))


if __name__ == "__main__":
    unittest.main()
