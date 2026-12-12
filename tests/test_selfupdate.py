"""selfupdate.py — the packaged app updating itself, with codesign, spctl, hdiutil, ditto and the
network stood in for: the right disk image for the chip; a copy that is not whole, not ours, not
notarised or not the version asked for is never kept; the swap puts the new app in place and the
old one back when it cannot; a waiting copy that is not newer is thrown away.

The same checks were run on the real 1.1.0 and 1.2.0 releases on 2026-11-28 (both passed; a
wrong version, another Team ID and a file added inside were refused, and 1.1.0 was swapped for
1.2.0) — that needs the network and a Mac, so it is not a unit test.
"""
import io, json, os, plistlib, shutil, subprocess, sys, tempfile, unittest

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import selfupdate as su

TEAM = "95AY44HTDY"


def make_app(path, version, team=TEAM, whole=True, notarised=True):
    os.makedirs(os.path.join(path, "Contents"), exist_ok=True)
    with open(os.path.join(path, "Contents", "Info.plist"), "wb") as fh:
        plistlib.dump({"CFBundleShortVersionString": version}, fh)
    with open(os.path.join(path, "Contents", "fake.json"), "w", encoding="utf-8") as fh:
        json.dump({"team": team, "whole": whole, "notarised": notarised}, fh)


class Sys:
    """codesign / spctl / hdiutil / ditto, answering from each fake app's fake.json."""
    def __init__(self, image_app=None):
        self.image_app, self.calls = image_app, []

    def __call__(self, cmd, capture_output=True, encoding=None, errors=None, check=False):
        self.calls.append(cmd)
        text = encoding is not None     # read as text, as subprocess.run does when an encoding is named
        out = lambda rc, s="": subprocess.CompletedProcess(cmd, rc, s if text else s.encode(), s if text else s.encode())
        meta = lambda app: json.load(open(os.path.join(app, "Contents", "fake.json"), encoding="utf-8"))
        if cmd[0] == "codesign" and cmd[1] == "-dv":
            return out(0, f"Identifier=x\nTeamIdentifier={meta(cmd[-1])['team']}\n")
        if cmd[0] == "codesign":
            return out(0 if meta(cmd[-1])["whole"] else 1)
        if cmd[0] == "spctl":
            return out(0 if meta(cmd[-1])["notarised"] else 3)
        if cmd[:2] == ["hdiutil", "attach"]:
            mnt = cmd[cmd.index("-mountpoint") + 1]
            shutil.copytree(self.image_app, os.path.join(mnt, "FIRE Toad.app"))
            return out(0)
        if cmd[:2] == ["hdiutil", "detach"]:
            return out(0)
        if cmd[0] == "ditto":
            shutil.copytree(cmd[1], cmd[2])
            return out(0)
        raise AssertionError(cmd)


def net(req, timeout=None):
    return io.BytesIO(b"not really a disk image")


class Names(unittest.TestCase):
    def test_the_image_for_the_chip(self):
        self.assertEqual(su.asset_name("1.3.0", "arm64"), "FIRE-Toad-1.3.0.dmg")
        self.assertEqual(su.asset_name("1.3.0", "x86_64"), "FIRE-Toad-1.3.0-Intel.dmg")
        self.assertTrue(su.asset_url("1.3.0", "arm64").endswith("/releases/download/v1.3.0/FIRE-Toad-1.3.0.dmg"))


class Stage(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ft_su_")
        self.running = os.path.join(self.d, "Applications", "FIRE Toad.app")
        make_app(self.running, "1.2.0")
        self.box = os.path.join(self.d, "updates")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def image(self, **kw):
        p = os.path.join(self.d, "image", "FIRE Toad.app")
        shutil.rmtree(os.path.dirname(p), ignore_errors=True)
        make_app(p, kw.pop("version", "1.3.0"), **kw)
        return Sys(p)

    def test_a_good_copy_waits(self):
        ok, why = su.stage("1.3.0", self.running, self.box, "FIRE-Toad/1.2.0 (Macintosh)", opener=net, run=self.image(), machine="arm64")
        self.assertTrue(ok, why)
        self.assertEqual(su.staged(self.box)["version"], "1.3.0")
        self.assertEqual([f for f in os.listdir(self.box) if f.endswith((".dmg", ".part"))], [])   # the image is not kept

    def test_refused(self):
        for kw, word in (({"whole": False}, "not whole"), ({"team": "SOMEONEELS"}, "someone else"),
                         ({"notarised": False}, "Gatekeeper"), ({"version": "1.2.9"}, "not 1.3.0")):
            with self.subTest(kw=kw):
                ok, why = su.stage("1.3.0", self.running, self.box, "ua", opener=net, run=self.image(**kw), machine="arm64")
                self.assertFalse(ok)
                self.assertIn(word, why)
                self.assertIsNone(su.staged(self.box))

    def test_a_network_failure_keeps_nothing(self):
        def down(req, timeout=None):
            raise OSError("offline")
        ok, why = su.stage("1.3.0", self.running, self.box, "ua", opener=down, run=self.image(), machine="arm64")
        self.assertFalse(ok)
        self.assertIsNone(su.staged(self.box))


class Install(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ft_su_")
        self.running = os.path.join(self.d, "Applications", "FIRE Toad.app")
        make_app(self.running, "1.2.0")
        self.box = os.path.join(self.d, "updates")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def wait(self, version, **kw):
        make_app(os.path.join(self.box, "staged", "FIRE Toad.app"), version, **kw)
        with open(os.path.join(self.box, "staged.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": version}, fh)

    def test_swaps_in_the_new_app(self):
        self.wait("1.3.0")
        v, why = su.install(self.running, self.box, "1.2.0", run=Sys())
        self.assertEqual(v, "1.3.0", why)
        self.assertEqual(su.bundle_version(self.running), "1.3.0")
        self.assertEqual(os.listdir(os.path.dirname(self.running)), ["FIRE Toad.app"])   # no .old, no .installing left
        self.assertIsNone(su.staged(self.box))

    def test_not_newer_is_thrown_away(self):
        self.wait("1.2.0")
        v, _ = su.install(self.running, self.box, "1.2.0", run=Sys())
        self.assertIsNone(v)
        self.assertIsNone(su.staged(self.box))
        self.assertEqual(su.bundle_version(self.running), "1.2.0")

    def test_a_copy_changed_while_waiting_is_refused(self):
        self.wait("1.3.0", whole=False)
        v, why = su.install(self.running, self.box, "1.2.0", run=Sys())
        self.assertIsNone(v)
        self.assertIn("not whole", why)
        self.assertEqual(su.bundle_version(self.running), "1.2.0")

    def test_nothing_waiting(self):
        self.assertEqual(su.install(self.running, self.box, "1.2.0", run=Sys()), (None, "nothing waiting"))


class Status(unittest.TestCase):
    def test_staged_is_said_and_logged(self):
        import updates
        ws = tempfile.mkdtemp(prefix="ft_su_ws_")
        try:
            s = updates.settings(ws); s["latest"] = "1.3.0"; updates._save(ws, s)
            self.assertFalse(updates.status(ws, "1.2.0")["staged"])
            updates.staged_result(ws, "1.3.0", True)
            st = updates.status(ws, "1.2.0")
            self.assertTrue(st["staged"])
            self.assertEqual(st["history"][0]["what"], "download")
            updates.staged_result(ws, "1.3.0", False, "signed by someone else")
            self.assertFalse(updates.status(ws, "1.2.0")["staged"])
        finally:
            shutil.rmtree(ws, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
