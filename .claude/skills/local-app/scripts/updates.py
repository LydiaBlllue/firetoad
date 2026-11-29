#!/usr/bin/env python3
"""updates.py — automatic updates (on unless the owner turns them off) and counting this copy
(off unless the owner turns it on): two switches, in Settings → About FIRE Toad.

The owner, 2026-11-28: first "都做" (an update check that also counts, asked once, off by
default), then 「我想要自动更新」「全自动」, then 「默认打开自动更新，可以关掉」 — and, asked whether the
count goes on by default too, "只默认打开更新". So the two are apart:

  automatic updates  ON by default. Once a day, at start: GET the newest release's version from
                     api.github.com (this repository); when it is newer, the packaged app
                     downloads it (selfupdate.py) and switches at the next launch. Nothing about
                     the owner goes with it, and nothing comes to us. The panel says once, after
                     the first import, that it is on, with a button to turn it off.
  counting           OFF by default (Quebec's Law 25, s. 9.1: the most private setting first; this
                     is the one piece of data that comes to us). Asked once on the panel, after
                     the notice above has been seen. On: one GET a day on the site's own counter
                     (firetoad.goatcounter.com): an event app-open-<version>, nothing else — no
                     amount, merchant, account or file, and no id of this copy.

Both see the computer's internet address with the request, as any request does; GoatCounter
says it does not store it (goatcounter.com/privacy, read 2026-11-28). The User-Agent is
"FIRE-Toad/<version> (<system>)": GoatCounter files a hit whose User-Agent has no space as a
bot and leaves it out of the counts (zgo.at/isbot UserAgent, read 2026-11-28), and Python's own
("Python-urllib/3.x") is one.

Every request is written to .firetoad/log/updates.jsonl, which Settings shows as "What was
sent", like ai.jsonl for AI assist. The choices live in .firetoad/settings.json under "updates".
A request that fails is not retried until the next day; it never stops the app.

    python3 .claude/skills/local-app/scripts/updates.py <workspace> status
    python3 .claude/skills/local-app/scripts/updates.py <workspace> auto on|off
    python3 .claude/skills/local-app/scripts/updates.py <workspace> count on|off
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
TELL = "hello@firetoad.app"     # "Tell us" (2026-11-28): forwarded to the owner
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


def auto(root):
    """Automatic updates: on unless the owner turned them off."""
    return settings(root).get("auto") is not False


def counting(root):
    """Counting this copy: off unless the owner turned it on."""
    return settings(root).get("count") is True


def set_auto(root, on):
    s = settings(root)
    s["auto"] = bool(on)
    s["autoChanged"] = _today()
    s["noticed"] = s.get("noticed") or _today()     # a choice made is a notice seen
    if on:
        s.pop("checked", None)      # the day's check runs now, not tomorrow
    else:
        s.pop("staged", None)
    _save(root, s)


def set_count(root, on):
    s = settings(root)
    s["count"] = bool(on)
    s["countAsked"] = s.get("countAsked") or _today()
    if on:
        s.pop("checked", None)
    _save(root, s)


def notice_seen(root):
    """The panel's one-time "automatic updates are on" card has been shown."""
    s = settings(root)
    s["noticed"] = s.get("noticed") or _today()
    _save(root, s)


def decline_count(root):
    """The panel's "Not now" on counting: off, and not asked again."""
    s = settings(root)
    s.update(count=False, countAsked=s.get("countAsked") or _today())
    _save(root, s)


def due(root, today=None):
    s = settings(root)
    return (auto(root) or counting(root)) and s.get("checked") != (today or _today())


def vtuple(v):
    """'1.10.0' → (1, 10, 0); anything that is not a version → ()."""
    m = re.match(r"^v?(\d+(?:\.\d+)*)$", str(v or "").strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def is_newer(latest, version):
    a, b = vtuple(latest), vtuple(version)
    return bool(a and b and a > b)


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


def check(root, version, opener=None, today=None):
    """The day's requests, once a day: the newest version from GitHub when automatic updates
    are on, one count on GoatCounter when counting is on. Returns status(). Never raises for
    the network."""
    # the tests and the selftest start the app many times: never a request from them
    if os.environ.get("FIRETOAD_OFFLINE") and opener is None:
        return status(root, version)
    opener = opener or urllib.request.urlopen
    today = today or _today()
    if not due(root, today):
        return status(root, version)
    s = settings(root)
    s["checked"] = today            # written first: a failure is not retried until tomorrow
    _save(root, s)
    if auto(root):
        _latest(root, s, version, opener)
    if counting(root) and vtuple(version):
        q = urllib.parse.urlencode({"p": f"app-open-{version}", "t": f"App open, version {version}",
                                    "e": "true", "rnd": os.urandom(4).hex()})
        try:
            _get(COUNT + "?" + q, version, opener)
            _log(root, {"to": "GoatCounter", "what": "open", "ok": True, "version": version})
        except Exception as e:  # noqa: BLE001
            _log(root, {"to": "GoatCounter", "what": "open", "ok": False, "version": version, "why": type(e).__name__})
    return status(root, version)


def _latest(root, s, version, opener):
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


def staged_result(root, version, ok, why=""):
    """What selfupdate.stage did with `version`: logged, and remembered so the panel can say the
    new version is waiting for the next launch."""
    s = settings(root)
    if ok:
        s["staged"] = version
    else:
        s.pop("staged", None)
    _save(root, s)
    _log(root, {"to": "GitHub", "what": "download", "ok": bool(ok), "version": version, **({} if ok else {"why": str(why)[:120]})})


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
    latest, a = s.get("latest"), auto(root)
    newer = a and is_newer(latest, version)
    return {"auto": a, "count": counting(root), "noticed": bool(s.get("noticed")),
            "countAsked": bool(s.get("countAsked")), "version": version, "latest": latest,
            "newer": newer, "staged": newer and s.get("staged") == latest,
            "site": SITE, "tell": TELL, "history": history(root)[:24]}


def main(argv):
    if len(argv) < 2 or argv[1] not in ("status", "auto", "count") or (argv[1] != "status" and argv[2:3] not in (["on"], ["off"])):
        print(__doc__)
        return 2
    root = os.path.abspath(argv[0])
    if argv[1] == "auto":
        set_auto(root, argv[2] == "on")
    elif argv[1] == "count":
        set_count(root, argv[2] == "on")
    print(json.dumps(status(root), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
