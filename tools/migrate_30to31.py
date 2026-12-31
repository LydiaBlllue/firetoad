#!/usr/bin/env python3
"""migrate_30to31.py — move a workspace from findata schema 30 to 31.

    python3 tools/migrate_30to31.py <workspace>

What changed in 31 (2026-12-30): a statement is in the books once. Until now two copies of one
card statement in the same import were both recorded, because a card's rows were compared with
the files on disk and never with what the same import had planned (update.py in_books; issue 268). Each
card statement of which every purchase is recorded an even number of times is looked at:

  1. its original in archive/ is read again. Where the books hold exactly twice what it prints,
     one copy goes: its purchases, refunds and rewards, and the counts in merchants.json;
  2. where the original prints every purchase twice, nothing moves: they are real;
  3. with no original left to read, or one that says something else, nothing moves and the user
     is told which statement to check.

card_interest.csv keeps one row per statement. What was corrected is said in the newest record of
imports.json, which Home shows, and what that record says of a corrected month's purchases is
worked out again. Then `profile.json` becomes "schema": 31. Safe to run twice.
"""
import collections
import csv
import datetime
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard"))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "workspace-checks", "scripts"))
sys.path.insert(0, os.path.join(TOOL, "tools"))
import layout  # noqa: E402
from migrate_29to30 import doc_of  # noqa: E402  the document an archived file was filed under

FEWEST = 3      # different purchases, each recorded twice, before a statement with no original is worth asking about


