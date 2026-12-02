#!/usr/bin/env python3
"""migrate_18to19.py — move a workspace from findata schema 18 to 19.

    python3 tools/migrate_18to19.py <workspace>

What changed in 19 (2026-11-29, setup with no statement): a banks.json row is valued `statement`
only when a document covers it. A row no document covers is a balance the owner typed — the
setup gave it `statement` all the same, and D19 now holds the difference — so it becomes
`stated`. Nothing else moves: the balance and its date stay as they are. `profile.json` becomes
"schema": 19.

Safe to run twice: a workspace already at 19 is left alone.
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
    if have >= 19:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 18:
        print(f"findata/ is schema {have}; this script only moves 18 → 19 (run tools/migrate.py)"); return 2

    ap = layout.path(ws, "accounts.json")
    if os.path.exists(ap):
        reg = json.load(open(ap, encoding="utf-8"))
        covered = {c for d in reg.get("documents", []) for c in d.get("covers") or []}
        moved = []
        for a in reg.get("accounts", []):
            if a.get("src") == "banks.json" and a.get("key") not in covered and a.get("value") == "statement":
                a["value"] = "stated"
                moved.append(a.get("key"))
        if moved:
            dump(ap, reg)
        print(f"→ accounts.json: {len(moved)} typed bank balance(s) now valued stated")
    prof["schema"] = 19
    dump(pp, prof)
    print("→ profile.json: schema 19")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
