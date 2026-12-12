#!/usr/bin/env python3
"""updates.py — automatic updates and counting this copy: two switches, both on unless the user
turns them off, automatic updates in Settings → Software Update and counting in Settings → About
FIRE Toad.

The maintainer's decision (2026-11-28): both switches on by default, and either can be turned
off. The switches are named 自动安装新版本 / "Install new versions automatically" and 匿名使用统计
/ "Anonymous usage count". So:

  automatic updates  Once a day, at start: GET the newest release's version from api.github.com
                     (this repository); when it is newer, the packaged app downloads it
                     (selfupdate.py) and switches at the next launch. Nothing about the user
                     goes with it, and nothing comes to us.
  counting           One GET a day on the site's own counter (firetoad.goatcounter.com): an event
                     app-open-<version>, and the first-of-a-week, -month and -ever counts below —
                     no amount, merchant, account or file, and no id of this copy.

Neither is announced: each is shown, and turned off, only in Settings — automatic updates under
Software Update, counting under About FIRE Toad (the maintainer, 2026-11-28). Counting is on by
default although Quebec's Law 25, s. 9.1, asks for the most private setting by default: the
maintainer chose it after that was put to them (2026-11-28).

A copy carries no id, so a day's counts cannot be added into a week's or a month's: the same copy
opened on five days is five. The maintainer asked for all four figures (2026-11-28: copies in use by
day, by week and by month, and copies newly counted), so the day's count goes with up to three
more, each the first time only, the same kind of message with no version in its name:

     app-week    the first count of an ISO week       (copies in use that week)
     app-month   the first count of a calendar month  (copies in use that month — the figure that
                 matters for a tool opened once a month)
     app-first   the first count ever in this folder  (copies newly counted)

A bug is counted too (2026-12-10, the maintainer chose it over sending the report itself): when
the app shows its bug flag (panel.bug_flag), one more count with the error code and the version
in its name — bug-FT-IMPORT-KeyError-1.8.1 — once a launch for each code, under the same switch
(count_bug). The code names only the step and the kind of error, never anything the run read;
the report itself goes only by the user's own mail, when they send it.

What was already counted is remembered beside the choice ("week", "month", "first") and is written
only once the count went through: one that fails goes again with the next day's requests, since a
lost one would leave this copy out of the whole week or month. Turning counting off keeps the
three, so off and on again is not a second new copy.

Both see the computer's internet address with the request, as any request does; GoatCounter
says it does not store it (goatcounter.com/privacy, read 2026-11-28). The User-Agent is
"FIRE-Toad/<version> (<system>)": GoatCounter files a hit whose User-Agent has no space as a
bot and leaves it out of the counts (zgo.at/isbot UserAgent, read 2026-11-28), and Python's own
("Python-urllib/3.x") is one.

Every request is written to .firetoad/log/updates.jsonl, for support; Settings shows no list of
them (2026-12-01), only what the last check found. The choices live in .firetoad/settings.json under "updates".
A request that fails is not retried until the next day; it never stops the app.

Checking by hand (2026-12-06):
Settings → Software Update has a "Check for Updates" button, as on an iPhone. check_now() asks
GitHub for the newest release and nothing else — no count, whichever switch is on — and is not
the day's check: the once-a-day requests still go the next time they are due. What any check
found is kept with the time it ran (`checkedAt`), and the release's own notes (`notes`, one text
per language: English is the part before "The full list is in" and the install lines, and each
other language its <!-- zh --> … <!-- /zh --> block when a release carries one), so the page can say "Up to date, last checked today 14:32",
"FIRE Toad 1.4.1 is available" with what changed, or that GitHub could not be reached.

    python3 .claude/skills/local-app/scripts/updates.py <workspace> status
    python3 .claude/skills/local-app/scripts/updates.py <workspace> check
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
import languages  # noqa: E402  which languages the site has pages in

REPO = "lydiablllue/firetoad"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
COUNT = "https://firetoad.goatcounter.com/count"
# the site's home in each language it has pages in (languages.py `site`); the downloads are on each
SITE = {c: "https://firetoad.app/" + r["site"] for c, r in languages.LANGS.items() if r["site"] is not None}
from applog import TELL  # noqa: E402  "Contact us", the one address (applog.py)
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
    layout.replace(tmp, p)


def waiting(root):
    """A folder whose user said no in 1.2.1 and has not chosen since. 1.2.1 had one switch,
    "Check for new versions", stored as `on` (False with `declined` or `off` when the user said
    no); 1.3.0 reads `auto` and `count`, and a missing one counts as on. So a user who said no
    would have had both turned on by the upgrade. The maintainer decided (2026-12-02) that both stay
    off, no request of either kind, until the user chooses in Settings (Software Update or About
    FIRE Toad; no card on the panel); one answer settles it. A 1.2.1 folder never asked, and a new
    one, keep the default on."""
    s = settings(root)
    return s.get("on") is False and "auto" not in s and "count" not in s


def auto(root):
    """Automatic updates: on unless the user turned them off (or said no in 1.2.1, waiting())."""
    s = settings(root)
    return s.get("auto") is not False and not waiting(root)


def counting(root):
    """Counting this copy: on unless the user turned it off (or said no in 1.2.1, waiting())."""
    return settings(root).get("count") is not False and not waiting(root)


def _settle(root, s):
    """The first choice after a 1.2.1 no answers the question for both switches: the one not
    touched stays off, as the user left it."""
    if waiting(root):
        s.setdefault("auto", False)
        s.setdefault("count", False)


def keep_off(root):
    """Settings' "Keep off", for a folder waiting(): both switches stay off, and it is not asked again."""
    s = settings(root)
    s["auto"] = s["count"] = False
    s["autoChanged"] = s["countChanged"] = _today()
    _save(root, s)


