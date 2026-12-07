#!/usr/bin/env python3
"""convert.py — a folder whose data is an older shape, brought up to this app's by the app itself.

The maintainer, 2026-11-28 ("照这样做"): someone who only uses the app cannot run
`python3 tools/migrate.py`, so when a release changes the data's shape (rebuild.py SCHEMA) the
panel used to say "has to be converted first" with nothing to press. Like the tool's own copy
(app.py refresh_tool), the conversion is the app's job, not a question the user can judge — but
it changes data, so it is done the safe way:

  1  back up   findata/ and dashboards/, whole, and the files a step may rename or rewrite
               outside them (OWNER.md, which becomes USER.md, and .firetoad/identified.json), to
               .firetoad/backup/schema<N>-<when>/
  2  convert   tools/migrate.py from this app's copy: every step from the folder's schema to the
               app's, stopping at the first that fails
  3  refresh   the folder's copy of the tool (sync.py, when the app's copy is elsewhere), then
               rebuild the page
  4  check     check_data.py --money: if the money added up before, it has to add up after
  5  restore   any step that fails puts all of it back as it was, byte for byte; the
               panel says so with an error code, and the same conversion is not tried again by
               this version of the app (a new version tries again)

One writer at a time: the workspace lock (jlock.py) is held throughout, so an import from the
chat cannot run in the middle.

    python3 .claude/skills/local-app/scripts/convert.py <workspace>
"""
import datetime
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard", "scripts"))
import jlock  # noqa: E402
import layout  # noqa: E402

KEPT = ("findata", "dashboards")
# Single files a step may rename or rewrite outside those folders, relative to the workspace.
# Restored as they were: one that did not exist before is removed again.
KEPT_FILES = ("OWNER.md", "USER.md", os.path.join(layout.STATE, "identified.json"))


