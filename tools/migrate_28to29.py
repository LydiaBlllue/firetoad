#!/usr/bin/env python3
"""migrate_28to29.py — move a workspace from findata schema 28 to 29.

    python3 tools/migrate_28to29.py <workspace>

What changed in 29 (2026-12-26): a snapshot of investment_history.json says which accounts it
measured (tracked.py in the update-dashboard scripts). `cadInv` is the whole portfolio at home, an
account with a typed balance included, and a typed balance has no cost and no deposits on file: it
was read as money the market had added (issue 255). From 29 a snapshot also has `measured`, the
value of the accounts a holdings file values, and `accounts`, each one's value.

- The newest snapshot is measured again from the holdings file it was made from, account by
  account, at the rates of its day. Its `dry` and `dryPct` follow.
- An older one has only its total. `measured` is that total when every portfolio account of the
  time was in a holdings file, and `accounts` names them with no value. Else `measured` is null and
  the comparison on Returns leaves it out. An account with a typed balance carries no day it was
  added, so it is taken to have been in every snapshot; and what a purpose was before it changed
  is not on file, so a snapshot from before a change cannot be told either.

`cadInv` is untouched, and so is every point of the FIRE and net worth lines. `roleChanged`, the day
an account's purpose changed, goes from the register: a snapshot that names its accounts says it.
Then `profile.json`
becomes "schema": 29. Safe to run twice.
"""
import csv
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402
import money  # noqa: E402

FILE = "holdings_latest.csv"


def read(ws, name, default):
    p = layout.path(ws, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def save(p, obj):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def from_the_file(ws, snap, accts, prof):
    """{key: value}, and the dry powder in them, of the accounts the holdings file measured on the
    snapshot's day; None when the file on hand is of another day."""
    p = layout.path(ws, FILE)
    held = [a for a in accts if a.get("src") == FILE and a.get("id")]
    if not os.path.exists(p) or max((a.get("asof") or "" for a in held), default="") != snap["date"]:
        return None
    day = snap.get("ratesAsof") or snap["date"]
    rates = money.load(ws, prof)
    by_id = money.holdings_balances(ws, rates, day)
    # one closed since was in use that day, and its rows are still in the file
    mine = {a["id"]: a["key"] for a in held
            if a.get("role") == "grow" and a["id"] in by_id and in_use(a, snap["date"])}
    band = {s for b in read(ws, "rules.json", {}).get("buckets", []) if b.get("target") for s in b.get("symbols", [])}
    with open(p, encoding="utf-8") as fh:
        dry = sum(rates.to_home(float(r["Market Value"]), r.get("Market Value Currency") or rates.home, day) or 0.0
                  for r in csv.DictReader(fh)
                  if r.get("Account Number") in mine and r.get("Symbol") in band and r.get("Market Value"))
    return {k: round(by_id[n], 2) for n, k in mine.items()}, dry


def in_use(a, day):
    return not (a.get("closed") or "9999") < day


def cannot_tell(snap, accts):
    """Could this snapshot's total hold an account no holdings file measured?"""
    for a in accts:
        if a.get("side") == "liability" or a.get("src") == "foreign.json" or not in_use(a, snap["date"]):
            continue
        if (a.get("roleChanged") or "") >= snap["date"]:
            return True
        if a.get("role") == "grow" and a.get("src") != FILE and a.get("balance") is not None:
            return True
    return False


def measure(ws, snaps, accts, prof):
    """Every snapshot with `measured` and `accounts`. Returns how many cannot be told."""
    lost = 0
    newest = max((h["date"] for h in snaps), default=None)
    for h in snaps:
        got = from_the_file(ws, h, accts, prof) if h["date"] == newest else None
        if got:
            by_key, dry = got
            total = sum(by_key.values())
            h.update(measured=round(total, 2), accounts=by_key, dry=float(round(dry)),
                     dryPct=round(round(dry) / total * 1000) / 10 if total else 0)
        elif cannot_tell(h, accts):
            h["measured"] = None
            lost += 1
        else:
            h.update(measured=h["cadInv"], accounts={a["key"]: None for a in accts if a.get("role") == "grow"
                                                     and a.get("src") == FILE and in_use(a, h["date"])})
    return lost


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = read(ws, "profile.json", {})
    have = int(prof.get("schema", 2))
    if have >= 29:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 28:
        print(f"findata/ is schema {have}; this script only moves 28 → 29 (run tools/migrate.py)"); return 2
    hist = read(ws, "investment_history.json", None)
    if hist and hist.get("snapshots"):
        n = len(hist["snapshots"])
        lost = measure(ws, hist["snapshots"], read(ws, "accounts.json", {}).get("accounts", []), prof)
        save(layout.path(ws, "investment_history.json"), hist)
        print(f"→ investment_history.json: {n} snapshot(s), {n - lost} say what they measured, {lost} cannot be told")
    ap = layout.path(ws, "accounts.json")
    reg = read(ws, "accounts.json", {})
    if any("roleChanged" in a for a in reg.get("accounts", [])):
        for a in reg["accounts"]:
            a.pop("roleChanged", None)
        save(ap, reg)
    prof["schema"] = 29
    save(pp, prof)
    print("→ profile.json: schema 29")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
