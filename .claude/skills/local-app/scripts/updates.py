#!/usr/bin/env python3
"""updates.py — "Check for new versions": the app asks once, and is off unless the owner says yes.

Decided 2026-11-28 by the owner ("都做"): with 63 downloads and no way to tell how many people
use the app, the app may count itself, but only as an update check the owner turns on. Off is
the default (Quebec's Law 25, s. 9.1: the most private setting first), and it is asked once, on
the panel's Done screen after an import; Settings → About FIRE Toad changes it any time.

On, the app does two things at most once a day, when it starts:

  1  GitHub      GET the newest release's version number (api.github.com, this repository), so
                 the panel can say "FIRE Toad 1.3.0 is out".
  2  GoatCounter GET one count on the site's own counter (firetoad.goatcounter.com, the account
                 the website uses): an event called app-open-<version>. That is the whole
                 message — no amount, merchant, account or file, and no id of this copy.

A copy carries no id, so a day's counts cannot be added into a week's or a month's: the same copy
opened on five days is five. The owner asked for all four figures (2026-11-28: copies in use by
day, by week and by month, and copies newly turned on), so the day's check sends up to three more
counts, each the first time only, the same kind of message with no version in its name:

     app-week    the first check of an ISO week       (copies in use that week)
     app-month   the first check of a calendar month  (copies in use that month — the figure that
                 matters for a tool opened once a month)
     app-first   the first check ever in this folder  (copies newly turned on)

What was already counted is remembered beside the choice ("week", "month", "first") and is written
only once the count went through: one that fails goes again with the next day's check, since a
lost one would leave this copy out of the whole week or month. Turning the check off keeps the
three, so off and on again is not a second new copy.

Both see the computer's internet address with the request, as any request does; GoatCounter
says it does not store it (goatcounter.com/privacy, read 2026-11-28). The User-Agent is
"FIRE-Toad/<version> (<system>)": GoatCounter files a hit whose User-Agent has no space as a
bot and leaves it out of the counts (zgo.at/isbot UserAgent, read 2026-11-28), and Python's own
("Python-urllib/3.x") is one.

Every request is written to .firetoad/log/updates.jsonl, which Settings shows as "What was
sent", like ai.jsonl for AI assist. The choice lives in .firetoad/settings.json under "updates".
A request that fails is not retried until the next day; it never stops the app.

    python3 .claude/skills/local-app/scripts/updates.py <workspace> status
    python3 .claude/skills/local-app/scripts/updates.py <workspace> on|off
"""
import datetime
import json
import os
import platform
import re
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard", "scripts"))
import layout  # noqa: E402  where the app's own files live in a workspace

REPO = "lydiablllue/firetoad"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
COUNT = "https://firetoad.goatcounter.com/count"
SITE = {"en": "https://firetoad.app/", "zh": "https://firetoad.app/zh/"}   # both downloads are there
TELL = "hello@firetoad.app"     # "Contact us" (2026-11-28): forwarded to the owner
TIMEOUT = 6


def _today():
    return datetime.date.today().isoformat()


def _sp(root):
    return os.path.join(layout.state_dir(root), "settings.json")


