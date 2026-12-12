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
APP_SCRIPTS = [os.path.join(_paths.SKILLS, s, "scripts") for s in ("update-dashboard", "setup", "local-app")]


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
                              self.tmp, "--money"], capture_output=True, text=True)
        printed = [l.strip() for l in cli.stdout.splitlines() if l.strip().startswith(("✗", "⚠"))]
        self.assertTrue(found, "the planted break was not found")
        self.assertEqual((rc, found), (cli.returncode, printed))


class NoSecondPython(unittest.TestCase):
    """Inside the native app there is no second Python to start (iOS has no processes, and an
    app's sys.executable is the app): the core calls its own scripts in this process."""

    def test_no_core_script_starts_python_again(self):
        bad = []
        for d in APP_SCRIPTS:
            for n in sorted(f for f in os.listdir(d) if f.endswith(".py")):
                code = re.sub(r'"""[\s\S]*?"""', "", open(os.path.join(d, n), encoding="utf-8").read())
                if re.search(r"subprocess\.\w+\(\s*\[\s*sys\.executable", code):    # docstrings may say what used to happen
                    bad.append(n)
        self.assertEqual(bad, [], "these start a second Python; call the script's run() instead")


if __name__ == "__main__":
    unittest.main()
