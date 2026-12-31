#!/usr/bin/env python3
"""server.py — the second front door: the dashboard and the monthly panel, served on 127.0.0.1.

Claude Code is one way into a workspace; this is the other (decided 2026-11-05).
It is a standard-library HTTP server with no financial logic of its own: every endpoint is one
call into a script that already exists — status.run(), update.run(), confirm.run() — and
returns what that script returns. If the app can do something Claude cannot,
or the reverse, that is a bug; the selftest imports the same month through both doors and expects
the same findata/.

    python3 app.py                         # the usual way in (app.py finds the workspace, opens the browser at /open)
    python3 .claude/skills/local-app/scripts/server.py <workspace> [--port N]

What it keeps:

  one core        imports the scripts as modules; never a shell, never a user string in a command
  one writer      a lock file in the workspace (.firetoad.lock: pid, verb, since); a second import or
                  save while one runs gets 409 with the running verb
  loopback only   binds 127.0.0.1; a per-launch token in the path (/t/<token>/…), so a page on
                  another local port cannot call the API; a wrong token is 404, not 401 — nothing
                  to probe; an Origin header, when sent, has to be this server's own
  no back-edges   the page still reads nothing at runtime; the one interaction added is
                  write → rebuild → reload, and the rebuild is the core's, not the server's
  it goes quiet   the panel pings every 30 s; five minutes without one, and no verb running, and
                  the server exits — closing the tab is how it is closed. Not in the packaged
                  Mac app's own window (appwindow.py, idle_exit=None): closing the window is
                  how that one is closed

Routes (every API answer is {"ok": bool, "data" | "error": …, "took": seconds}):

  GET  /                   the built dashboard, the static file it is
  GET  /panel              the month's import on one page (panel.month); first=1: the setup's last step, its questions
  GET  /open               where the app opens (app.py, at launch and from the Dock): a redirect to the
                           panel when panel.import_waits says the month's import waits for the user, to
                           the dashboard otherwise; a folder not set up goes to /panel, which is the setup
  GET  /api/status         status.run()                 the panel's rows
  GET  /api/questions      confirm.run()                the open items, numbered as confirm sees them
  POST /api/import         update.run(write=…)          starts the import as a job; lines on /api/events. Without
                                                        write it is the look, kept with what the folder was
                                                        (fresh_look). {"balance": {account key: amount}}: what a
                                                        download with no balance needs. The questions it leaves
                                                        stay open, for the dashboard
  GET  /api/month          panel.month                  the import page's list as it stands now, which the page puts
                                                        in place of its own; done=1, the end of the import just run
  POST /api/answers        confirm.run(write, ok, sets) {"set": {key: answer}, "ok": bool}: the setup's last
                                                        step, the questions its import left; rebuilds
  POST /api/confirm        confirm.run(write, sets)     {"keys": [key…], "answer"}: one question answered on the
                                                        dashboard, beside what it is about; every other one
                                                        stays open; rebuilds
  POST /api/refile         confirm.refile(note, cat)    a purchase's merchant into another category: a look, or with
                                                        write, merchants.json and every row of it; rebuilds
  POST /api/inbox          (multipart)                  files dropped on the panel, saved to inbox/ under
                                                        their own names; each named by what it says
                                                        (identify.py), in the background when not yet read
  GET  /api/identified     identify.inbox(read=False)   how many files in inbox/ are still being read
  POST /api/identify       identify.choose(file, choice) {"file", "choice": "doc:<key>" | "ask"}: the
                                                        user's answer for a file nothing names; or
                                                        {"account", "choice": <key> | "new" | "ask"}: whether an
                                                        account a broker's file lists is one typed by hand
  POST /api/trash          trash.run(file)              {"file"}: one file out of inbox/, into the computer's
                                                        Trash (Remove, beside every file the panel and
                                                        the setup list); 409 while something is running
  POST /api/balance        balance.run(key, amount, asof, write) a balance no file carries; rebuilds
  GET  /api/account        add_account.run()            the statements in inbox/ no account has, each with the
                                                        accounts typed at setup it could be — nothing written
  POST /api/account        add_account.run(file, choice, write) {"file", "choice": "attach:<key>" | "new"}: the
                                                        user's choice for one statement (a job); the check
                                                        then reads it with the rest, and Import writes it
  POST /api/account/close  close_account.run(key, date, reopen, write) {"key", "date"?, "reopen"?, "write"?}: an account
                           closed or opened again, from the dashboard's Accounts page; without "write" a look only
  POST /api/account/notmine not_mine.run(key, write) {"key", "write"?}: an account a broker's file lists said to be
                           somebody else's money, from the Accounts page; without "write" a look only
  GET  /api/account/kinds  typed_account.choices()      the kinds of account the Accounts page can add by hand, each with
                                                        what its money is for, and the purposes
  POST /api/account/add    typed_account.add(…, write)  {"inst", "name", "kind", "role"?, "balance"?}: an account no file
                                                        shows; answers when it is written
  POST /api/account/remove typed_account.remove(key, write) {"key", "write"?}: an account typed by mistake, taken out;
                                                        without "write" a look only
  POST /api/setting        setting.run(key, value, reset, write) one of the user's numbers (settings.py), from the
                                                        dashboard's Settings page; answers when it is written
  POST /api/lang           {"lang": "en" | "zh" | "fr"…}         Settings › Language on the dashboard: written where the panel
                                                        keeps its own (.firetoad/settings.json), so both follow
  POST /api/view           {"view": "p=set&ym=…"}       where the reader was on the dashboard, kept in
                                                        .firetoad/settings.json and put into the page the next
                                                        launch serves (App.with_view)
  POST /api/open-log       —                            shows the app's log in the file manager
  GET  /api/setup          wizard.state()               the setup screens, drafted from inbox/ (demo folders)
  POST /api/setup          wizard.apply(answers, write) the answers file, scaffold, rebuild, first import (a job)
  POST /api/setup/skip     —                            the setup's Skip: remembered, and the empty dashboard built;
                                                        /panel opens the dashboard until /panel?setup=1
  GET  /api/ai             ai.status()                  AI assist: the service, on or not, the usage, what was sent (never the key)
  POST /api/ai             ai.turn_on()                 {"service", "key"?, "model"?}: a service by name; the address and model are the tool's
  POST /api/ai/off         ai.turn_off()                off, and the key deleted
  POST /api/ai/decline     ai.decline()                 the panel's "Not now": the first-time question is not asked again
  POST /api/ai/suggest     ai.suggest_open()            a job: the open merchants with no suggestion, asked once
  GET  /api/updates        updates.status()             automatic updates and counting: each on or not, the newest
                                                        version, what the last check found, the download
  POST /api/updates        updates.set_auto / set_count {"auto": bool} | {"count": bool} | {"keepOff": true};
                                                        turning one on runs the day's check now;
                           App.came_back                {"back": true}: a page opened, or the window come back
                                                        to: the day's check if it has not run, and what a
                                                        newer version has to say (panel.update_watch);
                           updates.check_now            {"check": true}: Check for Updates, by hand (GitHub only);
                           selfupdate (app.py hooks)    {"install": true}: Update Now — download and check the
                                                        newest version, then quit and open it (packaged app)
  POST /api/sync           tools/sync.py                refreshes the folder's copy from the app's (a job)
  GET  /api/data           rebuild.derive               what the dashboard is built with, but its words: the page
                                                        takes it after a change and draws itself again in place
  GET  /api/events         server-sent events of the running job: line / done
  GET  /api/job            the running or last job: its lines so far and, when done, its result
  GET  /api/ping           keeps the server alive

Errors from the core are returned whole (the exception's name and text) and logged to
.firetoad/log/app.log in the workspace, so the user can send that file.
"""
import argparse
import datetime as dt
import email.parser
import email.policy
import html
import http.server
import json
import logging
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
for d in ("update-dashboard", "monthly-import", "fetch-statements", "local-app", "setup"):
    sys.path.insert(0, os.path.join(SKILLS, d, "scripts"))
import add_account  # noqa: E402  a statement for an account not in the register yet
import ai  # noqa: E402  a model, by choice
import balance  # noqa: E402
import close_account  # noqa: E402  an account closed, or opened again
import not_mine  # noqa: E402  an account a broker's file lists that is not the user's money
import typed_account  # noqa: E402  an account typed by hand, added or taken out
import confirm  # noqa: E402
import fetch  # noqa: E402  find_root
import jlock  # noqa: E402  one writer at a time, both doors
import layout  # noqa: E402  where the app's own files live in a workspace
import languages  # noqa: E402  the languages and the one rule for which is spoken
import panel  # noqa: E402
import identify  # noqa: E402  which document a file in inbox/ is, by what it says
import rates  # noqa: E402  the Bank of Canada's exchange rates, at most once a day
import rebuild  # noqa: E402  MAIN_NAMES
import set_role  # noqa: E402  what an account's money is for, changed
import setting  # noqa: E402  one of the user's numbers, changed
import skip_month  # noqa: E402  a month left out of a usual month, or counted again
import status  # noqa: E402
import trash  # noqa: E402  one file out of inbox/, into the computer's Trash
from clock import clock  # noqa: E402  the date a page is built for
import update  # noqa: E402
import updates  # noqa: E402  Check for new versions: off unless the user turns it on
import verbs  # noqa: E402
import wizard  # noqa: E402  the setup as screens

