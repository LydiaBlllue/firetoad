#!/usr/bin/env python3
"""migrate_24to25.py — move a workspace from findata schema 24 to 25.

    python3 tools/migrate_24to25.py <workspace>

What changed in 25 (2026-12-10): the income flow in funds.json may carry `pay`, one entry a
payer — how often, the deposit, and what a pay stub says or the user typed: gross, income tax,
CPP, EI, a pension or RRSP deduction, the rest, net, and `from` (the stub's archive tag, or
"typed"). The register may carry a `paystub` document: a pay stub is filed in archive/ like a
statement and writes no ledger row. No file changes shape here: `pay` is absent until the setup
or an answer writes it. The number moves for the other direction: a tool at 24 does not know
`pay`, and setting take-home there would leave a breakdown that no longer adds up to it; with
the folder at 25 it refuses the folder ("newer than this tool") instead.

Then `profile.json` becomes "schema": 25. Safe to run twice.
"""
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402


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
    if have >= 25:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 24:
        print(f"findata/ is schema {have}; this script only moves 24 → 25 (run tools/migrate.py)"); return 2
    prof["schema"] = 25
    with open(pp, "w", encoding="utf-8") as fh:
        json.dump(prof, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("→ profile.json: schema 25 (the income flow may carry each payer's pay stub)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
