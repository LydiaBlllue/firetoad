"""convert.py — the app converting a folder whose data is an older shape, by itself and safely:
a backup first; the same result tools/migrate.py gives; a step that fails puts findata/ and
dashboards/ back byte for byte; the same failed conversion is not tried again by the same app
version; and nothing happens to a folder that is already current.

The real chain is used: the schema-9 fixture (the first public commit) through this tool's own
migrate.py and sync.py. A failing step is a stand-in tool whose migrate.py breaks the data and
exits 1.
"""
import hashlib, os, shutil, subprocess, sys, tempfile, unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import convert

ROOT = _paths.ROOT
FIX9 = os.path.join(ROOT, "tests", "fixtures", "schema9")


def digest(folder):
    h = hashlib.sha256()
    for dp, _, fs in sorted(os.walk(folder)):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            with open(p, "rb") as fh:
                h.update(os.path.relpath(p, folder).encode()); h.update(fh.read())
    return h.hexdigest()


def old_workspace():
    ws = tempfile.mkdtemp(prefix="ft_conv_")
    shutil.copytree(os.path.join(FIX9, "findata"), os.path.join(ws, "findata"))
    for d in ("archive", "dashboards", "inbox"):
        os.makedirs(os.path.join(ws, d))
    with open(os.path.join(ws, "dashboards", "finance_dashboard.html"), "w") as fh:
        fh.write("<p>the page an older version built</p>")
    return ws


def sync_into(ws):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sync.py"), ws], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class Converts(unittest.TestCase):
    def setUp(self):
        self.ws = old_workspace()

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_an_old_folder_reaches_the_tool_and_keeps_a_backup(self):
        before = digest(os.path.join(self.ws, "findata"))
        want = convert.schema_of_tool(ROOT)
        self.assertTrue(convert.needed(self.ws, ROOT, "x"))
        res = convert.run(self.ws, ROOT, version="x", refresh=lambda: sync_into(self.ws), say=lambda *_: None)
        self.assertTrue(res["ok"], "\n".join(res["lines"][-20:]))
        self.assertEqual((res["from"], res["to"]), (9, want))
        self.assertEqual(convert.schema_of_workspace(self.ws), want)
        self.assertEqual(digest(os.path.join(res["backup"], "findata")), before)     # the backup is the folder as it was
        self.assertTrue(convert.money_ok(self.ws), "the converted money does not add up")
        self.assertIn("const TODAY", open(os.path.join(self.ws, "dashboards", "finance_dashboard.html")).read())
        self.assertFalse(convert.needed(self.ws, ROOT, "x"))
        self.assertIsNone(convert.run(self.ws, ROOT, version="x"))                   # current: nothing to do

    def test_the_same_result_as_migrate_py(self):
        other = old_workspace()
        try:
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "migrate.py"), other], capture_output=True, check=True)
            convert.run(self.ws, ROOT, refresh=lambda: sync_into(self.ws), say=lambda *_: None)
            self.assertEqual(digest(os.path.join(self.ws, "findata")), digest(os.path.join(other, "findata")))
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_a_held_lock_converts_nothing(self):
        import jlock
        lock = jlock.path(self.ws)
        with open(lock, "w") as fh:     # another live process: this test's parent
            fh.write('{"pid": %d, "verb": "import"}' % os.getppid())
        before = digest(os.path.join(self.ws, "findata"))
        res = convert.run(self.ws, ROOT, refresh=lambda: sync_into(self.ws), say=lambda *_: None)
        self.assertFalse(res["ok"])
        self.assertEqual(res["step"], "busy")
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)


class Restores(unittest.TestCase):
    """A stand-in tool one schema ahead whose migrate.py breaks the data and fails."""

    def setUp(self):
        self.ws = old_workspace()
        self.tool = tempfile.mkdtemp(prefix="ft_tool_")
        rb = os.path.join(self.tool, ".claude", "skills", "update-dashboard", "scripts")
        os.makedirs(rb)
        open(os.path.join(rb, "rebuild.py"), "w").write("SCHEMA = 99\n")
        os.makedirs(os.path.join(self.tool, "tools"))
        open(os.path.join(self.tool, "tools", "migrate.py"), "w").write(
            "import os, sys, shutil\nws = sys.argv[1]\n"
            "shutil.rmtree(os.path.join(ws, 'findata', 'ledgers'), ignore_errors=True)\n"
            "open(os.path.join(ws, 'findata', 'half-written.json'), 'w').write('{')\n"
            "open(os.path.join(ws, 'dashboards', 'finance_dashboard.html'), 'w').write('broken')\n"
            "print('  ✗ step 9 → 10 failed'); sys.exit(1)\n")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)
        shutil.rmtree(self.tool, ignore_errors=True)

    def test_a_failed_step_puts_everything_back(self):
        fd, dd = digest(os.path.join(self.ws, "findata")), digest(os.path.join(self.ws, "dashboards"))
        res = convert.run(self.ws, self.tool, version="1.3.0", say=lambda *_: None)
        self.assertFalse(res["ok"])
        self.assertEqual(res["step"], "migrate")
        self.assertEqual(digest(os.path.join(self.ws, "findata")), fd)
        self.assertEqual(digest(os.path.join(self.ws, "dashboards")), dd)
        self.assertTrue(any("✗" in l for l in res["lines"]))

    def test_not_tried_again_by_the_same_version(self):
        convert.run(self.ws, self.tool, version="1.3.0", say=lambda *_: None)
        self.assertFalse(convert.needed(self.ws, self.tool, "1.3.0"))
        self.assertTrue(convert.needed(self.ws, self.tool, "1.3.1"))


if __name__ == "__main__":
    unittest.main()
