"""convert.py — the app converting a folder whose data is an older shape, by itself and safely:
a backup first; the same result tools/migrate.py gives; a step that fails puts findata/,
dashboards/ and the notes file back byte for byte; the same failed conversion is not tried again by the same app
version; and nothing happens to a folder that is already current.

The real chain is used: the schema-9 fixture (the first public commit) through this tool's own
migrate.py and sync.py, all in this process: a conversion starts no second Python (2026-12-12).
A failing step is migrate.main replaced by one that breaks the data and exits 1.
"""
import contextlib, datetime, hashlib, io, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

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
    with open(os.path.join(ws, "dashboards", "finance_dashboard.html"), "w", encoding="utf-8") as fh:
        fh.write("<p>the page an older version built</p>")
    return ws


def schema23_workspace():
    """The schema-18 fixture (release 1.0.0) taken step by step to 23, the last schema a release
    shipped before OWNER.md became USER.md, with the user's notes and an answer kept for a file."""
    ws = tempfile.mkdtemp(prefix="ft_conv23_")
    shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "schema18", "findata"), os.path.join(ws, "findata"))
    for d in ("archive", "dashboards", "inbox", ".firetoad"):
        os.makedirs(os.path.join(ws, d))
    for n in range(18, 23):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", f"migrate_{n}to{n + 1}.py"), ws],
                           capture_output=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0, r.stdout + r.stderr
    with open(os.path.join(ws, "OWNER.md"), "w", encoding="utf-8") as fh:
        fh.write(NOTES)
    with open(os.path.join(ws, ".firetoad", "identified.json"), "w", encoding="utf-8") as fh:
        fh.write('{"register": "", "files": {}, "owner": {"abc": {"skip": true}}}')
    return ws


NOTES = "# OWNER.md — my notes\n\nMy bank is RBC; reply in English.\n"


def read(ws, name):
    with open(os.path.join(ws, name), encoding="utf-8") as fh:
        return fh.read()


def sync_into(ws):
    """app.py refresh_tool's work: sync.py into the folder, in this process."""
    import sync
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = sync.main(["sync.py", ws])
    return rc, out.getvalue()


def no_second_python():
    """Fail on any process started: a conversion runs in the app's own interpreter."""
    boom = AssertionError("started a process")
    return mock.patch.multiple(subprocess, run=mock.Mock(side_effect=boom), Popen=mock.Mock(side_effect=boom))


def breaks_and_fails(damage):
    """migrate.main replaced: does `damage` to the folder named in argv, prints a failure, exits 1."""
    def main(argv):
        damage(argv[1])
        print("  ✗ step 9 → 10 failed")
        return 1
    return main


class Converts(unittest.TestCase):
    def setUp(self):
        self.ws = old_workspace()

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_an_old_folder_reaches_the_tool_and_keeps_a_backup(self):
        before = digest(os.path.join(self.ws, "findata"))
        want = convert.schema_of_tool()
        self.assertTrue(convert.needed(self.ws, "x"))
        with no_second_python():
            res = convert.run(self.ws, version="x", refresh=lambda: sync_into(self.ws), say=lambda *_: None)
        self.assertTrue(res["ok"], "\n".join(res["lines"][-20:]))
        self.assertEqual((res["from"], res["to"]), (9, want))
        self.assertEqual(convert.schema_of_workspace(self.ws), want)
        self.assertEqual(digest(os.path.join(res["backup"], "findata")), before)     # the backup is the folder as it was
        self.assertTrue(convert.money_ok(self.ws), "the converted money does not add up")
        self.assertIn("let TODAY", open(os.path.join(self.ws, "dashboards", "finance_dashboard.html"), encoding="utf-8").read())
        self.assertFalse(convert.needed(self.ws, "x"))
        self.assertIsNone(convert.run(self.ws, version="x"))                         # current: nothing to do

    def test_the_same_result_as_migrate_py(self):
        other = old_workspace()
        try:
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "migrate.py"), other], capture_output=True, check=True)
            convert.run(self.ws, refresh=lambda: sync_into(self.ws), say=lambda *_: None)
            self.assertEqual(digest(os.path.join(self.ws, "findata")), digest(os.path.join(other, "findata")))
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_a_held_lock_converts_nothing(self):
        import jlock
        lock = jlock.path(self.ws)
        with open(lock, "w", encoding="utf-8") as fh:     # another live process: this test's parent
            fh.write('{"pid": %d, "verb": "import"}' % os.getppid())
        before = digest(os.path.join(self.ws, "findata"))
        res = convert.run(self.ws, refresh=lambda: sync_into(self.ws), say=lambda *_: None)
        self.assertFalse(res["ok"])
        self.assertEqual(res["step"], "busy")
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)


