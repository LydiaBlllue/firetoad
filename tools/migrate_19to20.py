#!/usr/bin/env python3
"""migrate_19to20.py — move a workspace from findata schema 19 to 20.

    python3 tools/migrate_19to20.py <workspace>

What changed in 20 (1.4.0, missing statements): a new facts file, findata/ledgers/statements.csv,
one row per statement filed — the account, the statement tag the ledger and spending rows carry,
the period it prints and its opening and closing balances (update-dashboard/scripts/statements.py).
The import reads it to tell a statement that follows from one after a gap, and the gaps are
worked out from it. This step fills it for every statement already filed:

  1. every statement in archive/ that its document's parser can still read, as the import would
     have recorded it — whether or not the books carry a row of it: a card month with only a
     payment in it has no purchase in spending.csv, and leaving it out made its neighbours read
     as a gap (review of #57);
  2. a ledger's statement no parser can read (a copy that is gone, empty or unreadable, or no
     PDF reader installed), and a bank's download: from its rows — the first row's balance before
     its amount, the last row's balance, the period ending on the tag's date;
  3. a card's statement no parser can read: its period only, the balances left empty, so it is
     never compared (a card's rows carry no balance to work them out from) — for a month
     filings.json says was filed, too, when nothing else is left of it.

And one repair, from the same reading of archive/: until 1.4.0 bmo_banking dated a January
statement's December rows a year late (2025-12-10 filed as 2026-12-10), so December showed the
year before's rows. A ledger row whose date is the re-read row's plus exactly one year — same
statement, same place in it, same description and amount — takes the re-read date, and so does
the spending row it wrote. Rows archive/ cannot speak for are left; D32 names them.

Nothing else moves. `profile.json` becomes "schema": 20. Safe to run twice: a workspace already
at 20 is left alone, and a statements.csv already there is kept, only rows it lacks are added.
"""
import calendar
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
    """(record, rows as read) for every statement in archive/ a parser reads and reconciles."""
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
                        out.append((rec, part.get("rows") or []))
    return out


def a_year_on(d):
    try:
        x = datetime.date.fromisoformat(d)
        return x.replace(year=x.year + 1).isoformat()
    except ValueError:
        return None


def mend_years(ws, reg, read, say):
    """Ledger rows (and the spending rows they wrote) dated a year after what the statement in
    archive/ says, put back on the statement's date. Matched row by row within one statement:
    same position, description and amount; only a difference of exactly one year moves."""
    import update  # noqa: E402  its in_order puts a mended ledger back in order
    by_acc = {a["key"]: a for a in reg.get("accounts", [])}
    fixed, spend_fix = 0, {}
    for a in by_acc.values():
        if not (a.get("ledger") and a.get("stmtTag")):
            continue
        p = layout.path(ws, a["ledger"])
        rows = rows_of(p)
        if not rows:
            continue
        cols = list(rows[0].keys())
        by_tag = {}
        for i, r in enumerate(rows):
            by_tag.setdefault(r.get("statement"), []).append(i)
        n0 = fixed
        for rec, parsed in read:
            if rec["account"] != a["key"] or rec["statement"] not in by_tag:
                continue
            idx = by_tag[rec["statement"]]
            if len(idx) != len(parsed):
                continue
            for i, pr in zip(idx, parsed):
                r = rows[i]
                same = (r["description"].strip() == str(pr["description"]).strip()
                        and abs(float(r["amount"]) - float(pr["amount"])) < 0.005)
                if same and r["date"] != pr["date"] and r["date"] == a_year_on(pr["date"]):
                    if a.get("spendTag"):
                        spend_fix[(f"{a['spendTag']}/{rec['statement'][-8:]}", r["date"], f"{-float(r['amount']):.2f}")] = pr["date"]
                    r["date"] = pr["date"]
                    fixed += 1
        if fixed > n0:
            with open(p, "w", encoding="utf-8", newline="") as fh:
                wr = csv.DictWriter(fh, fieldnames=cols); wr.writeheader(); wr.writerows(rows)
            update.in_order(p)
    if spend_fix:
        p = layout.path(ws, "spending.csv")
        rows = rows_of(p)
        if rows:
            for r in rows:
                m = re.search(r"\[([^\]]+/\d{8})\]\s*$", r.get("note") or "")
                k = (m.group(1) if m else "", r["date"], f"{float(r['amount']):.2f}")
                if k in spend_fix:
                    r["date"] = spend_fix[k]
            with open(p, "w", encoding="utf-8", newline="") as fh:
                wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
    if fixed:
        say(f"→ {fixed} ledger row(s) dated a year late put back on the date their statement prints")
    return fixed


def next_month(d):
    y, m = (d.year, d.month + 1) if d.month < 12 else (d.year + 1, 1)
    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def filed_cards(ws, reg, recs):
    """Period-only rows for card months filings.json says were filed and nothing else accounts
    for (a statement whose copy is gone, with no purchase in it): the day after the statement
    before it to the same day a month on, if that lands in the month filed. Its balances are
    left empty, so neither neighbour is compared across it."""
    fl = json.load(open(layout.path(ws, "filings.json"), encoding="utf-8")) if os.path.exists(layout.path(ws, "filings.json")) else {}
    out = []
    for d in reg.get("documents", []):
        if (d.get("parser") or "") in ("csv", "ofx") or len(d.get("covers") or []) != 1:
            continue
        a = next((x for x in reg.get("accounts", []) if x["key"] == d["covers"][0]), None)
        if not a or not a.get("spendTag") or a.get("ledger") or a.get("side") != "liability":
            continue
        for month in sorted((fl.get("filed") or {}).get(d["key"]) or []):
            mine = statements.of_account(recs + out, a["key"])
            if any(r["to"][:7] == month for r in mine):
                continue
            prev = next((r for r in reversed(mine) if r["to"][:7] < month), None)
            if not prev:
                continue
            to = next_month(datetime.date.fromisoformat(prev["to"]))
            frm = (datetime.date.fromisoformat(prev["to"]) + datetime.timedelta(days=1)).isoformat()
            rec = statements.record(a["key"], f"{a['spendTag']}/{to.strftime('%Y%m%d')}", frm, to.isoformat(), None, None)
            if to.isoformat()[:7] != month or any(statements.overlaps(rec, r) for r in mine):
                continue
            out.append(rec)
    return out


def backfill(ws, say=print):
    """statements.csv for a workspace: what is there, then the archive, then the books."""
    reg = json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))
    have = statements.load(ws)
    read = from_archive(ws, say)
    if read:
        mend_years(ws, reg, read, say)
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
    read = {(r["account"], r["statement"]): r for r, _ in read}
    out = list(have)
    for k, r in sorted(read.items()):
        if k not in known:
            out.append(r); added["archive"] += 1; known.add(k)
    for k, r in sorted(filed.items()):
        if k in known:
            continue
        if r["opening"] is not None:
            out.append(r); added["ledger"] += 1
        else:
            out.append(r); added["card"] += 1
        known.add(k)
    for r in filed_cards(ws, reg, out):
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
