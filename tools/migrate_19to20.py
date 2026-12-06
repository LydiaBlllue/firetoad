#!/usr/bin/env python3
"""migrate_19to20.py — move a workspace from findata schema 19 to 20.

    python3 tools/migrate_19to20.py <workspace>

What changed in 20 (1.4.0, missing statements): a new facts file, findata/ledgers/statements.csv,
one row per statement filed — the account, the statement tag the ledger and spending rows carry,
the period it prints and its opening and closing balances (update-dashboard/scripts/statements.py).
The import reads it to tell a statement that follows from one after a gap, and the gaps are
worked out from it. This step fills it for every statement already filed:

  1. every statement in archive/ that its document's parser can still read, as the import would
     have recorded it;
  2. a ledger's statement no parser can read (a copy that is gone, empty or unreadable, or no
     PDF reader installed): from its rows — the first row's balance before its amount, the last
     row's balance, the period ending on the tag's date;
  3. a card's statement no parser can read: its period only, the balances left empty, so it is
     never compared (a card's rows carry no balance to work them out from).

Nothing else moves. `profile.json` becomes "schema": 20. Safe to run twice: a workspace already
at 20 is left alone, and a statements.csv already there is kept, only rows it lacks are added.
"""
import csv
import datetime
import json
import os
import re
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.dirname(SCRIPTS))
import layout  # noqa: E402
import statements  # noqa: E402


def dump(path, obj):
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")


def rows_of(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def from_archive(ws, say):
    """Records for every statement in archive/ a parser reads and reconciles."""
    try:
        import update  # noqa: E402  the import's own reading of a statement
        from parsers import parse as parse_file, ParserUnavailable  # noqa: E402
    except Exception as e:                              # noqa: BLE001  no reader: the ledgers say it
        say(f"  · archive/ not read ({type(e).__name__}); the ledgers stand in")
        return []
    w = update.Workspace(ws)
    arch = os.path.join(ws, "archive")
    out = []
    if not os.path.isdir(arch):
        return out
    names = sorted(os.listdir(arch))
    for doc in w.docs:
        if not doc.get("parser") or doc["parser"] in ("csv", "ofx"):
            continue
        for tag in doc.get("tags") or []:
            for f in names:
                if not re.match(r"\d{8}_" + re.escape(tag) + "_", f) or not os.path.getsize(os.path.join(arch, f)):
                    continue
                try:
                    res = parse_file(os.path.join(arch, f), doc["parser"], doc.get("csv"))
                except ParserUnavailable:
                    say("  · no PDF reader installed; the ledgers stand in")
                    return out
                except Exception:                   # noqa: BLE001  unreadable: the ledger stands in
                    continue
                if not res["reconcile"]["ok"]:
                    continue
                for part in res.get("accounts") or [res]:
                    acc = w.account_for(doc, part.get("account"))
                    if not acc and len(doc.get("covers") or []) == 1:
                        acc = w.by_key.get(doc["covers"][0])
                    rec = update.statement_record(w, acc, doc, part) if acc else None
                    if rec:
                        out.append(rec)
    return out


def backfill(ws, say=print):
    """statements.csv for a workspace: what is there, then the archive, then the books."""
    reg = json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))
    have = statements.load(ws)
    known = {(r["account"], r["statement"]) for r in have}
    filed = {}                                           # (account, tag) the books carry
    ledger_recs = []
    spend = rows_of(layout.path(ws, "spending.csv"))
    for a in reg.get("accounts", []):
        if a.get("ledger") and a.get("stmtTag"):
            rows = [r for r in rows_of(layout.path(ws, a["ledger"])) if (r.get("statement") or "").startswith(a["stmtTag"] + "/")]
            for r in statements.from_ledger(rows, a["key"]):
                filed[(a["key"], r["statement"])] = r
                ledger_recs.append(r)
        elif a.get("spendTag") and a.get("side") == "liability":
            ends = sorted({m.group(1) for r in spend
                           for m in [re.search(r"\[" + re.escape(a["spendTag"]) + r"/(\d{8})\]\s*$", r.get("note") or "")] if m})
            prev = None
            for e in ends:
                to = datetime.date(int(e[:4]), int(e[4:6]), int(e[6:]))
                frm = prev + datetime.timedelta(days=1) if prev else statements.month_before(to) + datetime.timedelta(days=1)
                rec = statements.record(a["key"], f"{a['spendTag']}/{e}", frm.isoformat(), to.isoformat(), None, None)
                filed[(a["key"], rec["statement"])] = rec
                prev = to
    added = {"archive": 0, "ledger": 0, "card": 0}
    read = {(r["account"], r["statement"]): r for r in from_archive(ws, say) if (r["account"], r["statement"]) in filed}
    out = list(have)
    for k, r in sorted(filed.items()):
        if k in known:
            continue
        if k in read:
            out.append(read[k]); added["archive"] += 1
        elif r["opening"] is not None:
            out.append(r); added["ledger"] += 1
        else:
            out.append(r); added["card"] += 1
    statements.save(ws, out)
    say(f"→ statements.csv: {len(out)} statement(s) — {added['archive']} read again from archive/, "
        f"{added['ledger']} from the ledgers, {added['card']} card statement(s) with their period only")
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = json.load(open(pp, encoding="utf-8"))
    have = int(prof.get("schema", 2))
    if have >= 20:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 19:
        print(f"findata/ is schema {have}; this script only moves 19 → 20 (run tools/migrate.py)"); return 2
    if os.path.exists(layout.path(ws, "accounts.json")):
        backfill(ws)
    prof["schema"] = 20
    dump(pp, prof)
    print("→ profile.json: schema 20")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
