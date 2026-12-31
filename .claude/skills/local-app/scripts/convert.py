#!/usr/bin/env python3
"""convert.py — a folder whose data is an older shape, brought up to this app's by the app itself.

Someone who only uses the app cannot run
`python3 tools/migrate.py`, so when a release changes the data's shape (rebuild.py SCHEMA) the
panel used to say "has to be converted first" with nothing to press. Like the tool's own copy
(app.py refresh_tool), the conversion is the app's job, not a question the user can judge — but
it changes data, so it is done the safe way:

  1  back up   findata/ and dashboards/, whole, and the files a step may rename or rewrite
               outside them (OWNER.md, which becomes USER.md, and .firetoad/identified.json), to
               .firetoad/backup/schema<N>-<when>/
  2  convert   tools/migrate.py from this app's own tool: every step from the folder's schema to
               the app's, stopping at the first that fails
  3  refresh   the folder's copy of the tool (sync.py, when the app's copy is elsewhere: the copy
               is the chat's), then rebuild the page with the app's own rebuild.py
  4  check     the money checks (check_data.check_money): if the money added up before, it has to
               add up after

Every step runs in this process and from the app's own tool (layout.tool_dir), never the folder's
copy and never a second Python (2026-12-12): the packaged app has none to start, the native one
may not run code it finds in a user's folder.
  5  restore   any step that fails puts all of it back as it was, byte for byte, each folder
               swapped in whole; the bug flag says so with an error code. This version of the app
               does not try the same conversion again by itself: *Try again* beside the flag's
               line does (server.do_convert), and a new version does. Until it succeeds the app
               writes nothing into the folder (server.refuse)

One writer at a time: the workspace lock (jlock.py) is held throughout, so an import from the
chat cannot run in the middle.

    python3 .claude/skills/local-app/scripts/convert.py <workspace>
"""
import contextlib
import datetime
import io
import json
import os
import shutil
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard", "scripts"))
sys.path.insert(0, os.path.join(SKILLS, "workspace-checks", "scripts"))
import afterwrite  # noqa: E402  the app's own rebuild
import jlock  # noqa: E402
import layout  # noqa: E402
sys.path.insert(0, os.path.join(layout.tool_dir(), "tools"))
import migrate  # noqa: E402  every step from one schema to the next

KEPT = ("findata", "dashboards")
# Single files a step may rename or rewrite outside those folders, relative to the workspace.
# Restored as they were: one that did not exist before is removed again.
KEPT_FILES = ("OWNER.md", "USER.md", os.path.join(layout.STATE, "identified.json"))


def schema_of_tool():
    """The schema this app's own tool builds."""
    return migrate.tool_schema()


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
    layout.replace(tmp, p)


def _call(fn, lines):
    """fn() in this process, what it prints added to `lines`; its exit code."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = fn()
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        lines.extend(out.getvalue().splitlines())
    return rc or 0


def money_ok(ws):
    """The money checks (check_data --money) on the folder: True when the money adds up, False
    when it does not, None when this tool's checks cannot read the folder's shape — an older one,
    before the conversion. Until 2026-12-12 the folder's own older checks were run for that; the
    app runs no code from the folder, so an unreadable before is unknown, and then the money has
    to add up after, as it always had to for a folder with no copy of the tool."""
    import check_data
    try:
        return check_data.check_money(ws)[0] == 0
    except Exception:  # noqa: BLE001  an older shape this tool's checks do not read
        return None


def _rebuild(ws, lines):
    ok, out = afterwrite.rebuild(ws)
    lines.extend(out)
    return 0 if ok else 1


def _backup(ws, bdir):
    for d in KEPT:
        if os.path.isdir(os.path.join(ws, d)):
            shutil.copytree(os.path.join(ws, d), os.path.join(bdir, d))
        else:
            open(os.path.join(bdir, d + ".absent"), "w", encoding="utf-8").close()       # there was none: _restore takes away a new one
    for f in KEPT_FILES:
        if os.path.isfile(os.path.join(ws, f)):
            os.makedirs(os.path.dirname(os.path.join(bdir, "files", f)), exist_ok=True)
            shutil.copy2(os.path.join(ws, f), os.path.join(bdir, "files", f))


def _backup_dir(ws, have, now):
    """The name of a folder of this conversion's own. It says when to the second, and *Try
    again* can follow a failure within one: the second attempt then failed on the folder already
    there, and took the first one's backup away with it (2026-12-31)."""
    base = os.path.join(layout.state_dir(ws), "backup", f"schema{have}-{now:%Y%m%d-%H%M%S}")
    bdir, n = base, 2
    while os.path.exists(bdir):
        bdir, n = f"{base}-{n}", n + 1
    return bdir