PING_EVERY = 30          # seconds between the page's pings
IDLE_EXIT = 300          # seconds without a ping before the server exits
MAX_BODY = 1 << 20       # a JSON body larger than this is refused
MAX_UPLOAD = 64 << 20    # and a multipart one larger than this (a month of statements is a few MB)
RATES_WAIT = 5           # seconds the exchange rates may take, all requests together, before the page goes on without

import applog  # noqa: E402  the system log and the error a user can copy
log = logging.getLogger("firetoad.app")


# ---------------------------------------------------------------- the lock
class Lock:
    """The one writer, shared with the core (jlock.py): the app takes it around every verb; an
    import started elsewhere while it is held is refused by the core itself."""

    def __init__(self, root):
        self.root = root
        self.path = jlock.path(root)

    def holder(self):
        return jlock.holder(self.root)

    def acquire(self, verb):
        """The verb now running under the lock, or None when this call took it."""
        if jlock.holder(self.root):            # the app's own earlier job still finishing, or another window
            return (jlock.holder(self.root) or {}).get("verb") or "something"
        return jlock.acquire(self.root, verb)

    def release(self):
        jlock.release(self.root)


# ---------------------------------------------------------------- the job
class Job:
    """One verb running in a thread, its lines kept as they come, its result when done. The page
    reads the lines on /api/events (or /api/job) — the same lines the CLI prints, from the same
    run(), captured through `say`. There is at most one job at a time; the lock sees to it."""

    def __init__(self, verb, write):
        self.id = secrets.token_hex(4)
        self.verb, self.write = verb, write
        self.lines, self.result, self.error, self.report = [], None, None, None
        self.bug = None     # the run wrote, and the page or the money checks after it failed (App.after_write)
        self.done = threading.Event()
        self.started = time.monotonic()
        self.waiters = []
        self.guard = threading.Lock()

    def say(self, text="", **_):
        with self.guard:
            self.lines.append(text)
            for q in self.waiters:
                q.put(("line", text))

    def finish(self, result=None, error=None):
        self.result, self.error = result, error
        with self.guard:
            for q in self.waiters:
                q.put(("done", None))
        self.done.set()

    def follow(self):
        """A queue that replays the lines so far and then receives the rest, for one SSE client."""
        q = queue.Queue()
        with self.guard:
            for l in self.lines:
                q.put(("line", l))
            if self.done.is_set():
                q.put(("done", None))
            else:
                self.waiters.append(q)
        return q

    def public(self):
        out = {"id": self.id, "verb": self.verb, "write": self.write, "lines": list(self.lines),
               "done": self.done.is_set(), "seconds": round(time.monotonic() - self.started, 1)}
        if self.result is not None:
            out["result"] = self.result
        if self.error is not None:
            out["error"] = self.error
        if self.report is not None:
            out["report"] = self.report     # applog.report: a code, one line, the text to copy
        if self.bug is not None:
            out["bug"] = self.bug
        return out


