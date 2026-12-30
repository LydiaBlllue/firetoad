#!/usr/bin/env python3
"""fetch.py — the two halves of "download my statements" that a program can do.

    python3 fetch.py missing [--bank RBC]          # which statements the register still lacks
    python3 fetch.py collect [--from ~/Downloads] [--minutes 30] [--write]
                                                   # move freshly downloaded statements to inbox/

`missing` reads the register (accounts.json documents[]) and the filing history (filings.json):
for every monthly document with a closing day, it says the last month filed and every month
since that should have closed by today — and, since 1.4.0, every gap between two statements
already filed (statements.py), unless the user said that statement cannot be had. Nothing is listed by hand — a new document in the register
shows up here the day it is registered. The answer itself is owed.py's, and the Accounts page's.

`collect` moves files out of a downloads folder into inbox/, but only those modified in the last
N minutes AND named by their contents (identify.py, the way every door names a file), so a
stray invoice in ~/Downloads is never swept up and nothing is guessed from a filename. It
compares without moving by default; --write moves (never over an existing file).

It never logs in and never touches findata/; it reads a statement only to name it.
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard", "scripts")
sys.path.insert(0, SCRIPTS)
import layout  # noqa: E402
import identify  # noqa: E402  which document a file is, by what it says
import statements  # noqa: E402  the gaps between statements already filed
import owed  # noqa: E402  which statements are due, and which never arrived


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


def waiting(root, read=True):
    """documents[].key -> files already in inbox/ that are it (named by identify.py, as the import
    names them). read=False: only what is already known — the panel never waits on a PDF."""
    out = {}
    for r in identify.inbox(root, read=read):
        if r["key"]:
            out.setdefault(r["key"], []).append(r["name"])
    return out


def missing(root, bank, today):
    """[(document, last month filed, months to fetch after it, gaps in the middle)], for every
    document owed a statement each month (owed.py, the answer the Accounts page draws too)."""
    reg = jload(root, "accounts.json", {})
    filed = jload(root, "filings.json", {}).get("filed", {})
    docs = reg.get("documents", [])
    holes = owed.gaps_by_doc(docs, statements.load(root), jload(root, "decisions.json", {}).get("decisions", []))
    by_key = {a.get("key"): a for a in reg.get("accounts", [])}
    rows = []
    for d in docs:
        if bank and (d.get("ep") or "").lower() != bank.lower():
            continue
        got = owed.of_document(d, by_key, filed.get(d["key"]), holes.get(d["key"]), today)
        if not got:
            continue
        # one with a last month (`until`: a Visa replaced by another card from September,
        # 2026-12-06) is not listed at all once nothing up to that month is missing
        if got["end"] and not got["after"] and not got["gaps"]:
            continue
        if got["after"] is None:
            rows.append((d, None, ["(nothing filed yet — ask how far back to go)"], []))
            continue
        rows.append((d, got["last"], got["after"], got["gaps"]))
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
