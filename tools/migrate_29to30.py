#!/usr/bin/env python3
"""migrate_29to30.py — move a workspace from findata schema 29 to 30.

    python3 tools/migrate_29to30.py <workspace>

What changed in 30 (2026-12-30): statements.csv has a row for every statement. An account that
keeps only its balance — a savings account, whose statement feeds no ledger — had none, so a month
its bank sent no statement for could not be told from one that is missing, and the Accounts page
called it missing for good. Each such account's statements are added here:

  1. every file of its in archive/ that can still be read, as the import would have recorded it:
     a statement, or a bank's download (statements.py);
  2. a month filings.json says was filed, with no copy left to read: its period only, from the
     closing day in the register, the balances left empty so it is never compared.

Rows already in statements.csv are kept as they are. Nothing else moves: no balance, no ledger, no
figure. Then `profile.json` becomes "schema": 30. Safe to run twice.
"""
import calendar
import datetime
import json
import os
import re
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard"))
import layout  # noqa: E402
import live  # noqa: E402
import statements  # noqa: E402


def read(ws, name, default):
    p = layout.path(ws, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def doc_of(name, docs):
    """The document an archived file was filed under: `<YYYYMMDD>_<tag>_<original name>`, by the
    longest tag that fits, since one tag can begin another (SAV and SAV_OFX)."""
    hits = [(len(t), i) for i, d in enumerate(docs) for t in d.get("tags") or [] if re.match(r"\d{8}_" + re.escape(t) + "_", name)]
    return docs[max(hits)[1]] if hits else None


def from_archive(ws, say):
    """The row of every statement or download in archive/ that belongs to a balance-only account."""
    try:
        import update  # noqa: E402  the import's own reading of a statement
        from parsers import parse as parse_file, ParserUnavailable  # noqa: E402
    except Exception as e:                              # noqa: BLE001  no reader: the filings say it
        say(f"  · archive/ not read ({type(e).__name__}); the months filed stand in")
        return []
    w = update.Workspace(ws)
    arch, out, told = os.path.join(ws, "archive"), [], False
    for f in sorted(os.listdir(arch)) if os.path.isdir(arch) else []:
        doc, p = doc_of(f, w.docs), os.path.join(arch, f)
        if not doc or not doc.get("parser") or not os.path.isfile(p) or not os.path.getsize(p):
            continue
        if not any(statements.balance_only(w.by_key.get(k)) for k in doc.get("covers") or []):
            continue
        try:
            res = parse_file(p, doc["parser"], doc.get("csv"))
        except ParserUnavailable:
            if not told:
                say("  · no PDF reader installed; the months filed stand in")
            told = True
            continue
        except Exception:                               # noqa: BLE001  unreadable: its month stands in
            continue
        if not res["reconcile"]["ok"]:
            continue
        for part in res.get("accounts") or [res]:
            acc = w.account_for(doc, part.get("account"))
            if not acc and len(doc.get("covers") or []) == 1:
                acc = w.by_key.get(doc["covers"][0])
            rec = update.statement_record(w, acc, doc, part) if acc and statements.balance_only(acc) else None
            if rec:
                out.append(rec)
    return out


def from_filings(ws, recs):
    """Period-only rows for the months filed that no row accounts for."""
    reg, filed = read(ws, "accounts.json", {}), read(ws, "filings.json", {}).get("filed") or {}
    accts, out = {a["key"]: a for a in reg.get("accounts", [])}, []
    for d in reg.get("documents", []):
        if not live.monthly(d) or not d.get("tags"):
            continue
        day = int(re.search(r"\d+", d["closes"]).group(0))
        for key in d.get("covers") or []:
            if key not in accts or not statements.balance_only(accts[key]):
                continue
            for month in sorted(filed.get(d["key"]) or []):
                mine = statements.of_account(recs + out, key)
                if not live.valid_month(month) or any(r["to"][:7] == month for r in mine):
                    continue
                y, m = map(int, month.split("-"))
                to = datetime.date(y, m, min(day, calendar.monthrange(y, m)[1])).isoformat()
                before = [r["to"] for r in mine if r["to"] < to]
                frm = statements.first_from(to)
                if before:
                    frm = max(frm, (datetime.date.fromisoformat(max(before)) + datetime.timedelta(days=1)).isoformat())
                out.append(statements.record(key, f"{d['tags'][0]}/{to.replace('-', '')}", frm, to, None, None))
    return out


def backfill(ws, say=print):
    have = statements.load(ws)
    known, out, n = {(r["account"], r["statement"]) for r in have}, list(have), [0, 0]
    for r in from_archive(ws, say):
        if (r["account"], r["statement"]) not in known:
            known.add((r["account"], r["statement"])); out.append(r); n[0] += 1
    more = from_filings(ws, out)
    n[1] = len(more)
    if n[0] or n[1]:
        statements.save(ws, out + more)
    say(f"→ statements.csv: {n[0]} statement(s) of accounts that keep only a balance read again from archive/, "
        f"{n[1]} with their period only")


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = read(ws, "profile.json", {})
    have = int(prof.get("schema", 2))
    if have >= 30:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 29:
        print(f"findata/ is schema {have}; this script only moves 29 → 30 (run tools/migrate.py)"); return 2
    if os.path.exists(layout.path(ws, "accounts.json")):
        backfill(ws)
    prof["schema"] = 30
    with open(pp, "w", encoding="utf-8") as fh:
        json.dump(prof, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("→ profile.json: schema 30")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
