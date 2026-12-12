#!/usr/bin/env python3
"""selfupdate.py — the packaged Mac app updating itself (2026-11-28).

Only when the user has said yes to automatic updates (updates.py: asked once, off by default),
and only for the packaged app installed in an Applications folder it may write to. Two halves:

  stage    after the day's check finds a newer version: download that release's disk image for
           this Mac's chip from GitHub (FIRE-Toad-<v>.dmg, or FIRE-Toad-<v>-Intel.dmg), mount it
           read-only, and check the app inside before keeping it:
             - codesign --verify --deep --strict    the signature is whole
             - its Team ID is the running app's     signed by the same developer, not just anyone
             - spctl --assess --type execute        Gatekeeper accepts it: notarised by Apple
             - its version is the one asked for
           A copy that passes waits in the app's support folder (outside every workspace);
           anything that fails is deleted and logged, and the panel offers the website instead.
  install  at the next launch, before anything else: the waiting copy is checked again
           (signature and Team ID), copied next to the running app, swapped in by two renames,
           and opened; this copy quits. A swap that fails puts the old app back.

The new version then converts the folder's data if its shape changed (convert.py) and says once
on the panel which version it was updated to. Nothing here reads or sends anyone's data; the
download is logged in .firetoad/log/updates.jsonl like the check.
"""
import json
import os
import platform
import plistlib
import re
import shutil
import subprocess
import tempfile
import urllib.request

APP_NAME = "FIRE Toad"
REPO = "lydiablllue/firetoad"
TIMEOUT = 60


def vtuple(v):
    m = re.match(r"^v?(\d+(?:\.\d+)*)$", str(v or "").strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def asset_name(version, machine=None):
    """The disk image for this Mac: the Intel build for an x86_64 app, else Apple silicon's."""
    machine = machine or platform.machine()
    return f"FIRE-Toad-{version}{'-Intel' if machine == 'x86_64' else ''}.dmg"


def asset_url(version, machine=None):
    return f"https://github.com/{REPO}/releases/download/v{version}/{asset_name(version, machine)}"


# ---------------------------------------------------------------- checking an app
def team_id(app, run=subprocess.run):
    r = run(["codesign", "-dv", "--verbose=2", app], capture_output=True, encoding="utf-8", errors="replace")
    m = re.search(r"^TeamIdentifier=(\S+)", (r.stdout or "") + (r.stderr or ""), re.M)
    tid = m.group(1) if m else None
    return None if tid in (None, "not", "not set") else tid


def bundle_version(app):
    try:
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as fh:
            return str(plistlib.load(fh).get("CFBundleShortVersionString") or "")
    except (OSError, ValueError, plistlib.InvalidFileException):
        return ""


def verify(app, want_team, want_version=None, notarised=True, run=subprocess.run):
    """None when `app` is whole, signed by `want_team`, (accepted by Gatekeeper,) and the
    version asked for; else the reason, in a few words."""
    if not want_team:
        return "the running app has no Team ID to compare with"
    if not os.path.isdir(app):
        return "no app in the download"
    if run(["codesign", "--verify", "--deep", "--strict", app], capture_output=True).returncode:
        return "the signature is not whole"
    if team_id(app, run) != want_team:
        return "signed by someone else"
    if notarised and run(["spctl", "--assess", "--type", "execute", app], capture_output=True).returncode:
        return "Gatekeeper does not accept it"
    if want_version and bundle_version(app) != want_version:
        return f"it is version {bundle_version(app) or '?'}, not {want_version}"
    return None


# ---------------------------------------------------------------- stage
def staged(dirpath):
    """{"version", "app"} of the copy waiting to be installed, or None."""
    try:
        rec = json.load(open(os.path.join(dirpath, "staged.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    app = os.path.join(dirpath, "staged", APP_NAME + ".app")
    return {"version": rec.get("version"), "app": app} if os.path.isdir(app) else None


def clear(dirpath):
    shutil.rmtree(os.path.join(dirpath, "staged"), ignore_errors=True)
    try:
        os.remove(os.path.join(dirpath, "staged.json"))
    except OSError:
        pass


def stage(version, running_app, dirpath, agent, opener=None, run=subprocess.run, machine=None):
    """Download, mount, check and keep the app of `version`. Returns (ok, reason)."""
    opener = opener or urllib.request.urlopen
    have = staged(dirpath)
    if have and have["version"] == version:
        return True, "already waiting"
    clear(dirpath)
    os.makedirs(dirpath, exist_ok=True)
    dmg = os.path.join(dirpath, asset_name(version, machine))
    part = dmg + ".part"
    mnt = tempfile.mkdtemp(prefix="firetoad-update-")
    mounted = False
    try:
        req = urllib.request.Request(asset_url(version, machine), headers={"User-Agent": agent})
        with opener(req, timeout=TIMEOUT) as r, open(part, "wb") as fh:
            shutil.copyfileobj(r, fh, 1 << 20)
        os.replace(part, dmg)
        r = run(["hdiutil", "attach", "-nobrowse", "-readonly", "-noautoopen", "-mountpoint", mnt, dmg], capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode:
            return False, "the disk image did not open"
        mounted = True
        src = os.path.join(mnt, APP_NAME + ".app")
        why = verify(src, team_id(running_app, run), version, run=run)
        if why:
            return False, why
        tmp = os.path.join(dirpath, "staged.tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        if run(["ditto", src, os.path.join(tmp, APP_NAME + ".app")], capture_output=True).returncode:
            shutil.rmtree(tmp, ignore_errors=True)
            return False, "the app could not be copied"
        os.replace(tmp, os.path.join(dirpath, "staged"))
        with open(os.path.join(dirpath, "staged.json"), "w", encoding="utf-8") as fh:
            json.dump({"version": version}, fh)
        return True, "waiting for the next launch"
    except Exception as e:  # noqa: BLE001  the network, the disk: tried again with the next check
        return False, f"{type(e).__name__}: {e}"
    finally:
        if mounted:
            run(["hdiutil", "detach", "-quiet", mnt], capture_output=True)
        shutil.rmtree(mnt, ignore_errors=True)
        for p in (part, dmg):
            try:
                os.remove(p)
            except OSError:
                pass


# ---------------------------------------------------------------- install
def install(running_app, dirpath, current_version, run=subprocess.run):
    """At launch: swap the waiting copy in for `running_app` when it is newer and still checks
    out. Returns (installed version or None, reason)."""
    w = staged(dirpath)
    if not w:
        return None, "nothing waiting"
    if not (vtuple(w["version"]) > vtuple(current_version)):
        clear(dirpath)
        return None, "the waiting copy is not newer"
    if not os.access(os.path.dirname(running_app), os.W_OK):
        return None, "the Applications folder cannot be written"
    why = verify(w["app"], team_id(running_app, run), w["version"], notarised=False, run=run)
    if why:
        clear(dirpath)
        return None, why
    new = running_app + ".installing"
    old = running_app + ".old"
    shutil.rmtree(new, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    if run(["ditto", w["app"], new], capture_output=True).returncode:
        shutil.rmtree(new, ignore_errors=True)
        return None, "the new app could not be copied into place"
    try:
        os.rename(running_app, old)
        try:
            os.rename(new, running_app)
        except OSError:
            os.rename(old, running_app)       # the old app back, as it was
            raise
    except OSError as e:
        shutil.rmtree(new, ignore_errors=True)
        return None, f"the swap failed ({e}); the old app is in place"
    shutil.rmtree(old, ignore_errors=True)
    clear(dirpath)
    return w["version"], "installed"