class Schema23(unittest.TestCase):
    """The step to 24 renames OWNER.md and rewrites `owner`; through the app it is done the same
    safe way as any conversion, and put back whole when a step fails."""

    def setUp(self):
        self.ws = schema23_workspace()

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_a_schema_23_folder_reaches_the_tool_with_user_md(self):
        import json
        res = convert.run(self.ws, version="x", refresh=lambda: sync_into(self.ws), say=lambda *_: None)
        self.assertTrue(res["ok"], "\n".join(res["lines"][-20:]))
        self.assertEqual(res["from"], 23)
        self.assertEqual(read(self.ws, "USER.md"), NOTES)
        self.assertFalse(os.path.exists(os.path.join(self.ws, "OWNER.md")))
        self.assertEqual(read(os.path.join(res["backup"], "files"), "OWNER.md"), NOTES)     # in the backup as it was
        prof = json.loads(read(self.ws, os.path.join("findata", "register", "profile.json")))
        self.assertEqual(prof["user"], "Emma Roy"); self.assertNotIn("owner", prof)
        self.assertIn('"user"', read(self.ws, os.path.join(".firetoad", "identified.json")))
        self.assertTrue(convert.money_ok(self.ws))

    def test_a_failed_step_puts_owner_md_back(self):
        def damage(ws):
            os.rename(os.path.join(ws, "OWNER.md"), os.path.join(ws, "USER.md"))
            open(os.path.join(ws, ".firetoad", "identified.json"), "w", encoding="utf-8").write("{}")
        ident = read(self.ws, os.path.join(".firetoad", "identified.json"))
        with mock.patch.object(convert, "schema_of_tool", return_value=99), \
             mock.patch.object(convert.migrate, "main", breaks_and_fails(damage)):
            res = convert.run(self.ws, version="1.7.0", say=lambda *_: None)
        self.assertFalse(res["ok"])
        self.assertEqual(read(self.ws, "OWNER.md"), NOTES)
        self.assertFalse(os.path.exists(os.path.join(self.ws, "USER.md")))     # did not exist before
        self.assertEqual(read(self.ws, os.path.join(".firetoad", "identified.json")), ident)


