"""layout.py — where each findata file lives (schema 6): three folders, one per layer.

CLAUDE.md's information model has five layers. Two already had folders of their own — the
evidence in inbox/ and archive/, the derived pages in dashboards/ — and the middle three sat
together in one flat findata/. Now each has its folder, named by the layer, and the one rule
that decides where a file goes is who writes it:

    findata/register/   the user's declarations — accounts, profile, funds, plan, rules,
                        merchants, tasks. Written by setup or out loud; edited with a reason.
    findata/ledgers/    the facts the import writes — every ledger CSV, spending.csv,
                        statements.csv (one row per statement or download, schema 20), the
                        broker's exports, banks.json, foreign.json, rates.json, prices.json
                        and returns.json (the exchange rates, the benchmark's prices and a
                        century of yearly returns, the facts fetched rather than dropped).
                        Appended, every row tagged with its statement.
    findata/history/    what each update left behind — imports, decisions, filings, the two
                        history files. One record per update, never edited.

Every script asks this module for a path and names the file bare — `path(root, "funds.json")`
— so the register's `ledger` and `documents[].into` fields stay bare filenames too. A name no
list claims is a ledger: the ledger CSVs are named in accounts.json, not here.

The folder is still called findata/: iCloud for Windows excludes any folder named `data`.
"""
import json
import os
import sys
import time

# The app's own files in a workspace — its settings, its log, the screenshots it read, a model's
# cache. Not data, and ignored by git. The folder carried the product's first name (`.jade`)
# until 1.0.5.
STATE, STATE_WAS = ".firetoad", ".jade"


def replace(tmp, dest):
    """os.replace(tmp, dest) — the one way the tool puts a finished file in place of the old one.
    On Windows a file that another thread or program has open for reading cannot be replaced at
    that moment, and os.replace raises PermissionError where a Mac never would (the Settings page
    reading settings.json while a download writes it, 2026-12-12). So there it is tried again for
    up to two seconds; anything else, and the last failure, is raised as it is."""
    for attempt in range(40):
        try:
            os.replace(tmp, dest)
            return
        except PermissionError:
            if not sys.platform.startswith("win") or attempt == 39:
                raise
            time.sleep(0.05)


def tool_dir():
    """The tool that is running: the folder holding the .claude/ these scripts are in (a clone of
    the repository, the packaged app's _MEIPASS, the native app's bundle). Its scripts, templates/
    and tools/ are what runs; a workspace is read only for its data (2026-12-12). In a clone, and
    in a workspace the chat runs in, the two are the same folder. A workspace's own copy of the
    tool is the chat's, and the app never reads it. Found by the folder's name, never by counting
    parents (CLAUDE.md, the hook.py incident)."""
    d = os.path.dirname(os.path.abspath(__file__))
    while os.path.basename(d) != ".claude":
        up = os.path.dirname(d)
        if up == d:
            raise RuntimeError(f"{__file__} is not inside a .claude folder; no tool to read")
        d = up
    return os.path.dirname(d)


def template(*parts):
    """A file of the running tool's templates/: template("dashboards", "strings.json")."""
    return os.path.join(tool_dir(), "templates", *parts)


def state_dir(root):
    """<root>/.firetoad. A workspace that still has the folder under its old name has it renamed
    here, once, the first time anything asks; if that cannot be done the old one goes on being
    used, so nothing in it is lost. The folder is not created: the caller that writes makes it."""
    new, old = os.path.join(root, STATE), os.path.join(root, STATE_WAS)
    if not os.path.exists(new) and os.path.isdir(old):
        try:
            os.rename(old, new)
        except OSError:
            return old
    return new


REGISTER = ("accounts.json", "profile.json", "funds.json", "plan.json", "rules.json",
            "merchants.json", "senders.json", "tasks.json", "setup-answers.json")
HISTORY = ("imports.json", "decisions.json", "filings.json", "investment_history.json",
           "networth_history.json")
FOLDERS = ("register", "ledgers", "history")
# A ledger's columns, said once: setup wrote its own shorter list, without `type` and `label`, so
# every row the first import typed in a new chequing ledger was unreadable (2026-10-29).
LEDGER_COLS = ["date", "description", "amount", "balance", "statement", "type", "label"]


def layer(name):
    base = os.path.basename(name)
    if base in REGISTER:
        return "register"
    if base in HISTORY:
        return "history"
    return "ledgers"


def rel(name):
    """'funds.json' -> 'findata/register/funds.json'. A name that already carries a folder is
    left alone."""
    if "/" in name:
        return name if name.startswith("findata/") else "findata/" + name
    return f"findata/{layer(name)}/{name}"


def path(root, name):
    """The file's path in a workspace. A workspace not yet moved to schema 6 keeps its files
    flat; until migrate_5to6 runs, the flat file is what exists, so it is what is returned."""
    p = os.path.join(root, *rel(name).split("/"))
    if not os.path.exists(p):
        flat = os.path.join(root, "findata", os.path.basename(name))
        if os.path.exists(flat) and not os.path.isdir(os.path.dirname(p)):
            return flat
    return p


def read_json(p, default=None):
    """What the JSON file at `p` holds, or `default` when there is no such file. A file that is
    there and cannot be read raises: taken for an empty one, a register that broke showed a month
    with nothing to import, and the next write would have replaced it (issue 128)."""
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def ensure(root):
    for f in FOLDERS:
        os.makedirs(os.path.join(root, "findata", f), exist_ok=True)


def is_split(root):
    return os.path.isdir(os.path.join(root, "findata", "register"))
