#!/usr/bin/env python3
"""migrate_25to26.py — move a workspace from findata schema 25 to 26.

    python3 tools/migrate_25to26.py <workspace>

What changed in 26 (2026-12-10): every register has the pay stub document (pay.stub_doc). At 25
only a setup that brought a stub wrote it, so a stub dropped in a later month, or in any folder
set up before stubs existed, was named to nothing and listed as "not recognised". This adds the
row to a register without one, and gives a row the 25 setup wrote its names in Chinese and
French. Nothing else moves.

Then `profile.json` becomes "schema": 26. Safe to run twice.
"""
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402
import pay  # noqa: E402


def save(p, obj):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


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
    if have >= 26:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 25:
        print(f"findata/ is schema {have}; this script only moves 25 → 26 (run tools/migrate.py)"); return 2
    ap = layout.path(ws, "accounts.json")
    if os.path.exists(ap):
        with open(ap, encoding="utf-8") as fh:
            reg = json.load(fh)
        docs = reg.setdefault("documents", [])
        row = next((d for d in docs if d.get("parser") == "paystub"), None)
        if row is None:
            docs.append(pay.stub_doc())
            print("→ accounts.json: the pay stub document added")
        elif not row.get("translations"):
            row["translations"] = pay.stub_doc()["translations"]
            print("→ accounts.json: the pay stub document named in every language")
        save(ap, reg)
    prof["schema"] = 26
    save(pp, prof)
    print("→ profile.json: schema 26 (every register has the pay stub document)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