def _discard(d):
    """Take a folder away, a read-only one in it included. What will not go is left where it is:
    it is never the data in use, and it must not stop what is being put back."""
    def again(fn, p, _):
        try:
            os.chmod(os.path.dirname(p), stat.S_IRWXU)
            os.chmod(p, stat.S_IRWXU)
            fn(p)
        except OSError:
            pass
    if os.path.isdir(d):
        shutil.rmtree(d, onerror=again)


def _restore(ws, bdir):
    """Everything as the backup has it. A folder is made ready beside the one in use and the two
    change places by name, so `findata/` is whole at every moment: deleted first and copied after,
    a copy that stopped left it half empty (issue 296). With no room for a copy, the backup itself
    takes its place."""
    for d in KEPT:
        src, dst = os.path.join(bdir, d), os.path.join(ws, d)
        if not os.path.isdir(src) and not os.path.exists(src + ".absent"):
            continue                  # the backup itself took its place already, in a restore that stopped later
        ready, old = os.path.join(ws, f".{d}.ready"), os.path.join(ws, f".{d}.old")
        _discard(ready)
        _discard(old)
        if os.path.isdir(src):
            try:
                shutil.copytree(src, ready)
            except OSError:
                _discard(ready)
                ready = src
        if os.path.isdir(dst):
            os.rename(dst, old)
        if os.path.isdir(ready):
            try:
                os.rename(ready, dst)
            except OSError:
                if os.path.isdir(old):
                    os.rename(old, dst)
                raise
        _discard(old)
    for f in KEPT_FILES:
        src, dst = os.path.join(bdir, "files", f), os.path.join(ws, f)
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        elif os.path.isfile(dst):
            os.remove(dst)


def finish_restore(ws):
    """A restore an earlier launch could not finish, done now from its backup. True when it was."""
    r = _remembered(ws)
    if r.get("step") != "restore" or not os.path.isdir(r.get("backup") or ""):
        return False
    _restore(ws, r["backup"])
    r["step"] = "restored"
    _remember(ws, r)
    return True


def last(ws):
    """The last conversion's record when it failed (for the panel to say again), else None."""
    r = _remembered(ws)
    return r if r.get("ok") is False else None


def remember_code(ws, code):
    r = _remembered(ws)
    r["code"] = code
    _remember(ws, r)


def needed(ws, version=None):
    """Whether the app should convert this folder now: the data is older than the app builds,
    and this version of the app has not already tried the same step and failed."""
    have, want = schema_of_workspace(ws), schema_of_tool()
    if not (have and want and have < want):
        return False
    r = _remembered(ws)
    return not (r.get("ok") is False and r.get("from") == have and r.get("to") == want and r.get("app") == version)


def run(ws, version=None, refresh=None, now=None, say=print):
    """Convert `ws` to the schema this app's tool builds. `refresh` brings the folder's copy of
    the tool up to the app's (app.py refresh_tool) when the two differ. Returns {"ok", "from",
    "to", "backup", "step", "lines"}; None when there is nothing to do."""
    ws = os.path.abspath(ws)
    have, want = schema_of_workspace(ws), schema_of_tool()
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
        bdir = _backup_dir(ws, have, now)
        try:
            os.makedirs(bdir)
            _backup(ws, bdir)
        except OSError as e:          # a full disk: nothing in the folder was touched yet
            _discard(bdir)
            res["step"] = "backup"
            lines.append(f"  ✗ no backup could be made, so nothing was converted: {type(e).__name__}: {e}")
            say(lines[-1])
            return res
        res["backup"] = bdir
        say(f"  backed up findata/, dashboards/ and the notes file to {bdir}")
        before = money_ok(ws)
        steps = [("migrate", lambda: _call(lambda: migrate.main(["migrate.py", ws]), lines))]
        def do_refresh():
            rc, out = refresh()
            lines.extend((out or "").splitlines())
            return rc
        if refresh:
            steps.append(("refresh", do_refresh))
        steps.append(("rebuild", lambda: _rebuild(ws, lines)))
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
            if before is not False and money_ok(ws) is not True:
                res["step"] = "money"
                lines.append("  ✗ the money added up before the conversion and not after")
            elif schema_of_workspace(ws) != want:
                res["step"] = "schema"
                lines.append(f"  ✗ the folder is schema {schema_of_workspace(ws)} after the conversion, not {want}")
            else:
                res["ok"] = True
        if not res["ok"]:
            failed, res["step"] = res["step"], "restore"
            try:
                _restore(ws, bdir)
            except OSError as e:      # the app stops here and says so; the next launch finishes it
                raise OSError(f"the folder could not be put back as it was ({e}); its whole backup is in {bdir}") from e
            res["step"] = failed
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
    res = run(os.path.abspath(argv[0]))
    if res is None:
        print("nothing to convert")
        return 0
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