def _all(root):
    try:
        with open(_sp(root), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def settings(root):
    return dict(_all(root).get("updates") or {})


def _save(root, s):
    p = _sp(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    a = _all(root)
    a["updates"] = s
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(a, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, p)


def enabled(root):
    return bool(settings(root).get("on"))


def asked(root):
    """Whether the owner has answered, either way: the panel asks only until then."""
    s = settings(root)
    return bool(s.get("on") or s.get("declined") or s.get("off"))


def turn_on(root):
    s = settings(root)
    s.update(on=True, since=_today())
    s.pop("checked", None)          # so the first check runs now, not tomorrow
    _save(root, s)


def turn_off(root):
    s = {k: v for k, v in settings(root).items() if k in ("declined", "week", "month", "first")}
    s.update(on=False, off=_today())
    _save(root, s)


def decline(root):
    """The panel's "Not now": off, and not asked again."""
    s = settings(root)
    s.update(on=False, declined=_today())
    _save(root, s)


def due(root, today=None):
    s = settings(root)
    return bool(s.get("on")) and s.get("checked") != (today or _today())


def vtuple(v):
    """'1.10.0' → (1, 10, 0); anything that is not a version → ()."""
    m = re.match(r"^v?(\d+(?:\.\d+)*)$", str(v or "").strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def is_newer(latest, version):
    a, b = vtuple(latest), vtuple(version)
    return bool(a and b and a > b)


def week_of(today):
    """'2026-11-28' → '2026-W48', the ISO week."""
    y, w, _ = datetime.date.fromisoformat(today).isocalendar()
    return f"{y}-W{w:02d}"


def agent(version):
    sysname = "Macintosh" if sys.platform == "darwin" else ("Windows" if sys.platform.startswith("win") else platform.system() or "Unknown")
    return f"FIRE-Toad/{version or 'unknown'} ({sysname})"


def _get(url, version, opener):
    req = urllib.request.Request(url, headers={"User-Agent": agent(version), "Accept": "application/json, */*"})
    with opener(req, timeout=TIMEOUT) as r:
        return r.read(200_000)


def _log(root, rec):
    d = os.path.join(layout.state_dir(root), "log")
    os.makedirs(d, exist_ok=True)
    rec = {"at": datetime.datetime.now().isoformat(timespec="seconds"), **rec}
    with open(os.path.join(d, "updates.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _count(root, version, path, title, what, opener):
    """One count on GoatCounter, logged either way. True when it went through."""
    q = urllib.parse.urlencode({"p": path, "t": title, "e": "true", "rnd": os.urandom(4).hex()})
    try:
        _get(COUNT + "?" + q, version, opener)
        _log(root, {"to": "GoatCounter", "what": what, "ok": True, "version": version})
        return True
    except Exception as e:  # noqa: BLE001
        _log(root, {"to": "GoatCounter", "what": what, "ok": False, "version": version, "why": type(e).__name__})
        return False


def check(root, version, opener=None, today=None):
    """The day's check, when it is on and has not run today: the newest version from GitHub,
    then the day's count on GoatCounter and, the first time in a week, in a month and ever, one
    more each. Returns status(). Never raises for the network."""
    opener = opener or urllib.request.urlopen
    today = today or _today()
    if not due(root, today):
        return status(root, version)
    s = settings(root)
    s["checked"] = today            # written first: a failure is not retried until tomorrow
    _save(root, s)
    try:
        data = json.loads(_get(LATEST, version, opener).decode("utf-8"))
        latest = str(data.get("tag_name") or "").lstrip("v")
        if not vtuple(latest):
            raise ValueError("no version in the answer")
        s["latest"] = latest
        _log(root, {"to": "GitHub", "what": "latest", "ok": True, "latest": latest})
    except Exception as e:  # noqa: BLE001  offline, rate-limited, a changed answer: tomorrow
        _log(root, {"to": "GitHub", "what": "latest", "ok": False, "why": type(e).__name__})
    _save(root, s)
    if vtuple(version):
        _count(root, version, f"app-open-{version}", f"App open, version {version}", "open", opener)
        for what, value, title in (("week", week_of(today), "App open, first this week"),
                                   ("month", today[:7], "App open, first this month"),
                                   ("first", today, "Check for new versions, turned on")):
            if s.get(what) == value or (what == "first" and s.get("first")):
                continue
            if _count(root, version, f"app-{what}", title, what, opener):
                s[what] = value         # only once it went through: a lost one goes again tomorrow
        _save(root, s)
    return status(root, version)


def history(root):
    """Every request, newest first: the day, who received it, what, whether it went through."""
    out = []
    try:
        with open(os.path.join(layout.state_dir(root), "log", "updates.jsonl"), encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return out
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        out.append({"at": (r.get("at") or "")[:10], "to": r.get("to") or "", "what": r.get("what") or "",
                    "version": r.get("version"), "ok": bool(r.get("ok"))})
    return out[::-1]


def status(root, version=None):
    """What the Settings page and the panel need."""
    s = settings(root)
    latest = s.get("latest")
    return {"on": bool(s.get("on")), "asked": asked(root), "since": s.get("since"),
            "version": version, "latest": latest, "newer": bool(s.get("on")) and is_newer(latest, version),
            "site": SITE, "tell": TELL, "history": history(root)[:24]}


def main(argv):
    if len(argv) < 2 or argv[1] not in ("status", "on", "off"):
        print(__doc__)
        return 2
    root = os.path.abspath(argv[0])
    if argv[1] == "on":
        turn_on(root)
    elif argv[1] == "off":
        turn_off(root)
    print(json.dumps(status(root), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