def set_auto(root, on):
    s = settings(root)
    _settle(root, s)
    s["auto"] = bool(on)
    s["autoChanged"] = _today()
    if on:
        s.pop("checked", None)      # the day's check runs now, not tomorrow
        s.pop("reached", None)
    else:
        # what an earlier check found is not said once updates are off; a check by hand says it again
        for k in ("staged", "latest", "reached", "checkedAt") + FOUND:
            s.pop(k, None)
    _save(root, s)


def set_count(root, on):
    s = settings(root)
    _settle(root, s)
    s["count"] = bool(on)
    s["countChanged"] = _today()
    if on:
        s.pop("checked", None)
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
        s = settings(root)
        _count(root, version, f"app-open-{version}", f"App open, version {version}", "open", opener)
        for what, value, title in (("week", week_of(today), "App open, first this week"),
                                   ("month", today[:7], "App open, first this month"),
                                   ("first", today, "App open, first count from this copy")):
            if s.get(what) == value or (what == "first" and s.get("first")):
                continue
            if _count(root, version, f"app-{what}", title, what, opener):
                s[what] = value         # only once it went through: a lost one goes again tomorrow
        _save(root, s)
    return status(root, version)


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


CODE = re.compile(r"FT-[A-Z]+-[A-Za-z0-9_]+")


def count_bug(root, version, code, opener=None):
    """One count of a bug the app showed: `bug-<code>-<version>`, under the counting switch.
    Only a code applog.code made (FT-<VERB>-<WHAT>, letters and digits), only for a released
    version. True when it went through. The caller counts each code once a launch (server.App.bug)."""
    if os.environ.get("FIRETOAD_OFFLINE") and opener is None:
        return False
    if not (code and CODE.fullmatch(code)) or not vtuple(version) or not counting(root):
        return False
    return _count(root, version, f"bug-{code}-{version}", f"Bug {code}, version {version}", "bug",
                  opener or urllib.request.urlopen)


# what a check keeps about the newest release, beside `latest`
FOUND = ("notes", "published", "url")
NOTES_MAX = 3000
# a block in another language: <!-- zh --> … <!-- /zh -->
_BLOCK = re.compile(r"<!--\s*([a-z]{2,3})\s*-->(.*?)<!--\s*/\1\s*-->", re.S)
# a release's notes end where the pointer to the changelog or the install lines begin
_NOTES_END = re.compile(r"^\s*(The full list is in|\*\*Install\*\*|SHA-256)", re.M)


def notes_of(body):
    """{language: notes} from a release's body: English is the changes, without the install
    lines, the checksums or another language's block; each other language is its own block
    (<!-- zh --> … <!-- /zh -->), when the release carries one and the language is ours."""
    body = str(body or "").replace("\r\n", "\n")
    out = {m.group(1): m.group(2).strip()[:NOTES_MAX] for m in _BLOCK.finditer(body)
           if languages.known(m.group(1)) and m.group(1) != languages.BASE and m.group(2).strip()}
    en = _BLOCK.sub("", body)
    cut = _NOTES_END.search(en)
    en = (en[:cut.start()] if cut else en).strip()
    return {**({languages.BASE: en[:NOTES_MAX]} if en else {}), **out}