def schema_of_tool(tool):
    import re
    try:
        rb = open(os.path.join(tool, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py"), encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r"^SCHEMA = (\d+)", rb, re.M)
    return int(m.group(1)) if m else None


def schema_of_workspace(ws):
    for p in (os.path.join(ws, "findata", "register", "profile.json"), os.path.join(ws, "findata", "profile.json")):
        if os.path.exists(p):
            try:
                return int(json.load(open(p, encoding="utf-8")).get("schema", 2))
            except (OSError, ValueError, TypeError):
                return None
    return None


def _settings_path(ws):
    return os.path.join(layout.state_dir(ws), "settings.json")


def _remembered(ws):
    try:
        return json.load(open(_settings_path(ws), encoding="utf-8")).get("convert") or {}
    except (OSError, ValueError):
        return {}


def _remember(ws, rec):
    p = _settings_path(ws)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    try:
        a = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        a = {}
    a["convert"] = rec
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(a, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, p)


def _run(cmd, lines):
    r = subprocess.run(cmd, capture_output=True, text=True)
    lines.extend((r.stdout + r.stderr).splitlines())
    return r.returncode


def money_ok(ws, python=sys.executable):
    """check_data.py --money from the folder's own copy: True when the money adds up."""
    chk = os.path.join(ws, ".claude", "skills", "workspace-checks", "scripts", "check_data.py")
    if not os.path.exists(chk):
        return None
    return subprocess.run([python, chk, ws, "--money"], capture_output=True, text=True).returncode == 0


def _backup(ws, bdir):
    for d in KEPT:
        if os.path.isdir(os.path.join(ws, d)):
            shutil.copytree(os.path.join(ws, d), os.path.join(bdir, d))
    for f in KEPT_FILES:
        if os.path.isfile(os.path.join(ws, f)):
            os.makedirs(os.path.dirname(os.path.join(bdir, "files", f)), exist_ok=True)
            shutil.copy2(os.path.join(ws, f), os.path.join(bdir, "files", f))


def _restore(ws, bdir):
    for d in KEPT:
        src, dst = os.path.join(bdir, d), os.path.join(ws, d)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        if os.path.isdir(src):
            shutil.copytree(src, dst)
    for f in KEPT_FILES:
        src, dst = os.path.join(bdir, "files", f), os.path.join(ws, f)
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        elif os.path.isfile(dst):
            os.remove(dst)


def last(ws):
    """The last conversion's record when it failed (for the panel to say again), else None."""
    r = _remembered(ws)
    return r if r.get("ok") is False else None


def remember_code(ws, code):
    r = _remembered(ws)
    r["code"] = code
    _remember(ws, r)


def needed(ws, tool, version=None):
    """Whether the app should convert this folder now: the data is older than the app builds,
    and this version of the app has not already tried the same step and failed."""
    have, want = schema_of_workspace(ws), schema_of_tool(tool)
    if not (have and want and have < want):
        return False
    r = _remembered(ws)
    return not (r.get("ok") is False and r.get("from") == have and r.get("to") == want and r.get("app") == version)


def run(ws, tool, version=None, python=sys.executable, refresh=None, now=None, say=print):
    """Convert `ws` to the schema `tool` builds. `refresh` brings the folder's copy of the tool up
    to the app's (app.py refresh_tool) when the two differ; without it the folder's own
    rebuild.py is run. Returns {"ok", "from", "to", "backup", "step", "lines"}; None when there
    is nothing to do."""
    ws, tool = os.path.abspath(ws), os.path.abspath(tool)
    have, want = schema_of_workspace(ws), schema_of_tool(tool)
    if not (have and want and have < want):
        return None
    now = now or datetime.datetime.now()
    res = {"ok": False, "from": have, "to": want, "app": version, "at": now.isoformat(timespec="seconds"),
           "backup": None, "step": None, "lines": []}
    other = jlock.acquire(ws, "convert")
    if other:
        res.update(step="busy", lines=[f"  ✗ {other} is running; the folder was not converted"])
        return res
    lines = res["lines"]
    try:
        bdir = os.path.join(layout.state_dir(ws), "backup", f"schema{have}-{now:%Y%m%d-%H%M%S}")
        os.makedirs(bdir, exist_ok=True)
        _backup(ws, bdir)
        res["backup"] = bdir
        say(f"  backed up findata/, dashboards/ and the notes file to {bdir}")
        before = money_ok(ws, python)
        steps = [("migrate", lambda: _run([python, os.path.join(tool, "tools", "migrate.py"), ws], lines))]
        def do_refresh():
            rc, out = refresh()
            lines.extend((out or "").splitlines())
            return rc
        if refresh:
            steps.append(("refresh", do_refresh))
        steps.append(("rebuild", lambda: _run([python, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py"),
                                               ws, "--write"], lines)))
        for name, fn in steps:
            try:
                rc = fn()
            except Exception as e:  # noqa: BLE001  any failure is a restore, never a half-converted folder
                lines.append(f"  ✗ {type(e).__name__}: {e}")
                rc = 1
            if rc:
                res["step"] = name
                lines.append(f"  ✗ the step {name} failed (exit {rc})")
                break
        else:
            if before is not False and money_ok(ws, python) is False:
                res["step"] = "money"
                lines.append("  ✗ the money added up before the conversion and not after")
            elif schema_of_workspace(ws) != want:
                res["step"] = "schema"
                lines.append(f"  ✗ the folder is schema {schema_of_workspace(ws)} after the conversion, not {want}")
            else:
                res["ok"] = True
        if not res["ok"]:
            _restore(ws, bdir)
            say(f"  ✗ conversion failed at {res['step']}; findata/, dashboards/ and the notes file put back as they were")
        else:
            say(f"  ✓ converted from schema {have} to {want}")
    finally:
        jlock.release(ws)
        _remember(ws, {k: v for k, v in res.items() if k != "lines"})
    return res


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    ws = os.path.abspath(argv[0])
    tool = os.path.dirname(os.path.dirname(os.path.dirname(SKILLS)))
    res = run(ws, tool)
    if res is None:
        print("nothing to convert")
        return 0
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
