"""A statement dropped in again, once imported: step 1 says so beside the file, it is not counted
as ready, the import adds nothing from it and the app's import moves it to the Trash
(2026-12-19, the maintainer chose it from three drawn: 「选甲」). On a copy of the demo: a file
read as the demo's September chequing statement (the reading itself is identify's, tested
elsewhere), against the statements the demo has filed."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths
import identify

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402
import update  # noqa: E402


class ImportedBefore(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="firetoad-again-")
        self.addCleanup(shutil.rmtree, self.root, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.root, d))
        os.makedirs(os.path.join(self.root, "inbox"))
        open(os.path.join(self.root, "inbox", "September 5, 2026.pdf"), "wb").write(b"%PDF-1.4 made up")
        real = identify.identify
        def read_as_september(root, path, reg, **kw):
            r = real(root, path, reg, read=False, name=kw.get("name"), h=kw.get("h"), draft=kw.get("draft", False))
            r.update(doc=r.get("doc") or {}, key="Chequing 4471", label="Primary Chequing \u00b74471", end="2026-09-05",
                     code=None, why=None, kind="statement", pending=False, also={})
            r["doc"] = next(d for d in reg["documents"] if d["key"] == "Chequing 4471")
            return r
        p = mock.patch.object(identify, "identify", read_as_september)
        p.start(); self.addCleanup(p.stop)

    def test_it_is_marked_and_never_imported(self):
        r = identify.inbox(self.root, read=True)[0]
        self.assertTrue(r.get("already"), r)
        self.assertEqual(r["end"], "2026-09-05")
        self.assertTrue(identify.never(r, identify.load_register(self.root)))

    def test_step_1_says_it_beside_the_file_and_counts_it_not(self):
        identify.inbox(self.root, read=True)
        html, n, ready = panel.drop_zone("zh", {}, self.root)
        self.assertIn("已导入过（截至 9月5日的对账单），不会重复记账；导入后将移到废纸篓。", html)
        self.assertIn('data-check-file="never"', html)
        self.assertEqual((n, ready), (1, 0))

    def test_the_look_adds_nothing_and_names_it(self):
        r = update.run(self.root, write=False)
        self.assertEqual(r["already"], ["September 5, 2026.pdf"])
        self.assertEqual(r.get("files") or [], [])
        self.assertEqual(r.get("unknown") or [], [])

    def test_a_statement_not_yet_filed_is_not_marked(self):
        import csv
        import layout
        p = layout.path(self.root, "statements.csv")
        rows = [r for r in csv.DictReader(open(p, encoding="utf-8")) if r["to"] != "2026-09-05"]
        with open(p, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["account", "statement", "from", "to", "opening", "closing"])
            w.writeheader(); w.writerows(rows)
        r = identify.inbox(self.root, read=True)[0]
        self.assertFalse(r.get("already"))


if __name__ == "__main__":
    unittest.main()
