"""What the installer carries is enough to convert an older folder.

From the checkout every file of the tool is there, so a file the app reads and build.py leaves
out is missed by every other test: 1.14.0's first build could not convert a folder with a README,
because docs/how-it-works.md was not in it (2026-12-30). Here the installer's files are staged as
build.py stages them, and that copy converts the folder and brings its copy of the tool up to date.
"""
import contextlib, importlib.util, io, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

import _paths

ROOT = _paths.ROOT
BUILD = os.path.join(ROOT, "build", "build.py")
CONVERT = """
import os, sys
tool, ws = sys.argv[1:3]
sys.path[:0] = [tool, os.path.join(tool, "tools"), os.path.join(tool, ".claude", "skills", "local-app", "scripts")]
import app, convert, sync
assert sync.TOOL == os.path.realpath(tool), sync.TOOL
r = convert.run(ws, refresh=lambda: app.refresh_tool(ws))
print("\\n".join(r["lines"][-12:]))
sys.exit(0 if r["ok"] else 1)
"""


@unittest.skipUnless(os.path.exists(BUILD), "a workspace has no build/")
class TheInstallersFiles(unittest.TestCase):

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="ft_bundle_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        spec = importlib.util.spec_from_file_location("firetoad_build", BUILD)
        build = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "path", list(sys.path)), contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(build)
            self.tool = build.stage(self.tmp)

    def test_they_convert_a_folder_that_has_a_readme(self):
        ws = os.path.join(self.tmp, "folder")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "schema18", "findata"), os.path.join(ws, "findata"))
        for d in ("archive", "dashboards", "inbox"):
            os.makedirs(os.path.join(ws, d))
        readme = os.path.join(ws, "README.md")
        with open(readme, "w", encoding="utf-8") as fh:
            fh.write("My notes.\n\n<!-- LINT:FAULTS n=1 -->\nThe selftest plants 1 fault.\n")
        env = dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1", HOME=self.tmp)
        r = subprocess.run([sys.executable, "-c", CONVERT, self.tool, ws], cwd=self.tmp, env=env,
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(readme, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("My notes.", text)
        self.assertNotIn("n=1 ", text)      # the tool's own number, read from docs/how-it-works.md


class ACopyThatCannotBeUpdated(unittest.TestCase):

    def test_it_is_said_and_the_app_still_opens(self):
        """The folder's copy of the tool is the chat's; the app runs its own."""
        sys.path.insert(0, ROOT)
        self.addCleanup(sys.path.remove, ROOT)
        import app
        import sync
        with mock.patch.object(sync, "main", side_effect=FileNotFoundError("docs/gone.md")):
            rc, out = app.refresh_tool("/nowhere")
        self.assertEqual(rc, 1)
        self.assertIn("docs/gone.md", out)


if __name__ == "__main__":
    unittest.main()
