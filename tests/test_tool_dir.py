"""layout.tool_dir — the app runs its own tool; a workspace is read only for its data.

A workspace carries a copy of the tool for the chat, which runs the scripts it finds there. Until
2026-12-12 the app read that copy too: check_data's T1 loaded the folder's rebuild.py and ran it,
rebuild.py and the panel read the folder's templates/, and a conversion ran the folder's
rebuild.py and checks. So a copy edited in the chat, or left behind by an older version, changed
what the app did, and the native app would run code it found in a user's folder. These pin the
line: the tool's files come from where the running code is, and a folder whose copy is broken or
missing is imported, rebuilt and checked the same.
"""
import contextlib
import io
import os
import re
import shutil
import tempfile
import unittest

import _paths
import afterwrite  # noqa: E402
import check_data  # noqa: E402
import layout  # noqa: E402
from test_afterwrite import app_code  # noqa: E402


class Where(unittest.TestCase):
    def test_the_tool_is_the_folder_these_scripts_are_in(self):
        self.assertEqual(os.path.realpath(layout.tool_dir()), os.path.realpath(_paths.ROOT))
        self.assertTrue(os.path.isfile(layout.template("dashboards", "finance_dashboard.html")))
        self.assertTrue(os.path.isfile(layout.template("panel", "panel.html")))


class NotTheFolders(unittest.TestCase):
    """No file the app runs reaches into a workspace for the tool's own files."""

    READS = re.compile(r'join\(\s*(root|ws|self\.root|workspace)\s*,\s*"(templates|\.claude|tools)"')
    WRITER = os.path.join("tools", "sync.py")     # it writes the chat's copy, and only writes

    def test_the_tool_is_read_from_the_tool(self):
        bad = [n for n, code in app_code() if n != self.WRITER and self.READS.search(code)]
        self.assertEqual(bad, [], "these read the tool from the workspace; use layout.tool_dir()")

    def test_the_guard_knows_the_shapes_it_replaced(self):
        for was in ('os.path.join(root, "templates", "dashboards")',
                    'os.path.join(root, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py")',
                    'os.path.join(ws, ".claude", "skills", "workspace-checks")'):
            self.assertTrue(self.READS.search(was), was)


class ABrokenCopy(unittest.TestCase):
    """A workspace whose copy of the tool is broken — its rebuild.py raises, its templates/ are
    gone — is rebuilt and checked by this tool exactly as one with no copy at all."""

    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="firetoad-brokencopy-")
        self.addCleanup(shutil.rmtree, self.ws, True)
        for d in ("findata", "dashboards"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.ws, d))
        os.makedirs(os.path.join(self.ws, "inbox"))
        scripts = os.path.join(self.ws, ".claude", "skills", "update-dashboard", "scripts")
        os.makedirs(scripts)
        with open(os.path.join(scripts, "rebuild.py"), "w", encoding="utf-8") as fh:
            fh.write('raise SystemExit("the folder\'s copy was run")\n')

    def checked(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = check_data.main([self.ws])
        return rc, out.getvalue()

    def test_rebuilt_and_checked_by_this_tool(self):
        rc, res, said = 0, {}, []
        rc = afterwrite.run(self.ws, res, said.append)
        self.assertEqual((rc, res["rebuilt"], res["findings"]), (0, True, []), said)
        rc, out = self.checked()
        self.assertNotIn("copy was run", out)
        self.assertFalse(re.search(r"✗ \[T1\]", out), out)

    def test_t1_still_checks_with_no_templates_in_the_folder(self):
        # a page edited in place: T1 has to see it from this tool's template, not skip it
        page = os.path.join(self.ws, "dashboards", "finance_dashboard.html")
        with open(page, encoding="utf-8") as fh:
            src = fh.read()
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(src.replace("const IMPORT_DAY = ", "const IMPORT_DAY = 27 || ", 1))
        rc, out = self.checked()
        self.assertTrue(re.search(r"✗ \[T1\].*edited in place", out), out)


if __name__ == "__main__":
    unittest.main()
