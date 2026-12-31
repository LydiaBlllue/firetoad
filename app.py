#!/usr/bin/env python3
"""app.py — FIRE Toad without Claude: the dashboard and the monthly panel in your browser, or
in the packaged Mac app's own window.

    python3 app.py                # this folder's workspace, a free port, the browser opened
    python3 app.py ~/FireToad     # another workspace
    python3 app.py --choose       # ask for the folder again (it is remembered between launches)
    python3 app.py --no-browser   # print the address instead of opening it

It starts a small server on 127.0.0.1 that only this computer can reach, with a fresh address
each launch, opens your browser — on the monthly panel when something is left to do, on the
dashboard when nothing is — and exits by itself five minutes after the last tab is closed.
The packaged Mac app shows the same pages in one window of its own instead (appwindow.py,
2026-12-06): opening the app again brings that window forward, and closing it quits.
Everything it does — the import, the answers, the rebuild — is the same code the Claude Code
skills run; this is only the second door to it
(.claude/skills/local-app/scripts/server.py has the routes).

Packaged (build/build.py makes a double-clickable app with Python inside), the same file is the
app's entry: the first launch asks where your FIRE Toad folder is — or makes one — and remembers
it in the system's application-support folder, never in the workspace. On every launch it
compares the folder's copy of the tool with its own and, when they differ, brings the copy up to
its own version by itself — that never touches data — so a folder used through both doors runs
one version; a folder whose data is newer than the app is shown and not written to.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = bool(getattr(sys, "frozen", False))
# where the tool's own copy lives: beside this file, or inside the packaged app
TOOL = getattr(sys, "_MEIPASS", HERE) if FROZEN else HERE
APP_NAME = "FIRE Toad"


for d in ("update-dashboard", "local-app", "fetch-statements"):
    sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", d, "scripts"))
sys.path.insert(0, os.path.join(TOOL, "tools"))


# ---------------------------------------------------------------- remembered settings
def support_dir():
    """The system's application-support folder for this app — outside every workspace."""
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    elif sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, APP_NAME)


LEGACY_NAMES = ("Jade Toad",)   # what the app was called before; its settings come along (2026-11-12)


def settings_path():
    """settings.json in this app's folder. The first launch under a new name finds the old
    folder's settings and copies them over (the old ones stay), so the folder the user chose
    is still the one that opens."""
    p = os.path.join(support_dir(), "settings.json")
    if not os.path.exists(p):
        for old in LEGACY_NAMES:
            q = os.path.join(os.path.dirname(support_dir()), old, "settings.json")
            if os.path.exists(q):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                shutil.copyfile(q, p)
                break
    return p