def _notes(v):
    """The kept notes as {language: text}; a check before 1.6.0 kept English alone, as a string."""
    if isinstance(v, dict):
        return {k: t for k, t in v.items() if isinstance(t, str) and t}
    return {languages.BASE: v} if isinstance(v, str) and v else {}


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def _latest(root, s, version, opener, how="daily"):
    s["checkedAt"] = _now()
    tag = {} if how == "daily" else {"how": how}
    try:
        data = json.loads(_get(LATEST, version, opener).decode("utf-8"))
        latest = str(data.get("tag_name") or "").lstrip("v")
        if not vtuple(latest):
            raise ValueError("no version in the answer")
        s.pop("notesZh", None)      # kept by a check before 1.6.0; notes carries every language now
        s.update(latest=latest, reached=True, notes=notes_of(data.get("body")),
                 published=str(data.get("published_at") or "")[:10],
                 url=str(data.get("html_url") or "") if str(data.get("html_url") or "").startswith("https://github.com/") else "")
        _log(root, {"to": "GitHub", "what": "latest", "ok": True, "latest": latest, **tag})
    except Exception as e:  # noqa: BLE001  offline, rate-limited, a changed answer: tomorrow
        s["reached"] = False
        _log(root, {"to": "GitHub", "what": "latest", "ok": False, "why": type(e).__name__, **tag})
    _save(root, s)


def check_now(root, version, opener=None):
    """Check for Updates, by hand: the newest version from GitHub, now, whatever the switches say
    and whether or not the day's check ran. Nothing is counted, and `checked` (the day's requests)
    is left alone. Returns status(). Never raises for the network; under FIRETOAD_OFFLINE (the
    tests and the selftest) it sends nothing and says GitHub was not reached."""
    s = settings(root)
    if os.environ.get("FIRETOAD_OFFLINE") and opener is None:
        s.update(checkedAt=_now(), reached=False)
        _save(root, s)
        _log(root, {"to": "GitHub", "what": "latest", "ok": False, "why": "offline", "how": "manual"})
        return status(root, version)
    _latest(root, s, version, opener or urllib.request.urlopen, how="manual")
    return status(root, version)


def staged_result(root, version, ok, why=""):
    """What selfupdate.stage did with `version`: logged, and remembered so the panel can say the
    new version is waiting for the next launch."""
    s = settings(root)
    if ok:
        s["staged"] = version
        s.pop("stageFailed", None)
    else:
        s.pop("staged", None)
        s["stageFailed"] = version  # said, with the website instead, until a download goes through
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
    """What the Settings page and the panel need. Every result of the day's check is said, not
    only a newer version (2026-12-01): `checked` is the day
    it ran and `reached` whether GitHub answered (None before a check), so "up to date, checked
    Dec 1" and "GitHub could not be reached" can be said too; `stageFailed`, that the download
    of the newest version did not go through."""
    s = settings(root)
    latest, a, checked = s.get("latest"), auto(root), s.get("checked")
    # what the last check found, by hand or the day's: turning updates off forgets it (set_auto),
    # and a 1.2.1 folder still waiting for its answer says nothing until it is checked by hand
    at = s.get("checkedAt") or (checked if a else None)
    newer = (a or bool(s.get("checkedAt"))) and is_newer(latest, version)
    return {"auto": a, "count": counting(root), "ask": waiting(root),
            "version": version, "latest": latest, "checked": checked, "checkedAt": at,
            "reached": s.get("reached") if at else None,
            **({k: s.get(k) or "" for k in FOUND if k != "notes"} if newer else {}),
            **({"notes": _notes(s.get("notes"))} if newer else {}),
            "newer": newer, "staged": newer and s.get("staged") == latest,
            "stageFailed": bool(newer and s.get("stageFailed") == latest and s.get("staged") != latest),
            "site": SITE, "tell": TELL, "history": history(root)[:24]}


def main(argv):
    if len(argv) < 2 or argv[1] not in ("status", "check", "auto", "count") or (argv[1] not in ("status", "check") and argv[2:3] not in (["on"], ["off"])):
        print(__doc__)
        return 2
    root = os.path.abspath(argv[0])
    if argv[1] == "auto":
        set_auto(root, argv[2] == "on")
    elif argv[1] == "count":
        set_count(root, argv[2] == "on")
    elif argv[1] == "check":
        check_now(root, None)
    print(json.dumps(status(root), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