# ---------------------------------------------------------------- the app
class App:
    def __init__(self, root, token=None, tool=None, tool_hooks=None):
        self.root = os.path.abspath(root)
        self.token = token or secrets.token_urlsafe(18)
        # how the folder's copy of the tool compares with the app's (app.py tool_state), and the
        # two calls that re-read it and refresh it; None when started bare (server.py <ws>)
        self.tool = tool
        self.tool_hooks = tool_hooks or {}
        self.no_day = None   # the day a page with no readable day was last rebuilt (fresh)
        self.rates_day = None  # the day exchange rates were last asked for (fresh), once a day
        self.lock = Lock(self.root)   # the same file the core's writers respect (jlock.py)
        self.job = None
        self.look = None              # the last look before an import: {"fp", "result"} (fresh_look)
        self.balance = {}             # {account key: amount} a banking app shows, said for the next import
        self.via = {}                 # file -> the bank on the import page it was added under
        self.notice_said = False      # a launch's own line (tool_notice) has been on a screen
        self.toast_said = set()       # what the app has said about its version in a toast (launch_toast)
        self.looked = None            # the day the check was last started (start_check)
        self._checking = False        # that check is running
        self._check_lock = threading.Lock()   # one check at a time: the launch's, a page's, by hand
        self.bugs = []                # every bug this launch, newest first: the flag on each page (bug)
        self.bugs_counted = set()     # the codes counted this launch (updates.count_bug), once each
        self._converting = threading.Lock()   # one Try again at a time (do_convert)
        self._conversion_bug()
        self.last_ping = time.monotonic()
        self.port = None
        self.httpd = None
        self._setup_log()

    def _conversion_bug(self):
        """A conversion that failed, kept as a bug for the flag."""
        tool = self.tool
        conv = (tool or {}).get("converted")
        if conv and conv.get("ok") is False:
            # a conversion that failed is put back as it was, and is the program's to fix: a bug,
            # whether it failed at this launch (its report) or at an earlier one (convert.last,
            # which keeps only the code; not tried again by this version)
            r = conv.get("report") or applog.report(
                "convert", (str(conv.get("at") or "").replace(":", "")[-6:] or "before"), "STOPPED",
                f"converting schema {conv.get('from')} to {conv.get('to')} stopped at {conv.get('step')} (an earlier launch)",
                conv.get("lines") or (), (tool or {}).get("version"))
            self.bug(dict(r, kind="broke"))

    def refuse(self):
        """Raise Refused when nothing may be written into the folder: its data is a newer shape
        than this app builds, or an older one whose conversion failed. Code made for one shape
        writing into another is what the conversion is there to prevent (issue 284). Every write
        into findata/ asks here first; a look, a file added to or taken out of inbox/ and what
        the app keeps in .firetoad/ go on working."""
        state = (self.tool or {}).get("state")
        if state in ("newer", "migrate"):
            raise Refused(state)

    def do_convert(self):
        """*Try again*, beside a conversion that failed: the same conversion as at a launch, which
        does not repeat a failure by itself (convert.needed; issue 295)."""
        if "convert" not in self.tool_hooks or (self.tool or {}).get("state") != "migrate":
            raise ValueError("there is no conversion to try again")
        busy = (self.lock.holder() or {}).get("verb") if self.job is None or self.job.done.is_set() else self.job.verb
        if busy or not self._converting.acquire(blocking=False):
            return None, busy or "sync"
        try:
            self.tool = self.tool_hooks["convert"]()
            self.look = None
            if (self.tool.get("converted") or {}).get("ok"):
                self.bugs = []          # each was met on data of the older shape, which is gone
            else:
                self.bugs = [b for b in self.bugs if b.get("verb") != "convert"]
                self._conversion_bug()
        finally:
            self._converting.release()
        return {"converted": bool((self.tool.get("converted") or {}).get("ok"))}, None

    def _setup_log(self):
        d = os.path.join(layout.state_dir(self.root), "log")
        os.makedirs(d, exist_ok=True)
        if not log.handlers:
            h = logging.FileHandler(os.path.join(d, "app.log"), encoding="utf-8")
            h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            log.addHandler(h)
            log.setLevel(logging.INFO)

    def bug(self, rep):
        """Keep a bug for the flag every page carries (panel.bug_flag, 2026-12-10, the maintainer:
        every bug in one place, one look, sent to the maintainer the same way). A bug is a report
        (applog.report) of the program breaking; one that stopped on purpose (`stopped`) says
        what to do in its own place and is not kept."""
        if not rep or rep.get("kind") == "stopped":
            return
        was = next((b for b in self.bugs if b.get("code") == rep.get("code")), None)
        if was is not None:
            if was.get("id") == rep.get("id"):
                return
            # the same thing broke again: one line, the newest report, how many times (issue 132)
            rep["n"] = was.get("n", 1) + 1
            self.bugs.remove(was)
        self.bugs.insert(0, rep)
        del self.bugs[20:]
        # counted anonymously, the code and the version only, once a launch for each code, when
        # counting is on (updates.count_bug); in a thread, since a request never holds a page up
        code = rep.get("code")
        if code and code not in self.bugs_counted:
            self.bugs_counted.add(code)
            version = (self.tool or {}).get("version")
            threading.Thread(target=self._count_bug, args=(code, version), name="firetoad-count-bug", daemon=True).start()

    def after_write(self, run_id, res):
        """The bug a write that landed ends with, kept (bug) and returned, or None: the page could
        not be built again, or the money checks found a ✗. Neither is the user's to put right, and
        neither may pass for a write that went well (2026-12-10; every write since issue 167, until
        then the import alone). `res` is what the script returned (afterwrite.run); its ⚠ lines
        stay in the run's lines, for the log and the chat."""
        bad = [f for f in (res.get("findings") or []) if f.startswith("✗")] if isinstance(res, dict) else []
        if not bad:
            return None
        verb, what = ("rebuild", "FAILED") if res.get("rebuilt") is False else ("check", "MONEY")
        rep = applog.report(verb, run_id, what, bad[0], bad, (self.tool or {}).get("version"))
        # figures that already did not add up are on the flag; a change made since is not a second bug
        if verb == "check" and any(b.get("code") == rep["code"] and b.get("message") == rep["message"] for b in self.bugs):
            return None
        self.bug(rep)
        return rep

    def _count_bug(self, code, version):
        try:
            updates.count_bug(self.root, version, code)
        except Exception:  # noqa: BLE001  a count never stops the app
            log.exception("bug count")

    @property
    def base(self):
        return f"/t/{self.token}"

    @property
    def open_url(self):
        """The address app.py opens, at launch and each time the app is opened again."""
        return f"http://127.0.0.1:{self.port}{self.base}/open"

    def opens_on(self, q=None):
        """Where the app opens, as a path under the token (2026-12-04: a user with
        nothing to do was shown last month's import at every launch).
        The panel when the month's import waits for the user, the dashboard otherwise — and
        that is the panel's own judgement (panel.import_waits: files in inbox/ to import, or the
        import day come with something left to do, to_do on the same status /panel draws
        from); nothing here decides it a second time. Mid-month the app
        opens on the dashboard (2026-12-19, the maintainer: the import is once a month). Two things go to /panel
        whatever it says: a folder not set up, where /panel is the setup (or, after Skip, sends
        on to the empty dashboard); and a launch with a line of its own to say — the folder's
        data newer than the app, or its copy of the tool not the app's (panel.tool_notice) —
        which only the panel and the setup carry, so the first screen of that launch is one of
        them and the line is not lost on the way to the dashboard. That the app updated itself
        sends it nowhere: it is a toast on whichever page this opens (launch_toast); nor does a
        bug, a conversion that failed among them: it is the flag on every page (bug)."""
        if self.is_demo():
            return "/panel"
        if not self.notice_said and panel.tool_notice("en", self.tool):
            return "/panel"
        if (self.tool or {}).get("state") != "migrate" and self.import_waits():   # nothing can be imported into it (refuse)
            return "/panel"
        return "/?lang=" + self.lang(q)

    def import_waits(self):
        """Whether the month's import waits for the user (panel.import_waits): where the app
        opens, and the mark beside "Monthly import" on the dashboard (with_view)."""
        st = self.do_status()
        return panel.import_waits(self.root, st)

    def dressed(self, page, lang):
        """A page as it is sent: the launch's toast (launch_toast), the bug flag (panel.bug_flag)
        and the watch for a newer version (panel.update_watch) put into the copy, never into the
        file. The flag is on every page the app serves, so a bug found on one is there on the next."""
        page = self.launch_toast(page, lang)
        html = page.decode("utf-8") if isinstance(page, bytes) else page
        at = html.rfind("</body>")
        if at < 0:
            return page
        return html[:at] + panel.bug_flag(lang, self.bugs, self.base) + panel.update_watch(lang, self.base) + html[at:]

    def launch_toast(self, page, lang):
        """`page` with what the app has to say about its own version in it, as a toast, each
        thing once a launch: "FIRE Toad was updated to 1.7.2." on the first page served after the
        app replaced itself, and, when a newer version is out, where that stands (downloaded,
        being downloaded, not downloaded: panel.update_toast). On whichever page is being sent:
        the dashboard, the panel or the setup. They were lines above the panel's steps, and a
        launch after an update went to the panel to show its line (2026-12-08, the maintainer:
        they have nothing to do with the import, and could not be closed). One toast a page; the
        dashboard's file is not touched: the toast is put into the copy being sent."""
        up = (self.tool or {}).get("updated")
        if up and "updated" not in self.toast_said:
            say = ("updated", panel.t(lang, "upd_done", to=up.get("to")), None)
        else:
            say = panel.update_toast(lang, self.updates_status(), self.base)
        if not say or say[0] in self.toast_said:
            return page
        html = page.decode("utf-8") if isinstance(page, bytes) else page
        at = html.rfind("</body>")
        if at < 0:
            return page
        self.toast_said.add(say[0])
        return html[:at] + panel.toast(lang, say[1], say[2]) + html[at:]

    def dashboard(self):
        for n in rebuild.MAIN_NAMES:
            p = os.path.join(self.root, "dashboards", n)
            if os.path.exists(p):
                self.fresh(p)
                return p
        return None

    def fresh(self, page):
        """The page reads nothing at runtime: its "today" is the day it was built. Opened on a later
        day, it would count ages, the month and what is due from that day (2026-11-16:
        "does the app know the date?"). So the page is rebuilt first when its day is not today's
        — a rebuild changes no data and is the same on any run of the same day. Skipped while
        another writer holds the folder, or when the folder's data is not the shape this app builds.

        Which day a page was built for is rebuild.py's to say (`built_for`), beside the code that
        writes it. This used to look for it here, in the page's first 200,000 characters; since
        1.2.0 the page's words in two languages sit before the day, about 230,000 characters in
        (the user's spending and chequing rows come before it too), so no day was found — and
        "no day" was taken for "nothing to do", silently: from 1.2.0 to 1.3.0 a page was never
        rebuilt for today (found 2026-12-04). A day that cannot be read now means rebuild, and
        is logged; tried once a day, so a page a rebuild cannot give a day is not rebuilt at
        every request.

        Since schema 22 the first page of the day also asks for the day's exchange rates
        (rates.py, at most RATES_WAIT seconds in all), which writes rates.json and the
        register's copy of a balance held in another currency; nothing else. The history stays
        the last update's: the page's net worth moves with the rate, the update's record does not."""
        try:
            built, today = rebuild.built_for(page), clock(self.root)[0].isoformat()
        except (OSError, ValueError):
            return
        # The exchange rates are asked for once a day the app is opened (rates.py; the maintainer,
        # 2026-12-06): a rate that moved rebuilds the page even when it is already today's.
        ask = self.rates_day != today
        if built and built >= today and not ask:
            return
        if not built and self.no_day == today and not ask:
            return
        if self.tool and self.tool.get("state") in ("newer", "migrate"):
            return
        if self.job is not None and not self.job.done.is_set():
            return
        if self.lock.acquire("rebuild"):
            return
        try:
            moved = 0
            if ask:
                self.rates_day = today
                try:
                    _, line, moved = rates.refresh(self.root, timeout=RATES_WAIT, budget=RATES_WAIT)
                    log.info("exchange rates: %s", line)
                except Exception:  # an old rate beats no page
                    log.exception("exchange rates not fetched")
            if built and built >= today and not moved:
                return
            if not built:
                self.no_day = today
                log.warning("the page's day could not be read (%s): rebuilding for %s", os.path.basename(page), today)
            res = rebuild.run(self.root, write=True)
            log.info("page built for %s, rebuilt for %s (%s)", built or "an unknown day", today, "written" if res.get("written") else "unchanged")
        except (Exception, SystemExit):  # an old page beats no page; rebuild.py refuses with SystemExit
            log.exception("rebuild for today failed")
        finally:
            self.lock.release()

    # -- verbs: each one call into the core ---------------------------------------------------
    def start_job(self, verb, write, fn):
        """Run `fn(say)` under the lock in a thread. 409 (as a tuple) when something runs, or when
        the folder's data is not the shape this app builds (refuse)."""
        if self.job is not None and not self.job.done.is_set():
            return None, self.job.verb
        if write and verb != "sync":
            self.refuse()
        held = self.lock.acquire(verb)
        if held:
            return None, held
        job = Job(verb, write)
        self.job = job

        version = (self.tool or {}).get("version")

        def go():
            log.info("%s started (%s)%s", verb, job.id, "" if write else ", a look only")
            try:
                result = fn(job.say)
                # a setup that ended by itself without building is a failure the user has to be
                # able to report: a code, and the line that says why. (An import that writes
                # nothing is often right — nothing new, or a file to name first — and says so.)
                if verb == "setup" and write and isinstance(result, dict) and (
                        result.get("written") is False or result.get("imported") is False):
                    why = next((l.strip() for l in job.lines if "✗" in l), "The run ended without writing anything.")
                    job.report = applog.report(verb, job.id, "STOPPED", why, job.lines, version)
                else:
                    log.info("%s finished (%s)", verb, job.id)
                job.bug = self.after_write(job.id, result)
                job.finish(result=result)
            except BaseException as e:  # a core failure reaches the panel whole, never a dead page
                log.exception("%s failed (%s)", verb, job.id)
                job.say(f"  ✗ {type(e).__name__}: {e}", loud_line=True)
                job.report = applog.report(verb, job.id, type(e).__name__, f"{type(e).__name__}: {e}", job.lines, version)
                self.bug(job.report)
                job.finish(error={"type": type(e).__name__, "text": str(e)})
            finally:
                self.lock.release()
        threading.Thread(target=go, name=f"firetoad-{verb}", daemon=True).start()
        return job, None

    def do_status(self):
        # never reads a PDF: what nothing has read yet is `pending`, read in the background
        return verbs.public(status.run(self.root, read=False))

    def fill_inbox(self):
        """Read, in the background, every file in inbox/ nothing has read yet (identify.fill): the
        page draws at once and asks /api/identified until nothing is pending."""
        threading.Thread(target=identify.fill, args=(self.root,), name="firetoad-identify", daemon=True).start()

    def identified(self):
        pending = [r["name"] for r in identify.inbox(self.root, read=False) if r["pending"]]
        if pending:
            self.fill_inbox()
        return {"pending": len(pending)}

    def do_identify(self, file, choice):
        """The user's answer for one file nothing names: doc:<key>, or ask (take it back)."""
        if not file or not isinstance(choice, str):
            raise ValueError("file and a choice (doc:<key> or ask) are needed")
        r = identify.choose(self.root, str(file), choice)
        log.info("identify %s: %s", r["name"], choice)
        self.look = None                        # a look before the answer no longer holds
        return {k: r[k] for k in ("name", "key", "label", "by")}

    def do_same_account(self, account, choice):
        """Whether an account a broker's file lists is one typed by hand: its key, new, or ask
        (take the answer back). Kept with the file; the import writes it (add_account.py)."""
        if not isinstance(account, str) or not account or not isinstance(choice, str):
            raise ValueError("account and a choice (a typed account's key, new or ask) are needed")
        x = add_account.same_choice(self.root, account, choice)
        self.look = None
        log.info("an account a broker's file lists: %s", choice if choice in ("new", "ask") else "one typed by hand")
        return {"account": x["id"], "choice": choice}

    def do_trash(self, file):
        """Remove, beside a file: it leaves inbox/ for the computer's Trash (trash.py). Not while
        an import or another write is running, here or in another window: an import is reading
        the folder. Returns (result, busy): busy names what is running."""
        if not file:
            raise ValueError("a file is needed")
        if self.job is not None and not self.job.done.is_set():
            return None, self.job.verb
        held = self.lock.acquire("trash")
        if held:
            return None, held
        try:
            res = trash.run(self.root, str(file))
        finally:
            self.lock.release()
        log.info("trash %s: %s", file, "moved" if res.get("trashed") else res.get("why"))
        return res, None

    def do_questions(self):
        return verbs.public(confirm.run(self.root))

    def look_fp(self):
        """What the folder is, for telling whether a look still holds: every file in inbox/ and
        findata/ by its name, size and time. A file added or removed, a balance typed, a rate
        fetched — any of it, and the look is run again."""
        out = []
        for top in ("inbox", "findata"):
            for d, _, fs in os.walk(os.path.join(self.root, top)):
                for f in sorted(fs):
                    if not f.startswith("."):
                        try:
                            st = os.stat(os.path.join(d, f))
                        except OSError:
                            continue
                        out.append((os.path.relpath(os.path.join(d, f), self.root), st.st_size, st.st_mtime_ns))
        return tuple(sorted(out))

    def fresh_look(self):
        """The last look's summary while the folder is still what it looked at, else None. The
        import page says from it what each file adds, or why it cannot be imported."""
        lk = self.look
        if lk and lk["fp"] == self.look_fp() and not (self.job and not self.job.done.is_set()):
            return lk["result"]
        return None

    @staticmethod
    def _balances(balance):
        """{account key: amount} from the page, each a number (update.py --balance)."""
        if not isinstance(balance, dict):
            raise ValueError("balance has to be an object of {account key: amount}")
        out = {}
        for k, v in balance.items():
            try:
                out[str(k)] = round(float(str(v).replace(",", "").replace("$", "").strip()), 2)
            except ValueError:
                raise ValueError(f"{v!r} is not an amount")
        return out

    @staticmethod
    def _sets(answers):
        """{key: answer} from the page, as confirm.py's --set strings."""
        if not isinstance(answers, dict):
            raise ValueError("answers have to be an object of {key: answer}")
        return [f"key:{k}={v}" for k, v in answers.items() if str(v).strip()]

    def do_import(self, write, balance=None):
        """The look (write false), kept with what the folder was; or the import. The questions an
        import leaves stay open: they are answered on the dashboard, beside what they are about
        (asks.placed, 2026-12-30), and until then each entry counts as it was filed.

        `balance` is {account key: amount}: what a banking app shows for an account whose download
        carries no balance, asked beside the file that needs it (update.py h_needs_balance) — the
        chat's --balance. Kept for the write that follows the look (2026-12-14: the app had nowhere
        to say it, and an attached Wealthsimple cash download stopped every import).

        A balance said is added to those said before, never in place of them: one download can
        need two (a cash download's CAD and USD; 2026-12-15, the 1.11.0 test)."""
        if balance is not None:
            self.balance.update(self._balances(balance))
        said = dict(self.balance)
        if write:
            # what the look read is what is written: a file added since was never shown, and is
            # left for the next look (update.py `only`); with no look, the whole folder, as the chat
            only = ((self.look or {}).get("result") or {}).get("seen") if self.look else None
            self.look = None

            def run(say):
                r = verbs.public(update.run(self.root, write=True, say=say, loud=say, leave_unnamed=True, balance=said, only=only))
                if r.get("written"):
                    # said for this import, and written with it; so is where its files were added
                    self.balance, self.via = {}, {}
                return r
            return self.start_job("import", True, run)
        # A look already running is the one the page follows (2026-12-22, testing main 329ba79):
        # the page left while it ran (the dashboard, then Monthly import) or loaded again, and its
        # second look was refused with 409, the page held on "Checking the files…" for good. A
        # look with a balance said is a new look, and waits as any other run.
        job = self.job
        if balance is None and job is not None and not job.done.is_set() and job.verb == "import" and not job.write:
            return job, None
        fp = self.look_fp()

        def look(say):
            r = verbs.public(update.run(self.root, write=False, say=say, loud=say, leave_unnamed=True, balance=said))
            self.look = {"fp": fp, "result": r}
            return r
        return self.start_job("import", False, look)

    def do_month(self, lang, done=False):
        """The month's import as the page shows it now (panel.month): what the page puts in place
        of the one it has, after anything that changed it."""
        return {"html": panel.month(self.base, self.root, self.do_status(), self.do_questions(), self.last_import(),
                                    self.job.public() if self.job else None, lang, self.fresh_look(), self.via, done)}

    def do_answers(self, sets, ok=True):
        """The questions the setup's import left, answered on its last step. With ok, every other
        open item is confirmed as filed (Finish); without, only the answers given."""
        args = self._sets(sets)
        if not args and not ok:
            raise ValueError("nothing to save")
        return self.start_job("answers", True,
                              lambda say: verbs.public(confirm.run(self.root, write=True, ok=bool(ok), sets=args, say=say)))

    def do_confirm(self, keys, answer):
        """One question answered on the dashboard, beside the purchase or the money it is about
        (asks.placed, 2026-12-30). `keys` are the questions the answer goes to: several when the
        same amount moved several times. Every other question stays open. Returns (result, busy)."""
        if not isinstance(keys, list) or not keys or not str(answer or "").strip():
            raise ValueError("a question and an answer are needed")
        sets = self._sets({str(k): str(answer) for k in keys})
        return self._write_now("confirm", f"{len(keys)} question(s) answered",
                               lambda: confirm.run(self.root, write=True, sets=sets))

    def do_refile(self, note, category, write=False):
        """A merchant filed into another category, from a purchase on the dashboard's Spending page
        (confirm.refile, 2026-12-16). Shaped like do_close: without `write` a look only — how many
        purchases move, and how much from which category — and no lock taken; with it, answered
        when merchants.json and every row of it are written and the page rebuilt. `note` is the
        purchase's text: the merchant is the script's to work out. Returns (result, busy)."""
        if not note or not category:
            raise ValueError("a purchase and a category are needed")
        if not write:
            return confirm.refile(self.root, None, str(category), note=str(note)), None
        return self._write_now("refile", f"a merchant filed under {category}",
                               lambda: confirm.refile(self.root, None, str(category), write=True, note=str(note)))

    def do_balance(self, key, amount, asof):
        if not key or amount in (None, ""):
            raise ValueError("key and amount are needed")
        return self.start_job("balance", True,
                              lambda say: verbs.public(balance.run(self.root, str(key), amount, asof=asof or None, write=True, say=say)))

    def do_data(self):
        """What the dashboard is built with, now: rebuild.derive on the folder — what rebuild.py
        writes into the page's file — but the words (STR), which a change never moves (2026-12-16).
        The page takes it after every change it makes (appRefresh) and draws itself again where it
        is, instead of being loaded again. None when the folder's data is not the shape this app
        builds, or a job is writing: the page is then loaded again, as before."""
        if self.tool and self.tool.get("state") in ("newer", "migrate"):
            return None
        if self.job is not None and not self.job.done.is_set():
            return None
        out = rebuild.derive(rebuild.load(self.root))
        out.pop("STR", None)
        return out

    def do_account_state(self):
        return verbs.public(add_account.run(self.root))

    def do_account(self, file, choice):
        """The user's choice for a statement no account has: attach it to a typed account, or a
        new account. Never chosen here (2026-11-29: the user confirms every match)."""
        if not file or not isinstance(choice, str) or not (choice in ("new", "switch") or choice.startswith("attach:")):
            raise ValueError("file and a choice (attach:<key>, new or switch) are needed")
        if choice == "switch":
            # this kind of file is the account's from now on (identify new_format, 2026-12-16)
            return self.start_job("account", True,
                                  lambda say: verbs.public(add_account.switch_format(self.root, os.path.basename(str(file)),
                                                                                     write=True, say=say)))
        return self.start_job("account", True,
                              lambda say: verbs.public(add_account.run(self.root, file=os.path.basename(str(file)), choice=choice,
                                                                       write=True, say=say, then_import=False)))

    def _write_now(self, verb, what, run):
        """One small write the dashboard waits for: `run()` under the lock, answered when it is
        written and the page rebuilt — a second or two — because the page that asked has to know
        whether to keep what it shows. Returns (result, busy): busy names what holds the lock."""
        if self.job is not None and not self.job.done.is_set():
            return None, self.job.verb
        self.refuse()
        held = self.lock.acquire(verb)
        if held:
            return None, held
        try:
            res = run()
        finally:
            self.lock.release()
        log.info("%s: %s", what, "written" if res.get("written") else "refused")
        bug = self.after_write(secrets.token_hex(4), res)
        return dict(res, bug=bug) if bug else res, None      # the flag reads it from the reply (panel.bug_flag)

    def do_skip(self, month, undo=False):
        """Leave a month out of a usual month, or count it again, from the Year page's chart
        (skip_month.py)."""
        if not month:
            raise ValueError("a month is needed")
        return self._write_now("skip", f"skip month {month}",
                               lambda: skip_month.run(self.root, str(month), undo=bool(undo), write=True))

    def do_setting(self, key, value, reset=False):
        """One of the user's numbers, changed from the dashboard (FINANCE.md §8e)."""
        if not key:
            raise ValueError("a setting's key is needed")
        return self._write_now("setting", f"setting {key}",
                               lambda: setting.run(self.root, str(key), value, reset=bool(reset), write=True))

    # An account changed from the dashboard's Accounts page. Without `write` each is a look only —
    # what net worth or the portfolio would do, or the code of why it is refused — and takes no lock.
    def do_close(self, key, date=None, reopen=False, write=False):
        """An account closed or opened again (close_account.py, FINANCE.md §8a)."""
        if not key:
            raise ValueError("an account's key is needed")
        run = lambda: close_account.run(self.root, str(key), date=date or None, reopen=bool(reopen), write=bool(write))
        return self._write_now("close", f"account {key} {'reopened' if reopen else 'closed'}", run) if write else (run(), None)

    def do_not_mine(self, key, write=False):
        """An account a broker's file lists, said to be somebody else's money (not_mine.py)."""
        if not key:
            raise ValueError("an account's key is needed")
        run = lambda: not_mine.run(self.root, str(key), write=bool(write))
        return self._write_now("not mine", f"account {key} not mine", run) if write else (run(), None)

    def do_role(self, key, role, write=False):
        """What an account's money is for (set_role.py): the look is the portfolio, the money set
        aside and the FIRE progress before and after."""
        if not key or not role:
            raise ValueError("an account's key and a purpose are needed")
        run = lambda: set_role.run(self.root, str(key), str(role), write=bool(write))
        return self._write_now("role", f"account {key} purpose {role}", run) if write else (run(), None)

    def do_add_typed(self, body):
        """An account no file shows, typed by the user (typed_account.py)."""
        return self._write_now("add an account", "account typed",
                               lambda: typed_account.add(self.root, body.get("inst"), body.get("name"), body.get("kind"),
                                                         role=body.get("role"), balance=body.get("balance"), write=True))

    def do_remove_typed(self, key, write=False):
        """An account typed by mistake, taken out (typed_account.py)."""
        if not key:
            raise ValueError("an account's key is needed")
        run = lambda: typed_account.remove(self.root, str(key), write=bool(write))
        return self._write_now("remove an account", f"account {key} removed", run) if write else (run(), None)

    def save_inbox(self, parts, under=""):
        """Files dropped on the panel: into inbox/ under their own (base)names. A file already
        there, byte for byte, is said so and not written twice; a different file under the same
        name is refused rather than overwritten. Each is named by what it says — from what is
        kept when the same bytes were read before, else in the background (`pending`: the page
        asks /api/identified until it is read). `under` is the bank whose block on the import page
        they were added to: a file is filed by what it says, and the page says so when it is
        another bank's (panel.place_files)."""
        inbox = os.path.join(self.root, "inbox")
        os.makedirs(inbox, exist_ok=True)
        out = []
        for name, data in parts:
            name = safe_name(name)
            if not name:
                out.append({"name": name, "state": "refused", "code": "name", "why": "no usable filename"}); continue
            if not identify.accepted(name):
                # a kind nothing here reads never reaches inbox/ (identify.ACCEPTS); `code` is for
                # the page to say it in the user's language
                out.append({"name": name, "state": "refused", "code": "format",
                            "why": "not a kind of file FIRE Toad reads (PDF, CSV or OFX)"}); continue
            dest = os.path.join(inbox, name)
            if os.path.exists(dest):
                if open(dest, "rb").read() == data:
                    out.append({"name": name, "state": "already there", "label": identify.identify(self.root, dest, read=False)["label"]}); continue
                out.append({"name": name, "state": "refused", "code": "same_name",
                            "why": "a different file of that name is already in inbox"}); continue
            with open(dest, "wb") as fh:
                fh.write(data)
            self.via[name] = under
            r = identify.identify(self.root, dest, read=False)
            out.append({"name": name, "state": "saved", "label": r["label"], "pending": r["pending"],
                        "note": None if r["label"] or r["pending"] else r["why"]})
        log.info("inbox: %s", [(o["name"], o["state"]) for o in out])
        if any(o.get("pending") for o in out):
            self.fill_inbox()
        return out

    def open_log(self):
        """The app's log, shown in the file manager: a fixed command, the log's own path, no shell."""
        p = applog.log_path()
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", p] if os.path.exists(p) else ["open", os.path.dirname(p)])
        elif sys.platform.startswith("win"):
            os.startfile(os.path.dirname(p))  # noqa: S606  (Windows only)
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(p)])
        return {"log": applog.shown_path()}

    def do_ai(self, body):
        """AI assist from the Settings page: a service by name, and its key when it needs one.
        The address and the model are the tool's (ai.PROVIDERS); Ollama's model is one installed
        here. Never answers with the key."""
        svc = (body.get("service") or "").strip()
        if svc not in ai.SHOWN:
            raise ValueError(f"unknown service {svc!r}")
        key = (body.get("key") or "").strip() or None
        if ai.PROVIDERS[svc]["key"] and not key and not (ai.settings(self.root).get("provider") == svc and ai.key_stored(self.root, svc)):
            raise ValueError("paste a key first")
        ai.turn_on(self.root, svc, key=key, model=(body.get("model") or "").strip() or None)
        log.info("ai: %s chosen%s", svc, ", key stored" if key else "")
        return ai.status(self.root)

    def do_ai_off(self):
        ai.turn_off(self.root)
        log.info("ai: off, key deleted")
        return ai.status(self.root)

    def do_ai_decline(self):
        ai.decline(self.root)
        return ai.status(self.root)

    def do_ai_suggest(self):
        """The open merchants with no suggestion, asked once (AI assist turned on mid-categorizing)."""
        return self.start_job("suggest", True, lambda say: ai.suggest_open(self.root, say=say))

    # -- Check for new versions (2026-11-28): off unless turned on; once a day, at start --------
    def version(self):
        """This app's version: app.py's view of it, else the one the running tool's template carries."""
        v = (self.tool or {}).get("version")
        if v:
            return v
        try:
            t = open(layout.template("dashboards", "finance_dashboard.html"), encoding="utf-8").read()
            m = re.search(r'const VERSION = "([^"]+)"', t)
            return m.group(1) if m else None
        except OSError:
            return None

    def check_updates(self):
        """The day's check when it is on and has not run today; a failure is logged, never raised."""
        try:
            with self._check_lock:
                if updates.due(self.root):
                    updates.check(self.root, self.version())
                    log.info("updates: checked (newest %s)", updates.settings(self.root).get("latest"))
            st = updates.status(self.root, self.version())
            # the packaged app downloads a newer version for the next launch (selfupdate.py),
            # in its own thread: a 26 MB download never holds a request
            if st["newer"] and not st["staged"] and "stage" in self.tool_hooks and not getattr(self, "_staging", False):
                self._staging = True

                def go():
                    try:
                        ok = self.tool_hooks["stage"](st["latest"])
                        log.info("updates: %s %s", "downloaded and checked" if ok else "could not download", st["latest"])
                    except Exception:  # noqa: BLE001
                        log.exception("updates: download failed")
                    finally:
                        self._staging = False
                threading.Thread(target=go, name="firetoad-stage", daemon=True).start()
        except Exception:  # noqa: BLE001  the app works the same without it
            log.exception("updates: check failed")

    def start_check(self):
        """check_updates in the background, so a slow network never holds a page: at launch
        (serve), and on a later day when the window is come back to (came_back)."""
        self.looked, self._checking = updates._today(), True

        def go():
            try:
                self.check_updates()
            finally:
                self._checking = False
        threading.Thread(target=go, name="firetoad-updates", daemon=True).start()

    def came_back(self, lang):
        """A page opened, or the window come back to (panel.update_watch): the day's check when it
        has not run today. It ran at launch only, so an app left open for a week never heard of
        a new version (2026-12-30). Never on a timer: the day's count says the app was used that
        day. `wait` says the check or the download is still running, and the page asks again.
        `toast` is then what a newer version has to say, as panel.toast draws it, each thing once
        a launch (launch_toast)."""
        if self.looked != updates._today() and updates.due(self.root):
            self.start_check()
        if self._checking or getattr(self, "_staging", False):
            return {"wait": True, "toast": None}
        say = panel.update_toast(lang, self.updates_status(), self.base)
        if not say or say[0] in self.toast_said:
            return {"wait": False, "toast": None}
        self.toast_said.add(say[0])
        return {"wait": False, "toast": panel.toast(lang, say[1], say[2])}

    def do_updates(self, body):
        if "auto" in body:
            updates.set_auto(self.root, bool(body["auto"]))
            log.info("updates: automatic updates %s", "on" if body["auto"] else "off")
        elif "count" in body:
            updates.set_count(self.root, bool(body["count"]))
            log.info("updates: counting %s", "on" if body["count"] else "off")
        elif body.get("keepOff"):
            updates.keep_off(self.root)     # a 1.2.1 no, kept (updates.waiting)
            log.info("updates: both kept off")
        elif body.get("check"):
            # Check for Updates (Settings → Software Update): GitHub only, now; with automatic
            # updates on, a newer version found this way starts downloading as the day's would
            st = updates.check_now(self.root, self.version())
            log.info("updates: checked by hand (%s)", f"newest {st.get('latest')}" if st.get("reached") else "GitHub not reached")
            if st.get("newer"):    # Software Update says what comes of it: not said again by came_back
                self.toast_said |= {f"{k}:{st['latest']}" for k in ("staged", "failed", "new")}
            if st.get("auto"):
                self.check_updates()
            return self.updates_status()
        elif body.get("install"):
            return self.install_now()
        else:
            raise ValueError("nothing to change")
        if body.get("auto") or body.get("count"):
            self.check_updates()
        return self.updates_status()

    def updates_status(self):
        """updates.status, and whether this copy can update itself (the packaged app)."""
        return {**updates.status(self.root, self.version()),
                "canSelf": "stage" in self.tool_hooks and "relaunch" in self.tool_hooks,
                "downloading": bool(getattr(self, "_staging", False)),   # said while it runs (2026-12-01)
                "installing": bool(getattr(self, "_install_after", False))}

    def install_now(self):
        """Update Now (2026-12-06), as on an iPhone: the newest version, downloaded and
        checked (selfupdate.stage) unless it already is, then this app quits and opens again, and
        the launch installs it (app.py install_waiting). An import or a save that is writing is
        let finish first. Only the packaged app in a folder it may write to."""
        if "stage" not in self.tool_hooks or "relaunch" not in self.tool_hooks:
            raise ValueError("this copy of FIRE Toad cannot update itself; download the new version from the website")
        st = updates.status(self.root, self.version())
        if not st["newer"]:
            raise ValueError("there is no newer version to install")
        self._install_after = True
        log.info("updates: Update Now to %s", st["latest"])
        if st["staged"]:
            threading.Thread(target=self._relaunch_when_idle, name="firetoad-relaunch", daemon=True).start()
        elif not getattr(self, "_staging", False):
            self._staging = True
            latest = st["latest"]

            def go():
                ok = False
                try:
                    ok = self.tool_hooks["stage"](latest)
                    log.info("updates: %s %s", "downloaded and checked" if ok else "could not download", latest)
                except Exception:  # noqa: BLE001
                    log.exception("updates: download failed")
                finally:
                    self._staging = False
                if ok:
                    self._relaunch_when_idle()
                else:
                    self._install_after = False
            threading.Thread(target=go, name="firetoad-stage", daemon=True).start()
        else:   # the day's download is already running (check_updates): wait for it, then relaunch
            threading.Thread(target=self._relaunch_after_download, name="firetoad-relaunch", daemon=True).start()
        return self.updates_status()

    def _relaunch_after_download(self):
        while getattr(self, "_staging", False):
            time.sleep(0.5)
        if updates.status(self.root, self.version())["staged"]:
            self._relaunch_when_idle()
        else:
            self._install_after = False

    def _relaunch_when_idle(self):
        """Quit and open again once nothing is being written: the new launch installs the waiting copy."""
        while self.busy():
            time.sleep(0.5)
        try:
            self.tool_hooks["relaunch"]()
        except Exception:  # noqa: BLE001
            log.exception("updates: could not open the app again")
            self._install_after = False
            return
        log.info("updates: quitting to install the new version")
        threading.Thread(target=self.httpd.shutdown, daemon=True).start()

    def lang(self, q=None):
        """The panel's language: ?lang= on the request (remembered in .firetoad/settings.json as
        the user's choice), then the one rule, `languages.choose`: the choice, else the
        system's."""
        want = (q or {}).get("lang", [None])[0]
        sp = os.path.join(layout.state_dir(self.root), "settings.json")
        try:
            allset = json.load(open(sp, encoding="utf-8"))
        except (OSError, ValueError):
            allset = {}
        if languages.known(want) and allset.get("lang") != want:
            allset["lang"] = want
            os.makedirs(os.path.dirname(sp), exist_ok=True)
            json.dump(allset, open(sp, "w", encoding="utf-8"), indent=2)
        return languages.choose(allset.get("lang"))

    def is_demo(self):
        return wizard.is_demo(self.root)

    def do_setup_state(self):
        return verbs.public(wizard.state(self.root))

    # The setup's Skip (1.3.0; 2026-12-02): the
    # dashboard of a folder not set up yet — empty, with Settings and the version — and the app
    # opens on it from then on, until "Set up" on the dashboard (/panel?setup=1) brings the setup
    # back. Remembered in .firetoad/settings.json under "setup"; findata/ is not touched.
    def _settings_file(self):
        return os.path.join(layout.state_dir(self.root), "settings.json")

    def setup_skipped(self):
        try:
            return bool((json.load(open(self._settings_file(), encoding="utf-8")).get("setup") or {}).get("skipped"))
        except (OSError, ValueError, AttributeError):
            return False

    def do_setup_skip(self, skip=True):
        sp = self._settings_file()
        try:
            allset = json.load(open(sp, encoding="utf-8"))
        except (OSError, ValueError):
            allset = {}
        if skip:
            allset["setup"] = {"skipped": clock(self.root)[0].isoformat()}
        else:
            allset.pop("setup", None)
        os.makedirs(os.path.dirname(sp), exist_ok=True)
        tmp = sp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(allset, fh, indent=2, ensure_ascii=False)
        layout.replace(tmp, sp)
        if skip and not self.dashboard():
            busy = self.lock.acquire("rebuild")
            if busy:
                raise ValueError(f"{busy} is running; wait for it")
            try:
                rebuild.run(self.root, write=True)     # an empty register, in memory (rebuild.blank)
            finally:
                self.lock.release()
        log.info("setup %s", "skipped" if skip else "asked for again")
        return {"skipped": skip}

    # Where the reader was on the dashboard — the page, the month, the sidebar folded, the ages on
    # Drawdown (2026-12-18). The page keeps it in its address and in the browser's storage, and a
    # browser keeps that storage per address: the app takes a free port at every launch, so every
    # launch was a new address and opened on Home. So the app keeps it, under "view" in
    # .firetoad/settings.json, as the page wrote it (its own "#…" string, without the #), and puts
    # it into the dashboard as it is sent (with_view). Not data: findata/ is not touched.
    VIEW = re.compile(r"[A-Za-z0-9_.~*'()!%=&-]{0,4000}")

    def view(self):
        try:
            with open(self._settings_file(), encoding="utf-8") as fh:
                v = json.load(fh).get("view")
        except (OSError, ValueError, AttributeError):
            return ""
        return v if isinstance(v, str) and self.VIEW.fullmatch(v) else ""

    def do_view(self, view):
        if not isinstance(view, str) or not self.VIEW.fullmatch(view):
            raise ValueError("view must be the page's own address state, at most 4000 characters")
        if view == self.view():
            return {"view": view}
        sp = self._settings_file()
        try:
            with open(sp, encoding="utf-8") as fh:
                allset = json.load(fh)
        except (OSError, ValueError):
            allset = {}
        allset["view"] = view
        os.makedirs(os.path.dirname(sp), exist_ok=True)
        tmp = sp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(allset, fh, indent=2, ensure_ascii=False)
        layout.replace(tmp, sp)
        return {"view": view}

    def with_view(self, page):
        """The dashboard as it is sent, with the view kept last time before its first script, and
        whether the month's import waits (import_waits), which marks "Monthly import"."""
        html = page.decode("utf-8") if isinstance(page, bytes) else page
        at = html.find("<script")
        v = self.view()
        try:
            due = self.import_waits()
        except Exception:                       # the mark is a hint: a folder it cannot read has none
            log.exception("import_waits")
            due = False
        if at < 0 or not (v or due):
            return page
        said = ("window.FIRETOAD_VIEW = " + json.dumps(v) + ";" if v else "") + ("window.FIRETOAD_DUE = true;" if due else "")
        return html[:at] + "<script>" + said + "</script>\n" + html[at:]

    def do_setup(self, answers):
        if not isinstance(answers, dict):
            raise ValueError("answers has to be an object")
        return self.start_job("setup", True, lambda say: verbs.public(wizard.apply(self.root, answers, write=True, say=say)))

    def do_sync(self):
        """The folder's copy of the tool refreshed from the app's, then the state re-read."""
        if "refresh" not in self.tool_hooks:
            raise ValueError("this server was started without an app copy to refresh from")

        def go(say):
            rc, out = self.tool_hooks["refresh"]()
            for l in out.splitlines():
                say(l)
            self.tool = self.tool_hooks["state"]()
            return {"rc_sync": rc, "tool": self.tool}
        return self.start_job("sync", True, go)

    def last_import(self):
        try:
            recs = json.load(open(os.path.join(self.root, "findata", "history", "imports.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return None
        recs = recs.get("imports") if isinstance(recs, dict) else recs
        return recs[-1] if recs else None

    def busy(self):
        """The verb writing right now, or None: what the app's window asks about before it
        quits (appwindow.py). A dry run writes nothing and is not counted."""
        job = self.job
        return job.verb if job is not None and job.write and not job.done.is_set() else None

    def idle_watch(self, idle_exit=IDLE_EXIT):
        while True:
            time.sleep(PING_EVERY)
            busy = self.job is not None and not self.job.done.is_set()
            if not busy and time.monotonic() - self.last_ping > idle_exit:
                log.info("no ping for %ss; exiting", idle_exit)
                threading.Thread(target=self.httpd.shutdown, daemon=True).start()
                return


def safe_name(name):
    """A dropped file's name as a bare basename: no path, no leading dot, no control characters."""
    n = os.path.basename((name or "").replace("\\", "/")).strip()
    n = re.sub(r"[\x00-\x1f\x7f]", "", n)
    if not n or n.startswith(".") or n in ("README.txt",):
        return ""
    return n[:180]


def multipart(ctype, body):
    """[(filename, bytes)] for the file parts and {field: text} for the rest of a form."""
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + ctype.encode("latin-1") + b"\r\nMIME-Version: 1.0\r\n\r\n" + body)
    files, fields = [], {}
    if not msg.is_multipart():
        raise ValueError("expected multipart/form-data")
    for part in msg.iter_parts():
        fn = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if fn:
            files.append((fn, payload))
        else:
            fields[part.get_param("name", header="content-disposition") or ""] = payload.decode("utf-8", "replace")
    return files, fields


# ---------------------------------------------------------------- HTTP
PAGES = {"/": "page_dash", "/open": "page_dash", "/panel": "page_panel"}     # the pages, and each one's name (strings.py)


class Refused(Exception):
    """A write the folder's data does not allow (App.refuse); `state` is why (app.py tool_state)."""
    def __init__(self, state):
        super().__init__(state)
        self.state = state


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "FIRE-Toad/1"
    app = None  # set by serve()

    def log_message(self, fmt, *args):   # the access log is noise; failures are logged by the app
        pass

    # -- plumbing
    def _route(self):
        """(path under the token, query) — or None when the token is missing or wrong."""
        u = urllib.parse.urlsplit(self.path)
        base = self.app.base
        if u.path == base or u.path.startswith(base + "/"):
            return u.path[len(base):] or "/", urllib.parse.parse_qs(u.query)
        return None, None

    def _origin_ok(self):
        o = self.headers.get("Origin")
        return o is None or o == f"http://127.0.0.1:{self.app.port}"

    def _send(self, code, body, ctype="text/html; charset=utf-8", extra=()):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, code, ok, payload, t0):
        body = {"ok": ok, ("data" if ok else "error"): payload, "took": round(time.monotonic() - t0, 3)}
        self._send(code, json.dumps(body, ensure_ascii=False), "application/json; charset=utf-8")

    def _not_found(self):
        self._send(404, "<!doctype html><title>404</title><p>Not found.", "text/html; charset=utf-8")

    def _body(self):
        """A JSON object, or, for multipart/form-data, {"files": [(name, bytes)], "fields": {...}}."""
        n = int(self.headers.get("Content-Length") or 0)
        ctype = self.headers.get("Content-Type") or ""
        if ctype.startswith("multipart/form-data"):
            if n > MAX_UPLOAD:
                raise ValueError("upload too large")
            files, fields = multipart(ctype, self.rfile.read(n) if n else b"")
            return {"files": files, "fields": fields}
        if n > MAX_BODY:
            raise ValueError("request too large")
        raw = self.rfile.read(n) if n else b""
        if not raw:
            return {}
        obj = json.loads(raw.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("the body has to be a JSON object")
        return obj

    # -- GET
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        app = self.app
        path, q = self._route()
        if path is None:
            return self._not_found()
        app.last_ping = time.monotonic()
        t0 = time.monotonic()
        try:
            if path == "/":
                # a folder just made: the setup is the way in, unless the user skipped it (1.3.0) —
                # its empty dashboard is built since then (rebuild.blank), so "nothing built" alone
                # no longer says the folder is not set up
                if rebuild.blank(app.root) and not app.setup_skipped():
                    return self._send(302, b"", extra=(("Location", app.base + "/panel"),))
                p = app.dashboard()
                if not p:   # nothing built yet: the setup is the way in
                    return self._send(302, b"", extra=(("Location", app.base + "/panel"),))
                # The page is opened in the app's one choice of language: an address without it
                # (a link from the panel, a bookmark) is sent on with it, the #section kept by the
                # browser. The page never has the choice built in (DESIGN.md §5b″).
                if not languages.known(q.get("lang", [None])[0]):
                    return self._send(302, b"", extra=(("Location", app.base + "/?lang=" + app.lang(q)),))
                return self._send(200, app.dressed(app.with_view(open(p, "rb").read()), q["lang"][0]))
            if path == "/open":
                try:
                    to = app.opens_on(q)
                except (Exception, SystemExit) as e:  # noqa: BLE001  the window's first page: the dashboard, with the flag
                    if not app.dashboard():
                        raise
                    log.exception("GET %s", path)
                    self._broke(e)
                    to = "/?lang=" + app.lang(q)
                return self._send(302, b"", extra=(("Location", app.base + to),))
            if path == "/panel" and app.is_demo():
                if q.get("setup", [""])[0] == "1":
                    app.do_setup_skip(False)
                elif app.setup_skipped() and app.dashboard():
                    return self._send(302, b"", extra=(("Location", app.base + "/?lang=" + app.lang(q)),))
                app.notice_said = True
                lang = app.lang(q)
                return self._send(200, app.dressed(panel.render_setup(app.base, app.root, app.do_setup_state(),
                                                                           app.job.public() if app.job else None, app.tool, lang), lang),
                                  extra=[("Content-Security-Policy",
                                          "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                                          "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")])
            if path == "/panel":
                app.notice_said = True
                lang = app.lang(q)
                page = panel.render(app.base, app.root, app.do_status(), app.do_questions(),
                                    app.last_import(), app.job.public() if app.job else None,
                                    app.lock.holder(), app.tool, lang,
                                    first=(q.get("first", [""])[0] == "1"), look=app.fresh_look(), via=app.via)
                return self._send(200, app.dressed(page, lang),
                                  extra=[("Content-Security-Policy",
                                          "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                                          "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")])
            if path == "/api/ping":
                return self._json(200, True, {"job": app.job.public() if app.job else None}, t0)
            if path == "/api/status":
                return self._json(200, True, app.do_status(), t0)
            if path == "/api/questions":
                return self._json(200, True, app.do_questions(), t0)
            if path == "/api/month":
                return self._json(200, True, app.do_month(app.lang(q), q.get("done", [""])[0] == "1"), t0)
            if path == "/api/job":
                return self._json(200, True, app.job.public() if app.job else None, t0)
            if path == "/api/data":
                data = app.do_data()
                if data is None:
                    return self._json(409, False, {"type": "Busy", "text": "the page is loaded again instead"}, t0)
                return self._json(200, True, data, t0)
            if path == "/api/ai":
                return self._json(200, True, ai.status(app.root), t0)
            if path == "/api/updates":
                return self._json(200, True, app.updates_status(), t0)
            if path == "/api/setup":
                return self._json(200, True, app.do_setup_state(), t0)
            if path == "/api/account":
                return self._json(200, True, app.do_account_state(), t0)
            if path == "/api/account/kinds":
                return self._json(200, True, typed_account.choices(), t0)
            if path == "/api/identified":
                return self._json(200, True, app.identified(), t0)
            if path == "/api/events":
                return self._events()
            return self._not_found()
        except (Exception, SystemExit) as e:  # noqa: BLE001  one page, one error, never a dead socket
            log.exception("GET %s", path)
            err = self._broke(e)
            if path in PAGES:       # a page answers with a page (issues 127, 291)
                lang = app.lang(q)
                return self._send(500, app.dressed(panel.broke_page(lang, app.base, PAGES[path]), lang))
            return self._json(500, False, err, t0)

    def _events(self):
        job = self.app.job
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if job is None:
            self.wfile.write(b"event: done\ndata: {}\n\n"); self.wfile.flush(); return
        q = job.follow()
        try:
            while True:
                try:
                    kind, text = q.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n"); self.wfile.flush(); continue
                if kind == "done":
                    self.wfile.write(("event: done\ndata: " + json.dumps(job.public(), ensure_ascii=False) + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                    return
                self.wfile.write(("event: line\ndata: " + json.dumps(text, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return

    # -- POST
    def _wrote(self, answer, write, t0):
        """The answer to one of App's small writes (_write_now), or to the look before it: busy is
        a 409, a write refused is a 400 with its reason and code, anything else is the result."""
        res, busy = answer
        if busy:
            return self._json(409, False, {"type": "Busy", "text": f"{busy} is running; wait for it", "verb": busy}, t0)
        if write and not res.get("written"):
            why = next((l.strip().lstrip("✗ ").strip() for l in res["lines"] if "✗" in l), "not written")
            return self._json(400, False, {"type": "BadRequest", "text": why, "refused": res.get("refused"),
                                           "tied": res.get("tied"), "taken": res.get("taken")}, t0)
        return self._json(200, True, verbs.public(res), t0)

    def do_POST(self):
        app = self.app
        path, q = self._route()
        if path is None:
            return self._not_found()
        t0 = time.monotonic()
        if not self._origin_ok():
            return self._json(403, False, {"type": "Origin", "text": "not this server's page"}, t0)
        app.last_ping = time.monotonic()
        try:
            body = self._body()
            if path == "/api/import":
                job, busy = app.do_import(body.get("write", False), body.get("balance"))
            elif path == "/api/answers":
                job, busy = app.do_answers(body.get("set") or {}, body.get("ok", True))
            elif path == "/api/confirm":
                return self._wrote(app.do_confirm(body.get("keys"), body.get("answer")), True, t0)
            elif path == "/api/refile":
                res, busy = app.do_refile(body.get("note"), body.get("category"), body.get("write", False))
                if busy:
                    return self._json(409, False, {"type": "Busy", "text": f"{busy} is running; wait for it", "verb": busy}, t0)
                if res["rc"] == 1 or (body.get("write") and not res.get("written")):    # 2: written, its rebuild said
                    why = next((l.strip().lstrip("✗ ").strip() for l in res["lines"] if "✗" in l), "not written")
                    return self._json(400, False, {"type": "BadRequest", "text": why}, t0)
                return self._json(200, True, verbs.public(res), t0)
            elif path == "/api/balance":
                job, busy = app.do_balance(body.get("key"), body.get("amount"), body.get("asof"))
            elif path == "/api/account":
                job, busy = app.do_account(body.get("file"), body.get("choice"))
            elif path == "/api/setting":
                return self._wrote(app.do_setting(body.get("key"), body.get("value"), body.get("reset", False)), True, t0)
            elif path == "/api/month/skip":
                return self._wrote(app.do_skip(body.get("month"), body.get("undo", False)), True, t0)
            elif path == "/api/account/close":
                return self._wrote(app.do_close(body.get("key"), body.get("date"), body.get("reopen", False),
                                                body.get("write", False)), body.get("write"), t0)
            elif path == "/api/account/notmine":
                return self._wrote(app.do_not_mine(body.get("key"), body.get("write", False)), body.get("write"), t0)
            elif path == "/api/account/role":
                return self._wrote(app.do_role(body.get("key"), body.get("role"), body.get("write", False)), body.get("write"), t0)
            elif path == "/api/account/add":
                return self._wrote(app.do_add_typed(body), True, t0)
            elif path == "/api/account/remove":
                return self._wrote(app.do_remove_typed(body.get("key"), body.get("write", False)), body.get("write"), t0)
            elif path == "/api/view":
                return self._json(200, True, app.do_view(body.get("view")), t0)
            elif path == "/api/lang":
                if not languages.known(body.get("lang")):
                    raise ValueError("lang must be one of " + ", ".join(languages.CODES))
                return self._json(200, True, {"lang": app.lang({"lang": [body["lang"]]})}, t0)
            elif path == "/api/inbox":
                # each file with what became of it in the page's words (panel.upload_said)
                lang = app.lang(q)
                return self._json(200, True, [dict(f, said=panel.upload_said(lang, f)) for f in app.save_inbox(body.get("files") or [], q.get("under", [""])[0])], t0)
            elif path == "/api/identify":
                if "account" in body:
                    return self._json(200, True, app.do_same_account(body["account"], body.get("choice")), t0)
                return self._json(200, True, app.do_identify(body.get("file"), body.get("choice")), t0)
            elif path == "/api/trash":
                res, busy = app.do_trash(body.get("file"))
                if busy:
                    return self._json(409, False, {"type": "Busy", "text": f"{busy} is running; wait for it", "verb": busy,
                                                   "said": panel.busy_said(app.lang(q), busy)}, t0)
                if not res.get("trashed"):
                    why = next((l.strip().lstrip("✗ ").strip() for l in res["lines"] if "✗" in l), "not removed")
                    return self._json(400, False, {"type": "BadRequest", "text": why, "why": res.get("why")}, t0)
                return self._json(200, True, verbs.public(res), t0)
            elif path == "/api/open-log":
                return self._json(200, True, app.open_log(), t0)
            elif path == "/api/convert":
                res, busy = app.do_convert()
                if not busy:
                    return self._json(200, True, res, t0)
            elif path == "/api/sync":
                job, busy = app.do_sync()
            elif path == "/api/setup":
                job, busy = app.do_setup(body.get("answers") or {})
            elif path == "/api/setup/skip":
                return self._json(200, True, app.do_setup_skip(), t0)
            elif path == "/api/ai":
                return self._json(200, True, app.do_ai(body), t0)
            elif path == "/api/ai/off":
                return self._json(200, True, app.do_ai_off(), t0)
            elif path == "/api/ai/decline":
                return self._json(200, True, app.do_ai_decline(), t0)
            elif path == "/api/ai/suggest":
                job, busy = app.do_ai_suggest()
            elif path == "/api/updates":
                return self._json(200, True, app.came_back(app.lang(q)) if body.get("back") else app.do_updates(body), t0)
            else:
                return self._not_found()
            if busy:
                # `said`: the same, in the app's language, for the page (panel.busy_said)
                return self._json(409, False, {"type": "Busy", "text": f"{busy} is running; wait for it", "verb": busy,
                                               "said": panel.busy_said(app.lang(), busy)}, t0)
            return self._json(202, True, job.public(), t0)
        except Refused as e:
            said = panel.refused_said(app.lang(q), e.state, app.root, app.tool)
            return self._json(409, False, {"type": "Refused", "text": said, "said": said}, t0)
        except ValueError as e:
            return self._json(400, False, {"type": "BadRequest", "text": str(e)}, t0)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            log.exception("POST %s", path)
            return self._json(500, False, self._broke(e), t0)

    def _broke(self, e):
        """A request that raised: its error, with a report kept as a bug (App.bug) and sent back,
        so the page that asked raises the flag at once."""
        rep = applog.report("api", secrets.token_hex(4), type(e).__name__, f"{type(e).__name__}: {e}",
                            version=(self.app.tool or {}).get("version"))
        self.app.bug(rep)
        return {"type": type(e).__name__, "text": str(e), "report": rep}


def serve(root, port=0, token=None, ready=None, tool=None, tool_hooks=None, idle_exit=IDLE_EXIT):
    """Start the server on 127.0.0.1:<port> (0 = a free one) and block until it exits. `ready`,
    when given, is called with (url, app) once the socket is bound: `url` is the panel's address,
    which a bare run prints; app.py opens the browser at app.open_url instead, the entry that
    goes to the panel or the dashboard. `tool` and `tool_hooks` are app.py's view of the folder's
    tool copy (None when bare). `idle_exit` is how long the server waits without a ping before it
    exits; None when the app's own window is the client and closing it is how the app quits."""
    app = App(root, token, tool, tool_hooks)
    handler = type("Handler", (Handler,), {"app": app})
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    httpd.daemon_threads = True
    app.httpd, app.port = httpd, httpd.server_address[1]
    url = f"http://127.0.0.1:{app.port}{app.base}/panel"
    log.info("serving %s on %s", app.root, url)
    if idle_exit:
        threading.Thread(target=app.idle_watch, args=(idle_exit,), name="firetoad-idle", daemon=True).start()
    app.start_check()    # the day's update check, when it is on (updates.py)
    # the files already in inbox/ are read now, in the background, so the panel finds them named
    app.fill_inbox()
    if ready:
        ready(url, app)
    try:
        httpd.serve_forever(poll_interval=0.5)
    finally:
        httpd.server_close()
        app.lock.release()
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--port", type=int, default=0, help="0 picks a free port")
    a = ap.parse_args(argv)
    root = fetch.find_root(a.root)
    if not root:
        print("✗ no workspace here (looked upward for findata/ and dashboards/)")
        return 2
    return serve(root, a.port, ready=lambda url, app: print(f"  FIRE Toad is at {url}", flush=True))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