def load_settings():
    try:
        return json.load(open(settings_path(), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(s):
    os.makedirs(support_dir(), exist_ok=True)
    import layout
    # a name of its own for each writer: two launches in one second shared "settings.json.tmp",
    # and the second found it already moved and died at start (issue 126)
    fd, tmp = tempfile.mkstemp(prefix="settings.", suffix=".tmp", dir=support_dir())
    with open(fd, "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=2)
    layout.replace(tmp, settings_path())


def remember(ws):
    s = load_settings()
    s["workspace"] = ws
    recent = [ws] + [r for r in s.get("recent", []) if r != ws]
    s["recent"] = recent[:5]
    save_settings(s)


# ---------------------------------------------------------------- the folder
def is_workspace(p):
    return bool(p) and os.path.isdir(os.path.join(p, "findata")) and os.path.isdir(os.path.join(p, "dashboards"))


def ask_folder(prompt):
    """A folder dialog with the system's own means: AppleScript on macOS, PowerShell on Windows,
    a typed path elsewhere. Fixed scripts; the prompt is the only text and it is this file's."""
    if sys.platform == "darwin":
        r = subprocess.run(["osascript", "-e", f'POSIX path of (choose folder with prompt "{prompt}")'],
                           capture_output=True, encoding="utf-8", errors="replace")
        return (r.stdout.strip().rstrip("/") or None) if r.returncode == 0 else None
    if sys.platform.startswith("win"):
        ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "   # the folder's name back as it is, any language
              "Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.FolderBrowserDialog; "
              f"$d.Description = '{prompt}'; if ($d.ShowDialog() -eq 'OK') {{ $d.SelectedPath }}")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, encoding="utf-8", errors="replace")
        return (r.stdout.strip() or None) if r.returncode == 0 else None
    try:
        return input(prompt + " ").strip() or None
    except EOFError:
        return None


def ask_choice(text, buttons):
    """One question with two or three buttons; the button's text comes back. macOS and Windows
    have a dialog (Windows: a task dialog, winwindow.ask); elsewhere the first button is taken,
    which is always the safe one."""
    if sys.platform == "darwin":
        text = text.replace("\\", "\\\\").replace('"', '\\"')   # a folder's name can hold a quote
        bl = ", ".join(f'"{b}"' for b in buttons)
        r = subprocess.run(["osascript", "-e", f'button returned of (display dialog "{text}" buttons {{{bl}}} '
                                               f'default button "{buttons[0]}" with title "{APP_NAME}")'],
                           capture_output=True, encoding="utf-8", errors="replace")
        return r.stdout.strip() if r.returncode == 0 else None
    if sys.platform.startswith("win"):
        import winwindow
        return winwindow.ask(text, buttons, APP_NAME)
    return buttons[0]


def new_folder(parent=None):
    """Where *Create my folder* puts the folder: Documents/FIRE Toad. A name already taken by
    something else becomes FIRE Toad 2, 3, … — never someone's own folder written into. An
    existing FIRE Toad folder or an empty one is used as it is. The user picks no folder, so
    there is no wrong one to pick (2026-11-12: a picker let a user choose Documents)."""
    parent = parent or os.path.join(os.path.expanduser("~"), "Documents")
    base = os.path.join(parent, APP_NAME)
    p, n = base, 2
    while os.path.exists(p) and not (os.path.isdir(p) and (is_workspace(p) or not os.listdir(p))):
        p, n = f"{base} {n}", n + 1
    return p


# the home folders Finder shows under another name in Chinese; on disk they keep the English one
FINDER = ("Documents", "Desktop", "Downloads")


def shown_path(path, lang, home=None):
    """A folder as the user sees it in Finder: the home folder as ~, and the home folders by the
    name Finder gives them in the user's language (strings.py finder_*: the notification said
    ~/Documents while Finder and the Chinese README say 文稿, 2026-11-29)."""
    home = home or os.path.expanduser("~")
    if path != home and not path.startswith(home + os.sep):
        return path
    rel = path[len(home):].lstrip(os.sep)
    parts = rel.split(os.sep) if rel else []
    if parts and parts[0] in FINDER:
        from strings import t
        parts[0] = t(lang, "finder_" + parts[0])
    return os.sep.join(["~"] + parts)


def tell(text):
    """A line the user sees without having to click it: a notification on macOS, stdout
    elsewhere."""
    print("  " + text, flush=True)
    if sys.platform == "darwin":
        t = text.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.run(["osascript", "-e", f'display notification "{t}" with title "{APP_NAME}"'],
                       capture_output=True)


def make_workspace(dest):
    """A new workspace in an empty (or new) folder: the tool's copy and no one's data. findata/
    holds one file, profile.json, saying which shape the data will take and that the folder is
    not set up yet (`blank`, with `demo` — the word every gate already reads as "nobody's");
    the setup writes the rest from the user's own files. The demo user stays in the app and
    on the website, never in somebody's folder (decided 2026-11-08). sync.py does the
    copying; it never touches a folder that already has findata/ data in it. A folder that
    holds other things gets a FIRE Toad folder inside it instead of an error."""
    import json
    import sync
    if os.path.isdir(dest) and os.listdir(dest) and not is_workspace(dest):
        dest = new_folder(dest)
    os.makedirs(dest, exist_ok=True)
    prof = os.path.join(dest, "findata", "register", "profile.json")
    if not os.path.exists(prof):
        os.makedirs(os.path.dirname(prof), exist_ok=True)
        os.makedirs(os.path.join(dest, "dashboards"), exist_ok=True)
        with open(prof, "w", encoding="utf-8") as f:
            json.dump({"schema": sync.tool_schema(), "demo": True, "blank": True, "home": "CAD"}, f, indent=2)
            f.write("\n")
    sync.main(["sync.py", dest])
    return dest

def find_root(p):
    import fetch
    return fetch.find_root(p)


def choose_workspace(args):
    """The folder to serve, in order: the argument, the remembered one, the folder this file is
    in (when not packaged), then a dialog — open my folder, or create it in Documents."""
    if args.root:
        ws = find_root(args.root)
        if ws:
            return ws
        if args.make:
            return make_workspace(os.path.abspath(args.root))
        raise SystemExit(f"✗ {args.root} is not a FIRE Toad workspace (no findata/ and dashboards/ in it or above it)")
    s = load_settings()
    if not args.choose:
        # `python3 app.py` inside a workspace means that workspace, whatever the packaged app
        # remembered: the two are different doors and must not swap folders under each other
        # (a copy run for a test served the remembered real folder, 2026-11-06).
        if not FROZEN:
            ws = find_root(HERE)
            if ws:
                return ws
        if is_workspace(s.get("workspace")):
            return s["workspace"]
    # the first launch's question, in the system's language (strings.py): no "Make one" — one
    # what? — and not two languages at once (2026-11-12)
    from strings import t, languages
    lang = languages.system()
    create, open_, again, quit_ = (t(lang, k) for k in ("create_folder", "open_folder", "choose_again", "quit"))
    pick = ask_choice(t(lang, "welcome"), [create, open_, quit_])
    while True:
        if pick == create:
            ws = make_workspace(new_folder())
            tell(t(lang, "your_folder", path=shown_path(ws, lang)))
            return ws
        if pick != open_:
            return None
        d = ask_folder(t(lang, "choose_prompt"))
        if not d:
            return None
        ws = find_root(d)
        if ws:
            return ws
        pick = ask_choice(t(lang, "not_a_folder", path=shown_path(d.rstrip(os.sep) or d, lang)), [again, create, quit_])
        if pick == again:
            pick = open_


# ---------------------------------------------------------------- the tool's copy
def tool_version():
    """The version the page prints (templates/dashboards/*.html `const VERSION`)."""
    try:
        t = open(os.path.join(TOOL, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
        m = re.search(r'const VERSION = "([^"]+)"', t)
        return m.group(1) if m else None
    except OSError:
        return None


def tool_state(ws):
    """How the workspace's copy of the tool compares with this app's: `same`, `differs` (this
    app can refresh it), `migrate` (the folder's data is an older shape; tools/migrate.py first)
    or `newer` (a newer shape than this app builds — the app will not write). sync.py's own
    rules, read without copying anything."""
    import sync
    have, want = sync.workspace_schema(ws), sync.tool_schema()
    changed = sync.pending(ws)     # the sync's own rules, the two seams included
    if have is not None and want is not None and have > want:
        state = "newer"
    elif have is not None and want is not None and have < want:
        state = "migrate"
    else:
        state = "differs" if changed else "same"
    return {"state": state, "changed": changed, "schema": {"workspace": have, "app": want},
            "version": tool_version(), "tool": TOOL, "frozen": FROZEN}


def refresh_tool(ws):
    """sync.py from this app's copy into the workspace, in this process; (exit code, what it
    printed). The copy is the chat's: the app itself runs only its own (layout.tool_dir)."""
    import contextlib
    import io
    import sync
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = sync.main(["sync.py", ws])
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except Exception as e:  # noqa: BLE001  the copy is the chat's: failing to update it never stops the app
        out.write(f"  ✗ {type(e).__name__}: {e}\n")
        rc = 1
    return rc or 0, out.getvalue()


def bring_up(root, slog, again=False):
    """The folder as this app needs it, and how its tool compares (tool_state): data of an older
    shape is converted, and the packaged app updates the folder's copy of the tool. At launch,
    and when the user chooses *Try again* after a conversion that failed (`again`)."""
    import applog
    import convert
    if convert.finish_restore(root):
        slog.info("the folder's backup is put back: an earlier launch could not finish it")
    tool = tool_state(root)
    converted = None
    if tool["state"] == "migrate":
        # the folder's data is an older shape than this app builds: the app converts it itself,
        # backed up first and put back if any step fails (convert.py; 2026-11-28, the maintainer)
        if again or convert.needed(root, tool_version()):
            slog.info("the folder's data is schema %s, the app's %s: converting", tool["schema"]["workspace"], tool["schema"]["app"])
            same = os.path.realpath(TOOL) == os.path.realpath(root)
            converted = convert.run(root, version=tool_version(), refresh=None if same else (lambda: refresh_tool(root)),
                                    say=lambda l: slog.info(l.strip()))
            if not converted["ok"]:
                converted["report"] = applog.report("convert", converted["at"].replace(":", "")[-6:], "STOPPED",
                                                    f"converting schema {converted['from']} to {converted['to']} stopped at {converted['step']}",
                                                    converted["lines"], tool_version())
                convert.remember_code(root, converted["report"]["code"])
            tool = tool_state(root)
        else:
            converted = convert.last(root)   # tried by this version and failed: said again, not retried
    if FROZEN and tool["state"] == "differs":
        # the packaged app brings the folder's copy of the tool up to its own version by itself:
        # it never touches data, and the user of an app has no way to judge "refresh the copy"
        # (2026-11-12: a folder made by the build before showed "differs in 6 places").
        # A newer or older data shape is still said on the page, and nothing is written.
        slog.info("the folder's copy of the tool is behind (%d places): updating it", len(tool["changed"]))
        rc, out = refresh_tool(root)
        tool = tool_state(root)
        if tool["state"] != "same":
            slog.error("%s: the folder's copy could not be updated (exit %s): %s", applog.code("update", "STOPPED"), rc, " ".join(out.split())[-300:])
    elif tool["state"] != "same":
        slog.info("the folder's copy of the tool: %s", tool["state"])
    if converted:
        # the report goes with it: a failure is a bug on every page (server.App.bug)
        tool["converted"] = {k: converted.get(k) for k in ("ok", "from", "to", "backup", "step", "at", "report")}
        tool["converted"]["code"] = (converted.get("report") or {}).get("code") or converted.get("code")
    return tool


# ---------------------------------------------------------------- installing itself
def bundle_path():
    """The .app this binary runs in, or None outside a packaged macOS app."""
    if not (FROZEN and sys.platform == "darwin"):
        return None
    app = os.path.abspath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
    return app if app.endswith(".app") else None


def install_from_disk_image(app=None, apps_dir=None, volumes="/Volumes"):
    """Double-clicked inside the disk image, the app copies itself into Applications, opens the
    copy and quits, and the copy ejects the disk image: one double-click, no drag, and no second
    double-click in Applications (2026-11-12). Nothing runs when a file is dragged, so
    the disk image asks for a double-click instead.

    macOS may run an app opened from a downloaded disk image from a random read-only place (App
    Translocation), so the original is looked for on the mounted disk by name. Applications when
    this user may write there, else ~/Applications (a Standard account). The copy's quarantine
    flag is cleared: macOS has just checked this notarised app and the user said Open, and the
    copy is the same signed bundle. Returns the copy's path, or None when there is nothing to do
    or the copy failed (the app then simply runs from where it is)."""
    app = app or bundle_path()
    if not app:
        return None
    if app.startswith(volumes.rstrip("/") + "/"):
        src = app
    elif "/AppTranslocation/" in app:
        src = os.path.join(volumes, APP_NAME, APP_NAME + ".app")
        if not os.path.isdir(src):
            return None
    else:
        return None
    if apps_dir is None:
        apps_dir = "/Applications" if os.access("/Applications", os.W_OK) else os.path.expanduser("~/Applications")
    dest = os.path.join(apps_dir, APP_NAME + ".app")
    tmp = dest + ".installing"
    try:
        os.makedirs(apps_dir, exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run(["ditto", src, tmp], check=True, capture_output=True)
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", tmp], capture_output=True)
        if os.path.exists(dest):
            shutil.rmtree(dest)                  # an older version: replaced, never two
        os.rename(tmp, dest)
    except (OSError, subprocess.CalledProcessError) as e:
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"  · not installed into {apps_dir} ({e}); running from the disk image", flush=True)
        return None
    return dest


def eject_later(vol):
    """Eject the disk image the app was installed from, once the copy in it has quit. Only a
    mounted volume under /Volumes, passed as an argument, never into a shell string."""
    if vol and vol.startswith("/Volumes/") and os.path.isdir(vol):
        subprocess.Popen(["/bin/sh", "-c", 'sleep 3; hdiutil detach -quiet "$1"', "sh", vol],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# ---------------------------------------------------------------- updating itself
def updates_dir():
    """Where a downloaded new version waits for the next launch: beside settings.json."""
    return os.path.join(support_dir(), "updates")


def can_self_update():
    """The packaged app, installed in an Applications folder it may write to."""
    app = bundle_path()
    return bool(app) and not app.startswith("/Volumes/") and "/AppTranslocation/" not in app \
        and os.access(os.path.dirname(app), os.W_OK)


def install_waiting(slog):
    """At launch, before anything else: a newer version downloaded and checked earlier
    (selfupdate.py) replaces this app, which opens it and quits. True when it did."""
    if not can_self_update():
        return False
    import selfupdate
    have = tool_version()
    v, why = selfupdate.install(bundle_path(), updates_dir(), have)
    if not v:
        if why != "nothing waiting":
            slog.warning("update not installed: %s", why)
        return False
    s = load_settings()
    s["updated"] = {"from": have, "to": v}
    save_settings(s)
    slog.info("updated itself from %s to %s; opening the new version", have, v)
    subprocess.run(["open", "-n", bundle_path()])
    return True


def stage_update(root, version):
    """After the day's check finds `version`: download it and check it (selfupdate.stage), for
    the next launch to install. Logged with the check's requests."""
    import selfupdate
    import updates
    ok, why = selfupdate.stage(version, bundle_path(), updates_dir(), updates.agent(tool_version()))
    updates.staged_result(root, version, ok, why)
    return ok


def relaunch_later(app=None, pid=None, popen=subprocess.Popen):
    """Update Now (server.py install_now): open this app again once this process has quit, so
    the launch installs the waiting copy (install_waiting). The app and the process id are passed
    as arguments, never into a shell string; the caller then stops the server, and the app quits."""
    app = app or bundle_path()
    if not app or not app.endswith(".app"):
        raise RuntimeError("not the packaged app")
    popen(["/bin/sh", "-c", 'while kill -0 "$1" 2>/dev/null; do sleep 0.5; done; sleep 1; open -n "$2"',
           "sh", str(pid or os.getpid()), app],
          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# ---------------------------------------------------------------- main
def utf8_streams():
    """Every line this process prints goes out as UTF-8, whatever the system's code page. On
    Windows the packaged app's output is not a console, so Python picks the code page (cp1252 in
    English and French): the first "→" or "✗" a script printed stopped the setup with a
    UnicodeEncodeError (2026-12-13, the first install on Windows 11). A stream that is missing
    (a windowed app may have none) becomes one that writes nowhere."""
    for name in ("stdout", "stderr"):
        s = getattr(sys, name)
        if s is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
        elif hasattr(s, "reconfigure"):
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):   # already written to in a way that cannot change
                pass


def main(argv):
    utf8_streams()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", help="the workspace folder (default: the remembered one, or this one)")
    ap.add_argument("--port", type=int, default=0, help="0 picks a free port")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--choose", action="store_true", help="ask for the folder even when one is remembered")
    ap.add_argument("--make", action="store_true", help="with a folder: make a new workspace there")
    ap.add_argument("--forget", action="store_true", help="do not remember this folder for next time")
    ap.add_argument("--eject", help=argparse.SUPPRESS)   # the disk image this copy was installed from
    # the packaged app's window from a checkout, to try it without building (needs PyObjC's WebKit)
    ap.add_argument("--window", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    import applog
    slog = applog.setup(tool_version(), FROZEN)
    installed = install_from_disk_image()
    if installed:
        here = bundle_path()
        vol = os.path.dirname(here) if here.startswith("/Volumes/") else os.path.join("/Volumes", APP_NAME)
        slog.info("installed itself into %s from the disk image; opening that copy", os.path.dirname(installed))
        subprocess.run(["open", "-n", installed, "--args", "--eject", vol])
        return 0
    if bundle_path() and bundle_path().startswith("/Volumes/"):
        slog.warning("running from the disk image: it could not be copied into Applications")
    eject_later(a.eject)
    if install_waiting(slog):
        return 0
    if windows_window(a):
        import winwindow
        if winwindow.another_running(os.path.join(support_dir(), "window.pid")):
            slog.info("opened again; the window already open brought forward")
            return 0
    root = choose_workspace(a)
    if not root:
        slog.info("no folder chosen; quit")
        return 2
    root = os.path.abspath(root)
    slog.info("folder: %s", root)
    if not a.forget:
        remember(root)
    import server
    tool = bring_up(root, slog)
    s = load_settings()
    if s.get("updated"):                 # said once, on the first panel of the new version
        tool["updated"] = s.pop("updated")
        save_settings(s)
    here = {}
    shell = own_window(a, slog, lambda: here["app"].busy() if "app" in here else None)

    def ready(_panel, app):
        # the entry that goes where there is something to do (server.py /open), not the panel's
        # own address: the panel when files, questions or downloads wait, else the dashboard
        url = here["url"] = app.open_url
        here["app"] = app
        how = ("closing the window quits" if shell else
               "closes by itself five minutes after the last tab is closed")
        print(f"  {APP_NAME} · {root}\n  {url}\n  ({how}; Ctrl-C stops it now)", flush=True)
        if tool["state"] != "same":
            print(f"  the folder's copy of the tool: {tool['state']}" + (f" ({len(tool['changed'])} files)" if tool["changed"] else ""), flush=True)
        if shell:
            shell.load(url)
        elif not a.no_browser:
            webbrowser.open(url)

    def serve():
        # the window is the server's client while it is open, and closing it quits: no idle exit
        return server.serve(root, a.port, ready=ready, tool=tool, idle_exit=None if shell else server.IDLE_EXIT,
                            tool_hooks={"state": lambda: tool_state(root), "refresh": lambda: refresh_tool(root),
                                        "convert": lambda: bring_up(root, slog, again=True),
                                        **({"stage": lambda v: stage_update(root, v), "relaunch": relaunch_later}
                                           if can_self_update() else {})})

    def reopen():
        server.log.info("opened again")   # (the Dock, or a double-click while running)
        if here.get("url") and not a.no_browser:
            webbrowser.open(here["url"])
    try:
        if shell:
            return shell.run(serve)
        return run_as_mac_app(serve, reopen) if FROZEN and sys.platform == "darwin" else serve()
    except KeyboardInterrupt:
        return 0


def windows_window(a):
    """True when this launch would show the Windows app's own window (winwindow.py)."""
    return sys.platform.startswith("win") and not a.no_browser and (FROZEN or a.window)


def own_window(a, slog, busy):
    """The packaged app's own window — appwindow.Shell on a Mac, winwindow.Shell on Windows —
    or None for the browser: `python3 app.py`, --no-browser, another system, or a system without
    what the window needs (PyObjC's WebKit; pywebview and the WebView2 runtime). --window asks
    for it from a checkout."""
    if a.no_browser or not (FROZEN or a.window):
        return None
    from strings import languages
    if sys.platform == "darwin":
        import appwindow
        if not appwindow.available():
            slog.warning("no WebKit in this Python: the browser instead of the window")
            return None
        import server
        return appwindow.Shell(languages.system(), busy, log=server.log)
    if sys.platform.startswith("win"):
        import winwindow
        if not winwindow.available():
            slog.warning("no pywebview or no WebView2 runtime: the browser instead of the window")
            return None
        import server
        return winwindow.Shell(languages.system(), busy, store=support_dir(), log=server.log)
    return None


def run_as_mac_app(serve, reopen):
    """The packaged app without its window (--no-browser, or no WebKit) still answers the Dock:
    the server runs on a thread and the main thread
    runs the system's event loop, so opening the app again while it is running opens the browser
    again (on the panel or the dashboard, as at launch), and Quit in the Dock quits. Without the
    loop a second double-click only brought a windowless process forward — nothing happened, and
    it took Force Quit to start over (2026-11-12). When the server stops (five idle minutes) the app quits. Without
    PyObjC the server runs as before."""
    try:
        from AppKit import NSApplication, NSObject
        from PyObjCTools import AppHelper
    except ImportError:
        return serve()
    import threading
    rc = {}

    class Delegate(NSObject):
        def applicationShouldHandleReopen_hasVisibleWindows_(self, app, visible):
            reopen()
            return False

    def work():
        try:
            rc["rc"] = serve()
        except BaseException as e:           # the app must not outlive its server
            rc["rc"] = 1
            print(f"  ✗ {type(e).__name__}: {e}", flush=True)
        AppHelper.callAfter(NSApplication.sharedApplication().terminate_, None)

    nsapp = NSApplication.sharedApplication()
    delegate = Delegate.alloc().init()
    nsapp.setDelegate_(delegate)
    threading.Thread(target=work, name="firetoad-serve", daemon=True).start()
    AppHelper.runEventLoop()                 # returns at terminate
    return rc.get("rc", 0)


def start_failed(e):
    """A launch that raised: its code and traceback in the system log, and — packaged, on macOS,
    where there is no terminal to read, and on Windows — a dialog that says the code and offers to
    send it to the maintainer by mail, or to copy it."""
    import datetime
    import traceback
    try:
        import applog
        applog.setup(tool_version(), FROZEN)
        rep = applog.report("start", datetime.datetime.now().strftime("%H%M%S"), type(e).__name__,
                            f"{type(e).__name__}: {e}", version=tool_version())
        applog.log.error("".join(traceback.format_exception(type(e), e, e.__traceback__)).rstrip())
    except Exception:
        rep = {"code": "FT-START-" + type(e).__name__, "text": f"{type(e).__name__}: {e}", "message": str(e)}
    print("  ✗ " + rep["text"].replace("\n", "\n    "), flush=True)
    if FROZEN and sys.platform in ("darwin", "win32"):
        from strings import t, languages
        lang = languages.system()
        # the same two ways as the flag on a page (panel.bug_flag): to the maintainer by mail, or copied
        send, copy = t(lang, "bug_send"), t(lang, "err_copy")
        said = ask_choice(t(lang, "err_start", code=rep["code"], message=rep["message"]), [send, copy, t(lang, "quit")])
        if said == send and rep.get("mail"):
            if sys.platform == "darwin":
                subprocess.run(["open", rep["mail"]])
            else:
                webbrowser.open(rep["mail"])
        elif said == copy:
            if sys.platform == "darwin":
                subprocess.run(["pbcopy"], input=rep["text"].encode("utf-8"))
            else:   # clip.exe reads UTF-16 with its mark
                subprocess.run(["clip"], input=("\ufeff" + rep["text"]).encode("utf-16-le"))
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:           # SystemExit and KeyboardInterrupt pass through
        sys.exit(start_failed(e))
