#!/usr/bin/env python3
"""migrate_27to28.py — move a workspace from findata schema 27 to 28.

    python3 tools/migrate_27to28.py <workspace>

What changed in 28 (2026-12-14): the broker ledgers belong to every broker, not to Wealthsimple
(broker.py in the update-dashboard scripts). The activity ledger was `ws_activities.csv` and is
`broker_activities.csv`; an Interactive Brokers statement lands in it beside Wealthsimple's
export, in the same columns, and the institution of each row is the register's to say, by the
account's number. `holdings_latest.csv` keeps its name and stops being replaced whole: a broker's
file replaces the positions of the accounts it speaks for, so one broker's import no longer wipes
another's.

So the file is renamed, and every document of the register that lands in it says the new name.
A workspace that has both (an import run by a newer tool on a copy) keeps the new one and leaves
the old one where it is, untouched, for the user to look at.

Then `profile.json` becomes "schema": 28. Safe to run twice.
"""
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402

OLD, NEW = "ws_activities.csv", "broker_activities.csv"


def save(p, obj):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def renamed(reg):
    """The register with every document that lands in the old file landing in the new one.
    Returns how many documents changed."""
    n = 0
    for d in reg.get("documents") or []:
        if d.get("into") == OLD:
            d["into"] = NEW
            n += 1
    return n


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    with open(pp, encoding="utf-8") as fh:
        prof = json.load(fh)
    have = int(prof.get("schema", 2))
    if have >= 28:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 27:
        print(f"findata/ is schema {have}; this script only moves 27 → 28 (run tools/migrate.py)"); return 2
    old, new = layout.path(ws, OLD), layout.path(ws, NEW)
    if os.path.exists(old) and not os.path.exists(new):
        os.rename(old, new)
        print(f"→ {layout.rel(OLD)} is now {layout.rel(NEW)}")
    elif os.path.exists(old):
        print(f"→ {layout.rel(NEW)} already exists; {layout.rel(OLD)} is left as it is")
    ap = layout.path(ws, "accounts.json")
    if os.path.exists(ap):
        with open(ap, encoding="utf-8") as fh:
            reg = json.load(fh)
        n = renamed(reg)
        if n:
            save(ap, reg)
        print(f"→ accounts.json: {n} document(s) now land in {NEW}")
    prof["schema"] = 28
    save(pp, prof)
    print("→ profile.json: schema 28")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
