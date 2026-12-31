"""A statement dropped in again, once imported: step 1 says so beside the file, and the look
counts it apart from the statements it adds (2026-12-19, the maintainer chose it from three
drawn: 「选甲」). The import reads it as always: rows matched one by one, nothing twice. On a copy of the demo: a file
read as the demo's September chequing statement (the reading itself is identify's, tested
elsewhere), against the statements the demo has filed."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _month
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

    def test_it_is_marked_and_still_read(self):
        r = identify.inbox(self.root, read=True)[0]
        self.assertTrue(r.get("already"), r)
        self.assertEqual(r["end"], "2026-09-05")
        self.assertFalse(identify.never(r, identify.load_register(self.root)))   # a lost row comes back

    def test_the_page_says_it_beside_the_file(self):
        identify.inbox(self.root, read=True)
        # once the check has read it and finds nothing new to record in it
        look = {"filed": 1, "held": [], "per": {"September 5, 2026.pdf": {"n": 0, "kind": "again"}}}
        html = _month.month(self.root, look=look)
        self.assertIn("已导入过（截至 9月5日的对账单），不会重复记账", _month.row(html, "September 5, 2026.pdf"))
        self.assertIn("Primary Chequing \u00b74471", html)
        self.assertEqual(_month.files(html), (1, 0))
        # a lost row put back is said as what is recorded, never as nothing
        look["per"]["September 5, 2026.pdf"]["n"] = 2
        self.assertIn("待入账 2 笔", _month.row(_month.month(self.root, look=look), "September 5, 2026.pdf"))

    def test_the_look_counts_it_apart(self):
        # update reads the file itself: the stand-in reading above is identify's alone
        src = open(os.path.join(_paths.SKILLS, "update-dashboard", "scripts", "update.py"), encoding="utf-8").read()
        self.assertIn('plan.counts["statements_again" if again else "statements"] += 1', src)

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