class Restores(unittest.TestCase):
    """A tool one schema ahead whose migration breaks the data and fails."""

    def setUp(self):
        self.ws = old_workspace()

        def damage(ws):
            shutil.rmtree(os.path.join(ws, "findata", "ledgers"), ignore_errors=True)
            open(os.path.join(ws, "findata", "half-written.json"), "w", encoding="utf-8").write("{")
            open(os.path.join(ws, "dashboards", "finance_dashboard.html"), "w", encoding="utf-8").write("broken")
        self.ahead = [mock.patch.object(convert, "schema_of_tool", return_value=99),
                      mock.patch.object(convert.migrate, "main", breaks_and_fails(damage))]
        for p in self.ahead:
            p.start()

    def tearDown(self):
        for p in self.ahead:
            p.stop()
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_a_failed_step_puts_everything_back(self):
        fd, dd = digest(os.path.join(self.ws, "findata")), digest(os.path.join(self.ws, "dashboards"))
        res = convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertFalse(res["ok"])
        self.assertEqual(res["step"], "migrate")
        self.assertEqual(digest(os.path.join(self.ws, "findata")), fd)
        self.assertEqual(digest(os.path.join(self.ws, "dashboards")), dd)
        self.assertTrue(any("✗" in l for l in res["lines"]))

    def test_a_read_only_folder_in_it_is_put_back_whole(self):
        # deleted first and copied after, the copy stopped at it and findata/ was left half empty (issue 296)
        reg = os.path.join(self.ws, "findata", "register")
        os.makedirs(reg, exist_ok=True)
        with open(os.path.join(reg, "kept.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        os.chmod(reg, 0o555)
        self.addCleanup(lambda: os.path.isdir(reg) and os.chmod(reg, 0o755))
        before = digest(os.path.join(self.ws, "findata"))
        res = convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertFalse(res["ok"])
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)
        self.assertEqual([n for n in os.listdir(self.ws) if n.startswith(".findata")], [])
        convert._discard(res["backup"])                 # a read-only folder in it would stop the test's own cleaning up
        self.assertFalse(os.path.exists(res["backup"]))

    def test_no_room_and_stopped_after_the_first_folder(self):
        """findata/ took the backup's own copy, then dashboards/ could not be put back: the next
        launch must not read "no findata in the backup" as "there was none"."""
        before, page = digest(os.path.join(self.ws, "findata")), digest(os.path.join(self.ws, "dashboards"))
        copytree, rename = shutil.copytree, os.rename

        def full(src, dst, *a, **k):
            if os.path.basename(dst).endswith(".ready"):
                raise OSError(28, "No space left on device")
            return copytree(src, dst, *a, **k)

        def stops(src, dst):
            if os.path.basename(dst) == "dashboards":
                raise OSError(5, "Input/output error")
            return rename(src, dst)
        with mock.patch.object(convert.shutil, "copytree", full), mock.patch.object(convert.os, "rename", stops):
            with self.assertRaises(OSError):
                convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertTrue(convert.finish_restore(self.ws))
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)
        self.assertEqual(digest(os.path.join(self.ws, "dashboards")), page)

    def test_no_room_to_copy_the_backup_back(self):
        before, real = digest(os.path.join(self.ws, "findata")), shutil.copytree

        def full(src, dst, *a, **k):
            if os.path.basename(dst).endswith(".ready"):
                raise OSError(28, "No space left on device")
            return real(src, dst, *a, **k)
        with mock.patch.object(convert.shutil, "copytree", full):
            res = convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertEqual(res["step"], "migrate")
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)

    def test_two_attempts_in_one_second_have_a_backup_each(self):
        ws, now = old_workspace(), datetime.datetime(2026, 12, 31, 9, 0, 0)
        self.addCleanup(shutil.rmtree, ws, ignore_errors=True)
        before = digest(os.path.join(ws, "findata"))
        with mock.patch.object(convert.migrate, "main", breaks_and_fails(lambda w: None)):
            first = convert.run(ws, now=now, say=lambda *_: None)
        again = convert.run(ws, now=now, say=lambda *_: None)
        self.assertEqual((first["ok"], again["ok"]), (False, True), again["lines"])
        self.assertNotEqual(first["backup"], again["backup"])
        for r in (first, again):
            self.assertEqual(digest(os.path.join(r["backup"], "findata")), before)

    def test_no_room_for_the_backup_converts_nothing(self):
        before = digest(os.path.join(self.ws, "findata"))
        with mock.patch.object(convert.shutil, "copytree", side_effect=OSError(28, "No space left on device")):
            res = convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertEqual((res["ok"], res["step"], res["backup"]), (False, "backup", None))
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)

    def test_a_restore_that_cannot_finish_is_finished_at_the_next_launch(self):
        before = digest(os.path.join(self.ws, "findata"))
        with mock.patch.object(convert.os, "rename", side_effect=PermissionError(13, "Permission denied")):
            with self.assertRaisesRegex(OSError, "whole backup is in"):
                convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertTrue(convert.finish_restore(self.ws))
        self.assertEqual(digest(os.path.join(self.ws, "findata")), before)
        self.assertFalse(convert.finish_restore(self.ws))

    def test_not_tried_again_by_the_same_version(self):
        convert.run(self.ws, version="1.3.0", say=lambda *_: None)
        self.assertFalse(convert.needed(self.ws, "1.3.0"))
        self.assertTrue(convert.needed(self.ws, "1.3.1"))


if __name__ == "__main__":
    unittest.main()
