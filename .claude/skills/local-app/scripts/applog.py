"""applog.py — the app's own log, and the error a user can copy.

Two things the first full run on a fresh account showed missing (2026-11-12):

**A system log.** The workspace's log (.firetoad/log/app.log) starts only once there is a folder,
so a first launch that failed left nothing to read. This one is the computer's, where its other
logs are, from the first line of a launch:

    macOS    ~/Library/Logs/FIRE Toad/firetoad.log      (Console.app shows it)
    Windows  %LOCALAPPDATA%/FIRE Toad/Logs/firetoad.log
    Linux    ~/.local/state/FIRE Toad/firetoad.log

It records what the app did — started (version, system), installed itself, which folder, a
verb begun and how it ended, opened again, quit — and every failure with its code and
traceback. It never records what a run printed: those lines carry amounts and merchants, and
stay in the workspace. One megabyte, three files kept.

**An error with a code.** A run that stops is said as `FT-<VERB>-<WHAT>` with the run's id:
`FT-SETUP-KeyError`, run `3fa9c1d2`. The code names where and what, the run's id finds it in
the log. `report()` builds the block the panel shows and the user copies:
the version, the system, the time, the code, one line of what happened, the run's own ✗ lines
and where the log is.

**Sent to the maintainer.** Every bug the app shows is one flag at the top right of the page
(panel.bug_flag, 2026-12-10), and its *Send to us* opens the user's own mail app with `mail`,
this report written into an email to TELL. The user reads every line and presses Send; the app
sends nothing itself.
"""
import datetime
import logging
import logging.handlers
import os
import platform
import sys
import urllib.parse

APP_NAME = "FIRE Toad"
TELL = "hello@firetoad.app"     # "Contact us" (2026-11-28): forwarded to the maintainer
MAIL_MAX = 1800                 # a mailto: link longer than this is cut by some mail apps
log = logging.getLogger("firetoad")         # server.py's "firetoad.app" is its child: one line, both logs
_ready = False


def log_dir():
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Logs", APP_NAME)
    if sys.platform.startswith("win"):
        return os.path.join(os.environ.get("LOCALAPPDATA") or home, APP_NAME, "Logs")
    return os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state"), APP_NAME)


def log_path():
    return os.path.join(log_dir(), "firetoad.log")


def shown_path():
    """The log's place as a user reads it: ~ for the home folder."""
    return log_path().replace(os.path.expanduser("~"), "~", 1)


def system():
    if sys.platform == "darwin":
        return "macOS " + (platform.mac_ver()[0] or "?")
    return f"{platform.system()} {platform.release()}"


def setup(version=None, frozen=False):
    """Attach the system log once. A log that cannot be written must never stop the app."""
    global _ready
    if _ready:
        return log
    _ready = True
    log.setLevel(logging.INFO)
    try:
        os.makedirs(log_dir(), exist_ok=True)
        h = logging.handlers.RotatingFileHandler(log_path(), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
    except OSError:
        log.addHandler(logging.NullHandler())
    log.info("started: %s %s (%s), %s, Python %s", APP_NAME, version or "?", "app" if frozen else "script",
             system(), platform.python_version())
    return log


def code(verb, what):
    """`FT-SETUP-KeyError`: the verb that ran and what stopped it — an exception's type, or
    STOPPED when the run ended by itself without writing."""
    return f"FT-{(verb or 'app').upper()}-{what}"


def report(verb, run_id, what, message, lines=(), version=None, now=None):
    """What a failed run shows and what the user copies. `lines` are the run's own lines; only
    the ones marked ✗ go in, at most ten, each cut to 300 characters."""
    c = code(verb, what)
    now = now or datetime.datetime.now()
    marked = [l.strip()[:300] for l in lines if "✗" in l][-10:]
    # one fact a line, label then value: never facts strung on a dot (DESIGN.md 5b)
    text = "\n".join([f"App: {APP_NAME} {version or '?'}", f"System: {system()}", f"Time: {now:%Y-%m-%d %H:%M}",
                      f"Error code: {c}", f"Run: {run_id}", f"What happened: {message.strip()[:300]}"]
                     + (["Lines:"] + marked if marked else [])
                     + [f"Log: {shown_path()}"])
    log.error("%s (%s): %s", c, run_id, message.strip()[:300])
    mail = mailto(f"{APP_NAME} {version or '?'} — {c}", text)
    # two kinds, and the screen treats them apart: the program stopped on purpose and its own
    # sentence says why (`stopped` — something the user can usually put right), or it broke
    return {"code": c, "id": run_id, "message": message.strip().lstrip("✗ ").strip()[:300], "text": text, "log": shown_path(),
            "mail": mail, "verb": (verb or "app").lower(),
            "kind": "stopped" if what == "STOPPED" else "broke"}


def mailto(subject, body):
    """A mailto: link to TELL with the subject and the body written in. A body that would make the
    link longer than MAIL_MAX loses lines from its end, then characters, and says it was cut."""
    def link(b):
        return f"mailto:{TELL}?" + urllib.parse.urlencode({"subject": subject, "body": b}, quote_via=urllib.parse.quote)
    if len(link(body)) <= MAIL_MAX:
        return link(body)
    cut, lines = "\n…", body.splitlines()
    while len(lines) > 1 and len(link("\n".join(lines) + cut)) > MAIL_MAX:
        lines.pop()
    body = "\n".join(lines)
    while body and len(link(body + cut)) > MAIL_MAX:
        body = body[:-1]
    return link(body + cut)
