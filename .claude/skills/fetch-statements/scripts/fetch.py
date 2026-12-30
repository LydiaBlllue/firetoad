#!/usr/bin/env python3
"""fetch.py — the two halves of "download my statements" that a program can do.

    python3 fetch.py missing [--bank RBC]          # which statements the register still lacks
    python3 fetch.py collect [--from ~/Downloads] [--minutes 30] [--write]
                                                   # move freshly downloaded statements to inbox/

`missing` reads the register (accounts.json documents[]) and the filing history (filings.json):
for every monthly document with a closing day, it says the last month filed and every month
since that should have closed by today — and, since 1.4.0, every gap between two statements
already filed (statements.py), unless the user said that statement cannot be had. Nothing is listed by hand — a new document in the register
shows up here the day it is registered.

`collect` moves files out of a downloads folder into inbox/, but only those modified in the last
N minutes AND named by their contents (identify.py, the way every door names a file), so a
stray invoice in ~/Downloads is never swept up and nothing is guessed from a filename. It
compares without moving by default; --write moves (never over an existing file).

It never logs in and never touches findata/; it reads a statement only to name it.
"""
import argparse
import calendar
import datetime as dt
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard", "scripts")
sys.path.insert(0, SCRIPTS)
import layout  # noqa: E402
import identify  # noqa: E402  which document a file is, by what it says
import statements  # noqa: E402  the gaps between statements already filed
import live  # noqa: E402  whether an account is still in use


def find_root(start):
    # by looking for findata/ and dashboards/, never by counting parents (CLAUDE.md)
    p = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(p, "findata")) and os.path.isdir(os.path.join(p, "dashboards")):
            return p
        q = os.path.dirname(p)
        if q == p:
            return None
        p = q


def jload(root, name, default):
    try:
        return json.load(open(layout.path(root, name), encoding="utf-8"))
    except (OSError, ValueError):
        return default


def months_after(ym, through):
    y, m = map(int, ym.split("-"))
    out = []
    while True:
        m += 1
        if m > 12:
            y, m = y + 1, 1
        if (y, m) > through:
            return out
        out.append(f"{y:04d}-{m:02d}")


def waiting(root, read=True):
    """documents[].key -> files already in inbox/ that are it (named by identify.py, as the import
    names them). read=False: only what is already known — the panel never waits on a PDF."""
    out = {}
    for r in identify.inbox(root, read=read):
        if r["key"]:
            out.setdefault(r["key"], []).append(r["name"])
    return out


def gaps_by_doc(root, reg):
    """documents[].key -> the gaps of the accounts it covers still worth fetching: every gap
    statements.py finds, less the ones answered "cannot be had" in decisions.json."""
    gone = {(d.get("gap") or {}).get("id") for d in jload(root, "decisions.json", {}).get("decisions", [])
            if d.get("kind") == "statement" and d.get("answer") == "Unavailable"}
    out = {}
    for g in statements.gaps(statements.load(root)):
        if g["id"] in gone:
            continue
        doc = next((d for d in reg.get("documents", []) if g["account"] in (d.get("covers") or []) and d.get("parser")), None)
        if doc:
            out.setdefault(doc["key"], []).append(g)
    return out


# Days after a statement's closing day before it is owed: the bank issues the PDF a day or three
# after the period ends, and moves the closing day by a couple of days around weekends
# (2026-12-19, the maintainer chose 3: a card closing on the 19th was "missing December" on
# December 19, #245).
GRACE_DAYS = 3


def owed_through(day, today):
    """(year, month) of the newest statement owed today, for a document closing on `day`: a
    month's statement is owed from GRACE_DAYS after its closing day, the day taken as that
    month's last when the month is shorter (a 31st in February)."""
    y, m = today.year, today.month
    for _ in range(3):
        last = calendar.monthrange(y, m)[1]
        if today >= dt.date(y, m, min(day, last)) + dt.timedelta(days=GRACE_DAYS):
            return (y, m)
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return (y, m)


