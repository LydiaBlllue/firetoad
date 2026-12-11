#!/usr/bin/env python3
"""migrate_26to27.py — move a workspace from findata schema 26 to 27.

    python3 tools/migrate_26to27.py <workspace>

What changed in 27 (2026-12-11): an account is named one way on every screen — the name the user
gave it and the last four digits of its number, "Primary Chequing ·4471" (names.py in the
update-dashboard scripts). At 26 the register also held `stmtLabel`, a second name for an
account with spending in spending.csv, and the page showed it on the Categories page while the
Accounts page showed a third ("BMO 4471") and the Statements page a fourth (the document's key).
Spending rows, "complete to" and the statement gaps are keyed by the account's `key` now, so
`stmtLabel` is read by nothing and is taken off every account.

An account's name is the user's and is not translated, and its kind (Chequing, TFSA…) is the
tool's word, translated by the tool: so `name`, `kind` and `stmtLabel` are taken out of an
account's `translations` (a note in another language stays), and an emptied `translations` goes.
A document's own names (a holdings export, a pay stub) are the tool's and stay.

Then `profile.json` becomes "schema": 27. Safe to run twice.
"""
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402

GONE = ("name", "kind", "stmtLabel")


def save(p, obj):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def one_name(reg):
    """The register with each account named once. Returns how many rows changed."""
    n = 0
    for a in reg.get("accounts") or []:
        before = json.dumps(a, sort_keys=True)
        a.pop("stmtLabel", None)
        tr = a.get("translations")
        if isinstance(tr, dict):
            for lang in list(tr):
                if isinstance(tr[lang], dict):
                    for f in GONE:
                        tr[lang].pop(f, None)
                if not tr[lang]:
                    del tr[lang]
            if not tr:
                del a["translations"]
        n += json.dumps(a, sort_keys=True) != before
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
    if have >= 27:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 26:
        print(f"findata/ is schema {have}; this script only moves 26 → 27 (run tools/migrate.py)"); return 2
    ap = layout.path(ws, "accounts.json")
    if os.path.exists(ap):
        with open(ap, encoding="utf-8") as fh:
            reg = json.load(fh)
        n = one_name(reg)
        save(ap, reg)
        print(f"→ accounts.json: {n} account row(s) now named once (stmtLabel and translated names taken off)")
    prof["schema"] = 27
    save(pp, prof)
    print("→ profile.json: schema 27 (an account is named one way on every screen)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
