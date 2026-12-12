"""afterwrite.py: what follows every write, in this process (2026-12-12).

The verbs used to start rebuild.py, preflight.py and check_data.py as `sys.executable <script>`;
four of them dropped the rebuild's exit code and said "the page is rebuilt" over a failure. Here:
the real steps on a copy of the demo, a step that breaks said as broken, the money findings the
same lines the command line prints, and no script of the core starting Python again.
"""
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import _paths
import afterwrite
import check_data
import layout
import preflight
import rebuild

# what the app runs: the import, the setup, the app itself (the checkers are the maintainer's)
# What the app runs: every skill's scripts but the checkers' (developer tools, which start what
# they check on purpose), check_data.py among them (the app runs it), app.py and the two tools
# the app calls, sync.py and migrate.py.
APP_SCRIPTS = [os.path.join(_paths.SKILLS, s, "scripts")
               for s in ("update-dashboard", "setup", "local-app", "monthly-import", "fetch-statements")]
APP_FILES = [os.path.join(_paths.SKILLS, "workspace-checks", "scripts", "check_data.py"),
             os.path.join(_paths.ROOT, "app.py"),
             os.path.join(_paths.ROOT, "tools", "sync.py"), os.path.join(_paths.ROOT, "tools", "migrate.py")]


def app_code():
    """(name, code with its docstrings taken out) for every file the app runs."""
    files = [os.path.join(d, n) for d in APP_SCRIPTS if os.path.isdir(d)
             for n in sorted(os.listdir(d)) if n.endswith(".py")] + APP_FILES
    for f in files:
        with open(f, encoding="utf-8") as fh:
            yield os.path.relpath(f, _paths.ROOT), re.sub(r'"""[\s\S]*?"""', "", fh.read())


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-afterwrite-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates", "dashboards"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))

    def run_steps(self):
        res, said = {}, []
        rc = afterwrite.run(self.tmp, res, said.append)
        return rc, res, said


class Steps(Demo):
    def test_the_real_steps_on_the_demo_finish_and_find_nothing(self):
        rc, res, said = self.run_steps()
        self.assertEqual((rc, res["rebuilt"], res["findings"]), (0, True, []))
        self.assertEqual(said, ["  written; the page is rebuilt."])
        snap = preflight.snap_path(self.tmp)
        self.addCleanup(lambda: os.path.exists(snap) and os.remove(snap))
        self.assertTrue(os.path.exists(snap), "the fingerprint was not re-pointed")

    def test_a_rebuild_that_raises_is_not_called_rebuilt(self):
        with mock.patch.object(rebuild, "run", side_effect=RuntimeError("the template is gone")):
            rc, res, said = self.run_steps()
        self.assertEqual((rc, res["rebuilt"]), (2, False))
        self.assertEqual(res["findings"][0], "✗ the rebuild failed: RuntimeError: the template is gone")
        self.assertIn("NOT rebuilt", said[0])

    def test_a_rebuild_that_exits_is_not_called_rebuilt(self):
        with mock.patch.object(rebuild, "run", side_effect=SystemExit("the two cuts must agree")):
            rc, res, _ = self.run_steps()
        self.assertEqual((rc, res["rebuilt"]), (2, False))
        self.assertEqual(res["findings"][0], "✗ the rebuild failed: the two cuts must agree")

    def test_a_check_that_raises_is_a_finding(self):
        with mock.patch.object(check_data, "check", side_effect=KeyError("accounts")):
            rc, res, _ = self.run_steps()
        self.assertEqual((rc, res["rebuilt"]), (2, True))
        self.assertEqual(res["findings"], ["✗ check_data.py did not finish: KeyError: 'accounts'"])


class SameLinesAsTheCommandLine(Demo):
    def test_a_broken_balance_chain_is_found_the_way_money_prints_it(self):
        reg = __import__("json").load(open(layout.path(self.tmp, "accounts.json"), encoding="utf-8"))
        ledger = next(a["ledger"] for a in reg["accounts"] if a.get("ledger"))
        p = layout.path(self.tmp, ledger)
        rows = list(csv.DictReader(open(p, encoding="utf-8")))
        rows[-1]["balance"] = f"{float(rows[-1]['balance']) + 1:.2f}"
        with open(p, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        rc, found = check_data.check_money(self.tmp)
        cli = subprocess.run([sys.executable, os.path.join(_paths.SKILLS, "workspace-checks", "scripts", "check_data.py"),
                              self.tmp, "--money"], capture_output=True, encoding="utf-8",
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        printed = [l.strip() for l in cli.stdout.splitlines() if l.strip().startswith(("✗", "⚠"))]
        self.assertTrue(found, "the planted break was not found")
        self.assertEqual((rc, found), (cli.returncode, printed))


class NoSecondPython(unittest.TestCase):
    """Inside the native app there is no second Python to start (iOS has no processes, and an
    app's sys.executable is the app): the core calls its own scripts in this process."""

    # an interpreter first in a command: sys.executable, or a variable named python (convert.py's)
    SECOND = re.compile(r"\[\s*(sys\.executable|python)\s*,")

    def test_no_core_script_starts_python_again(self):
        bad = [n for n, code in app_code() if self.SECOND.search(code)]   # docstrings may say what used to happen
        self.assertEqual(bad, [], "these start a second Python; call the script's run() instead")

    def test_the_guard_knows_the_shapes_it_replaced(self):
        for was in ('subprocess.run([sys.executable, rb, ws, "--write"])', "_run([python, os.path.join(tool, 'tools')])"):
            self.assertTrue(self.SECOND.search(was), was)


if __name__ == "__main__":
    unittest.main()