def missing(root, bank, today):
    """[(document, last month filed, months to fetch after it, gaps in the middle)]."""
    reg = jload(root, "accounts.json", {})
    filed = jload(root, "filings.json", {}).get("filed", {})
    holes = gaps_by_doc(root, reg)
    rows = []
    by_key = {a.get("key"): a for a in reg.get("accounts", [])}
    for d in reg.get("documents", []):
        if bank and (d.get("ep") or "").lower() != bank.lower():
            continue
        # where it stops being expected (live.py): nothing at all once every account it covers is
        # closed — it was listed as missing every month, for good — or nothing after `until`, the
        # last month it printed a statement (2026-12-06, a Visa replaced by another card from
        # September), and once nothing up to that month is missing it is not listed at all
        end = live.doc_end(d, by_key)
        if end == "":
            continue
        if not live.monthly(d):
            continue                          # exports "any time", screenshots, a person's ledger
        day = int(re.search(r"\d+", d.get("closes") or "").group(0))
        through = owed_through(day, today)
        last = tuple(map(int, end.split("-"))) if end else None
        if last:
            through = min(through, last)
        have = sorted(filed.get(d["key"], []))
        start = have[-1] if have else (d.get("from") or None)
        if not start:
            if not last:
                rows.append((d, None, ["(nothing filed yet — ask how far back to go)"], []))
            continue
        gap = months_after(start, through) if have else [m for m in [start] + months_after(start, through)
                                                         if tuple(map(int, m.split("-"))) <= through]
        if last and not gap and not holes.get(d["key"]):
            continue
        rows.append((d, have[-1] if have else None, gap, holes.get(d["key"], [])))
    return rows


def collect(root, src, minutes, write):
    reg = identify.load_register(root)
    docs = {d["key"]: d for d in reg.get("documents", [])}
    inbox = os.path.join(root, "inbox")
    cutoff = time.time() - minutes * 60
    moved, skipped = [], []
    for n in sorted(os.listdir(src)):
        p = os.path.join(src, n)
        if not os.path.isfile(p) or os.path.getmtime(p) < cutoff or n.startswith("."):
            continue
        if n.endswith((".crdownload", ".download", ".part")):
            skipped.append((n, "still downloading"))
            continue
        key = identify.name_file(p, reg)["doc"]
        label = identify.label(docs[key], reg.get("accounts") or []) if key else None
        if not label:
            skipped.append((n, "not a registered document — left where it is"))
            continue
        dest = os.path.join(inbox, n)
        if os.path.exists(dest):
            skipped.append((n, "already in inbox/"))
            continue
        if write:
            shutil.move(p, dest)
        moved.append((n, label))
    return moved, skipped


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["missing", "collect"])
    ap.add_argument("--root", default=".")
    ap.add_argument("--bank", help="documents[].ep, e.g. RBC (default: every bank)")
    ap.add_argument("--from", dest="src", default=os.path.expanduser("~/Downloads"))
    ap.add_argument("--minutes", type=int, default=30)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    root = find_root(a.root)
    if not root:
        print("✗ no workspace here (looked upward for findata/ and dashboards/)")
        return 2

    if a.cmd == "missing":
        rows = missing(root, a.bank, dt.date.today())
        inbox = waiting(root)
        if not rows:
            print(f"no monthly statements registered{' at ' + a.bank if a.bank else ''}")
            return 1
        print(f"=== statements to fetch{' — ' + a.bank if a.bank else ''} ===")
        for d, last, gap, holes in rows:
            want = ", ".join(gap) if gap else "nothing — up to date"
            print(f"  {d['ep']:<13} {d['key']:<28} closes {d.get('closes',''):<5} "
                  f"last filed {last or '—':<8} → {want}")
            for g in holes:
                print(f"      missing in between: {g['from']} to {g['to']} "
                      f"({g['before']:,.2f} then {g['after']:,.2f}, {g['diff']:+,.2f} with no rows)")
            for n in inbox.get(d["key"], []):
                print(f"      already in inbox/: {n}")
        return 0

    moved, skipped = collect(root, a.src, a.minutes, a.write)
    verb = "moved" if a.write else "would move"
    print(f"=== collect from {a.src} (last {a.minutes} min) — {len(moved)} {verb} to inbox/ ===")
    for n, label in moved:
        print(f"  ✓ {n}  →  {label}")
    for n, why in skipped:
        print(f"  · {n}: {why}")
    if moved and not a.write:
        print("  (compare only — add --write to move)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
