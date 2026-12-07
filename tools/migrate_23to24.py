#!/usr/bin/env python3
"""migrate_23to24.py — move a workspace from findata schema 23 to 24.

    python3 tools/migrate_23to24.py <workspace>

What changed in 24 (closed accounts, 2026-12-07): a row of accounts.json may carry `closed`, the
day the owner stopped using the account (close_account.py, live.py, FINANCE.md §8a). From that
day the account is in no total and nothing is asked of it; the row, its ledger and its last
balance stay as the record.

No file of an existing workspace changes shape: `closed` is absent until an account is closed,
and absent means in use. The number moves for the other direction. A tool that builds schema 23
does not know `closed`: given a folder with a closed account it would count that account's last
balance in net worth again and ask for its statements. With the folder at 24 that tool refuses it
("newer than this tool") instead of showing a wrong net worth.

So this step writes one thing: `profile.json` becomes "schema": 24. Safe to run twice: a
workspace already at 24 is left alone.
"""
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402


def dump(path, obj):
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = json.load(open(pp, encoding="utf-8"))
    have = int(prof.get("schema", 2))
    if have >= 24:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 23:
        print(f"findata/ is schema {have}; this script only moves 23 → 24 (run tools/migrate.py)"); return 2
    prof["schema"] = 24
    dump(pp, prof)
    print("→ profile.json: schema 24 (an account may be closed; no file changes shape)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