def read_json(ws, name, default):
    p = layout.path(ws, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(ws, name, doc):
    with open(layout.path(ws, name), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def read_rows(ws, name):
    """(columns, rows) of a ledger; ([], []) when there is none."""
    p = layout.path(ws, name)
    if not os.path.exists(p):
        return [], []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        r = csv.DictReader(fh)
        return list(r.fieldnames or []), list(r)


def write_rows(ws, name, cols, rows):
    with open(layout.path(ws, name), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def same_row(r):
    return r["date"], r["amount"], r["note"]


def suspects(accounts, spend):
    """[(account, closing day, how many different purchases)]: the card statements of which every
    purchase is recorded an even number of times."""
    out = []
    for acc in accounts:
        if acc.get("ledger") or not acc.get("spendTag"):
            continue
        by_end = collections.defaultdict(collections.Counter)
        for r in spend:
            head, _, tail = r["note"].rstrip().rpartition(f"[{acc['spendTag']}/")
            if head and tail.endswith("]") and float(r["amount"]) > 0:
                by_end[tail[:-1]][same_row(r)] += 1
        for stamp, n in sorted(by_end.items()):
            if all(v % 2 == 0 for v in n.values()):
                out.append((acc, datetime.datetime.strptime(stamp, "%Y%m%d").date(), len(n)))
    return out


class Originals:
    """The card statements in archive/, each read once and only when asked for."""
    def __init__(self, ws, update):
        self.w, self.update, self.read = update.Workspace(ws), update, {}
        arch = os.path.join(ws, "archive")
        self.files = [(os.path.join(arch, f), doc_of(f, self.w.docs)) for f in sorted(os.listdir(arch))] if os.path.isdir(arch) else []

    def parts(self, path, doc):
        if path not in self.read:
            try:
                res = self.update.parse_file(path, doc["parser"])
                self.read[path] = (res.get("accounts") or [res]) if res["reconcile"]["ok"] else []
            except Exception:                           # noqa: BLE001  unreadable, or no PDF reader: no original
                self.read[path] = []
        return self.read[path]

    def find(self, acc, end):
        """What the statement closing on `end` prints, or None. A file named by its closing day
        is tried first; an older archive named files by the day they were filed away."""
        mine = [(p, d) for p, d in self.files if d and d.get("parser") in self.update.CARD_PDF_PARSERS]
        for path, doc in sorted(mine, key=lambda x: not os.path.basename(x[0]).startswith(end.strftime("%Y%m%d"))):
            for part in self.parts(path, doc):
                a = self.w.account_for(doc, part.get("account"))
                if not a and len(doc.get("covers") or []) == 1:      # a card reissued under a new number
                    a = self.w.by_key.get(doc["covers"][0])
                if a and a["key"] == acc["key"] and part["period"]["to"] == end.isoformat():
                    return part
        return None


def one_copy(rows, tagend, credits):
    """`rows` with the second copy of the statement `tagend` taken out, and the rows taken. Of a
    purchase or a reward half stay; of a refund, no more than the statement prints: the second
    copy's may have found no purchase to point at, and was never recorded."""
    count = collections.Counter(same_row(r) for r in rows if r["note"].rstrip().endswith(tagend))
    keep = {k: min(n, credits[round(-float(k[1]) * 100)]) if float(k[1]) < 0 else n // 2 for k, n in count.items()}
    left, gone = [], []
    for r in rows:
        k = same_row(r)
        if k in keep:
            if keep[k] < 1:
                gone.append(r)
                continue
            keep[k] -= 1
        left.append(r)
    return left, gone


def count_once(ws):
    """The three cases of the module's docstring. Returns (corrected, to check, the rows taken off
    spending), each statement as (document name, closing day)."""
    import update  # noqa: E402  the import's own reading of a statement, and of the books
    from check_data import merchant_key  # noqa: E402
    cols, spend = read_rows(ws, "spending.csv")
    rcols, rewards = read_rows(ws, "rewards.csv")
    found = suspects(read_json(ws, "accounts.json", {}).get("accounts", []), spend)
    if not found:
        return [], [], []
    orig = Originals(ws, update)
    w, fixed, check, gone = orig.w, [], [], []
    for acc, end, different in found:
        doc = w.doc_for_account(acc["key"])
        name = (w.doc_name(doc) if doc else acc["name"], end.isoformat())
        part = orig.find(acc, end)
        have = update.booked_amounts(w, update.Plan(), acc, end)
        want = update.statement_amounts(acc, part) if part else None
        if want is not None and have == want:
            continue                                    # printed twice, and bought twice
        if want is None or have != sorted(want * 2):
            if different >= FEWEST:
                check.append(name)
            continue
        tagend = f"[{acc['spendTag']}/{end.strftime('%Y%m%d')}]"
        credits = collections.Counter(round(float(r["amount"]) * 100) for r in part["rows"] if float(r["amount"]) > 0)
        spend, g = one_copy(spend, tagend, credits)
        rewards, _ = one_copy(rewards, tagend, credits)
        gone += g
        fixed.append(name)
    if fixed:
        write_rows(ws, "spending.csv", cols, spend)
        if rcols:
            write_rows(ws, "rewards.csv", rcols, rewards)
        merchants = read_json(ws, "merchants.json", {})
        table = {m["match"]: m for m in merchants.get("merchants", [])}
        for r in gone:
            m = table.get(merchant_key(r["note"]))
            if m and int(m.get("seen") or 0) > 1:
                m["seen"] = int(m["seen"]) - 1
        write_json(ws, "merchants.json", merchants)
    for what, names in (("counted twice, now once", fixed), ("every purchase recorded twice and no original to read", check)):
        for n, upto in names:
            print(f"→ {n} statement to {upto}: {what}")
    return fixed, check, gone


def interest_once(ws):
    cols, rows = read_rows(ws, "card_interest.csv")
    left = list({(r["account"], r["statement"]): r for r in reversed(rows)}.values())[::-1]
    if len(left) != len(rows):
        write_rows(ws, "card_interest.csv", cols, left)
        print(f"→ card_interest.csv: {len(rows) - len(left)} repeated row(s) out")


def tell(ws, fixed, check, gone):
    """Said in the newest record of imports.json, never in one of its own: a record is an import,
    and the month's import would read as done."""
    import update  # noqa: E402
    doc = read_json(ws, "imports.json", {"imports": []})
    recs = doc.get("imports") or []
    if not recs or not (fixed or check):
        return
    newest = max(reversed(recs), key=lambda r: r["date"])       # the last of that day, as rebuild.py orders them
    said = lambda names: ", ".join(f"{n} statement (to {upto})" for n, upto in names)
    keys = lambda names: [{"t": "upd.rec.f_statement", "doc": n, "upto": upto} for n, upto in names]
    lines = []
    if fixed:
        off = f"${sum(float(r['amount']) for r in gone):,.2f}"
        lines.append(update.keyed({"sev": "ok", "text": f"Recorded twice by an earlier import, now corrected: {said(fixed)}. "
                                                        f"Spending is {off} lower."},
                                  "upd.rec.once_fixed", statements=keys(fixed), amount=off))
    if check:
        lines.append(update.keyed({"sev": "warn", "text": f"Every purchase is recorded twice in {said(check)}, but the archive folder has "
                                                          f"no original, so nothing was corrected. Check the purchases against the bank's records."},
                                  "upd.rec.once_check", statements=keys(check)))
    w, months = update.Workspace(ws), {r["date"][:7] for r in gone}
    for x in newest.get("noticed") or []:       # written from the books as they were: a corrected month's purchases, again
        stale = x.get("t") == "upd.rec.purchases" and x.get("month") in months
        lines.append(update.purchases_line(w, x["month"]) if stale else x)
    newest["noticed"] = [x for x in lines if x]
    write_json(ws, "imports.json", doc)


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    if not os.path.exists(layout.path(ws, "profile.json")):
        print(f"no profile.json under {ws}"); return 2
    prof = read_json(ws, "profile.json", {})
    have = int(prof.get("schema", 2))
    if have >= 31:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 30:
        print(f"findata/ is schema {have}; this script only moves 30 → 31 (run tools/migrate.py)"); return 2
    if os.path.exists(layout.path(ws, "accounts.json")):
        tell(ws, *count_once(ws))
        interest_once(ws)
    prof["schema"] = 31
    write_json(ws, "profile.json", prof)
    print("→ profile.json: schema 31")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
