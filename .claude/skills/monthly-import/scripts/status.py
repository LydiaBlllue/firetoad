#!/usr/bin/env python3
"""status.py — everything the monthly import panel shows, derived from findata/ and inbox/.

    python3 status.py            # readable summary
    python3 status.py --json     # what the panel is drawn from

One row per thing the user has to bring, grouped by what bringing it takes:

  statements   a bank's monthly PDFs           → the user signs in, fetch-statements downloads
  exports      a broker's CSV exports          → the user signs in (or exports them by hand)
  screenshots  accounts read off a phone app   → the user takes the screenshots
  balances     accounts no file covers         → the user reads a number off the app
  people       a counterparty's ledger         → only in a month something changed
  questions    decisions.json items still open → one tap each

Nothing is listed here by hand. A row exists because the register has a document or an account
for it; its state comes from filings.json, the accounts' `asof`, and what is waiting in inbox/.
It reads; it never writes.
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard", "scripts"))
sys.path.insert(0, os.path.join(SKILLS, "fetch-statements", "scripts"))
import layout  # noqa: E402
import identify  # noqa: E402  which document each file in inbox/ is, by what it says
import live  # noqa: E402  whether an account is still in use
import names  # noqa: E402  what an account is called to the user
import verbs  # noqa: E402
import fetch  # noqa: E402

# A source is "due" when its newest data is older than one import cycle. The cycle is a month;
# a few days less, so a statement that closed just before the import day still counts as fresh.
CYCLE_DAYS = 25
# A home's value is restated once a year (FINANCE.md §8c); a few weeks less, the same allowance.
YEAR_DAYS = 340


def jload(root, name, default):
    try:
        return json.load(open(layout.path(root, name), encoding="utf-8"))
    except (OSError, ValueError):
        return default


def age(asof, today):
    try:
        return (today - dt.date.fromisoformat(asof[:10])).days
    except (TypeError, ValueError):
        return None


def newest_row(root, name):
    """The newest date in a ledger: a counterparty's is not in the filing grid, so that says nothing."""
    try:
        rows = list(csv.DictReader(open(layout.path(root, name), encoding="utf-8-sig")))
    except (OSError, TypeError):
        return None
    return max((r.get("date") or "" for r in rows), default=None) or None


def ledger_types(root, reg):
    """Every `type` the ledgers already use: the choices for a transfer the import could not type."""
    seen = collections.Counter()
    for a in reg.get("accounts", []):
        if not a.get("ledger"):
            continue
        try:
            for row in csv.DictReader(open(layout.path(root, a["ledger"]), encoding="utf-8")):
                if row.get("type"):
                    seen[row["type"]] += 1
        except OSError:
            pass
    return [t for t, _ in seen.most_common()]


def categories(root):
    """The fifteen, in the page's order — the one definition, not whatever merchants.json has used."""
    import categories as cats  # noqa: E402  update-dashboard/scripts
    return list(cats.CATEGORIES)


def still_missing(months, gaps, have):
    """What is still to fetch once the files waiting in inbox/ are counted. A statement read by its
    contents says the last day of its period (identify.py `end`): it is that month's statement, and
    fills a gap it ends in. A file whose period is not known yet — not read, or named by the user —
    is taken for the earliest month still open, the way it will most often turn out; the import
    then says what it really is. Until 1.5.0 the panel compared counts: four files against five
    months said all five were missing, and twelve files (three of them copies) against twelve
    months said nothing was."""
    ends = sorted(r["end"] for r in have if r.get("end"))
    months = [m for m in months if not any(e[:7] == m for e in ends)]
    gaps = [g for g in gaps if not any(g["from"] <= e <= g["to"] for e in ends)]
    unknown = sum(1 for r in have if not r.get("end"))
    return months[unknown:], gaps[max(0, unknown - len(months)):]


def status(root, today, read=True):
    """read=False (the panel): a file in inbox/ nothing has read yet is `pending`, not read here —
    the server reads it in the background (identify.fill)."""
    reg = jload(root, "accounts.json", {})
    accts = {a["key"]: a for a in reg.get("accounts", [])}
    docs = reg.get("documents", [])
    filed = jload(root, "filings.json", {}).get("filed", {})
    inbox_dir = os.path.join(root, "inbox")
    files = identify.inbox(root, read=read)
    named = {r["name"]: r["key"] for r in files}
    out = {"today": today.isoformat(), "importDay": jload(root, "profile.json", {}).get("importDay"),
           "inbox": len(files),
           "unnamed": [r["name"] for r in files if not r["key"] and not r["pending"]],
           "pending": [r["name"] for r in files if r["pending"]],
           "statements": [], "exports": [], "screenshots": [], "balances": [], "people": [],
           "questions": []}

    # statements, per bank
    waiting = {}
    for r in files:
        if r["key"]:
            waiting.setdefault(r["key"], []).append(r)
            # the other accounts the same statement prints (identify.py `also`)
            for k, end in (r.get("also") or {}).items():
                waiting.setdefault(k, []).append({"name": r["name"], "end": end})
    by_bank = collections.OrderedDict()
    for d, last, gap, holes in fetch.missing(root, None, today):
        have = waiting.get(d["key"], [])
        gap, holes = still_missing(gap, [{"id": g.get("id"), "from": g["from"], "to": g["to"]} for g in holes], have)
        by_bank.setdefault(d["ep"], []).append(
            {"key": d["key"], "shown": identify.label(d, reg.get("accounts") or []), "last": last, "inbox": [r["name"] for r in have],
             # what is still to fetch once the files already in inbox/ are counted: the months
             # after the last statement filed, and each stretch missing in between (1.4.0)
             "missing": gap, "gaps": holes,
             # the accounts it carries that are still in use: the panel's way from a row that
             # asks for a statement to the account, where it can be closed (live.py)
             "accounts": [k for k in d.get("covers") or [] if k in accts and not live.is_closed(accts[k])],
             # how the file arrives, for the panel's "how do I get this" line (parsers/support.py)
             "parser": d.get("parser"), "file": d.get("file")})
    for ep, rows in by_bank.items():
        todo = [r for r in rows if r["missing"] or r["gaps"]]
        out["statements"].append({"bank": ep, "docs": rows,
                                  "state": "todo" if todo else ("inbox" if any(r["inbox"] for r in rows) else "ok")})

    covered = set()
    for d in docs:
        covered |= set(d.get("covers") or [])
        when = (d.get("closes") or "").lower()
        # nothing is asked of a document that has ended (live.py): every account it covers is
        # closed, or its last month is past; inside one that goes on, a closed account is passed over
        if not live.doc_live(d, accts, today.isoformat()):
            continue
        if d.get("counterparty"):
            out["people"].append({"key": d["key"], "who": d["counterparty"], "from": d.get("ep"),
                                  "last": newest_row(root, d.get("into")),
                                  "state": "optional"})
            continue
        if d.get("into") == "foreign.json":
            for k in d.get("covers") or []:
                a = accts.get(k, {})
                if live.is_closed(a):
                    continue
                ag = age(a.get("asof"), today)
                # its balance is typed: no picture in inbox/ is its (2026-12-18, the app reads none)
                out["screenshots"].append({
                    "account": k, "inst": a.get("inst"), "name": a.get("name"), "shown": names.account(a),
                    "capture": a.get("capture") or f"{a.get('inst')} app, the page with the balance",
                    "asof": a.get("asof"), "age": ag, "inbox": [],
                    "state": "todo" if ag is None or ag >= CYCLE_DAYS else "ok"})
            continue
        # not a monthly statement (live.monthly): a download or an export, owed when its balance is old
        if not live.monthly(d):
            if not d.get("covers"):
                # a document about no account (a pay stub) has no balance to go stale: it is
                # never due, only asked for by a question (pay.drift)
                continue
            asofs = [accts[k].get("asof") for k in d.get("covers") or []
                     if accts.get(k, {}).get("asof") and not live.is_closed(accts[k])]
            newest = max(asofs) if asofs else None
            ag = age(newest, today)
            have = [n for n, k in named.items() if k == d["key"]]
            # a download of one account is that account, under its bank: its document's own `ep`
            # and `key` are the reader's ("OFX", "Primary Chequing 4471 OFX"), 2026-12-19
            one = accts.get(d["covers"][0]) if len(d.get("covers") or []) == 1 else None
            out["exports"].append({"from": (one or {}).get("inst") or d["ep"], "key": d["key"], "file": d.get("file"),
                                   "shown": names.account(one) if one else None,
                                   # a bank's download of several accounts is those accounts: its key is
                                   # the reader's own, "Cash 7777" (2026-12-30)
                                   "holds": [] if one or identify.export_of(d) else [names.account(accts[k]) for k in d["covers"] if k in accts],
                                   "translations": d.get("translations"),     # its name in the user's language
                                   # which broker file it is (identify.EXPORTS), for how to get one
                                   "kind": d.get("export") or (d["key"] or "").lower(),
                                   "asof": newest, "age": ag, "inbox": have,
                                   "state": "inbox" if have else
                                   ("todo" if ag is None or ag >= CYCLE_DAYS else "ok")})

    # accounts no document covers: their balance is read off the app or the site, typed each
    # month until a statement is attached (2026-11-29) — a bank row in banks.json, or one no file
    # carries at all (a TFSA typed at setup); a home's value is asked once a year. Money lent is
    # not typed: what is owed is derived from the ledgers (loans.py).
    for k, a in accts.items():
        if k in covered or a.get("ledger") or live.is_closed(a):
            continue
        typed = a.get("src") in (None, "none") and not (a.get("role") == "owed" or a.get("agreed"))
        if a.get("src") != "banks.json" and not typed:
            continue
        ag = age(a.get("asof"), today)
        cycle = YEAR_DAYS if a.get("kind") == "Property" else CYCLE_DAYS
        out["balances"].append({"account": k, "inst": a.get("inst"), "name": a.get("name"), "shown": names.account(a),
                                "asof": a.get("asof"), "age": ag, "kind": a.get("kind"),
                                "state": "todo" if a.get("balance") is None or ag is None or ag >= cycle else "ok"})

    # accounts whose balance is stated, not read from a file: what balance.py accepts — a row in
    # banks.json or foreign.json with no ledger behind it. The panel's typed-balance forms draw
    # from this list (2026-11-06); it adds no row to the panel's groups above.
    out["stated"] = []
    for k, a in accts.items():
        if a.get("ledger"):
            continue
        typed = a.get("src") in (None, "none") and not (a.get("role") == "owed" or a.get("agreed"))
        if a.get("src") not in ("banks.json", "foreign.json") and not typed:
            continue
        out["stated"].append({"account": k, "inst": a.get("inst"), "name": a.get("name"), "shown": names.account(a), "asof": a.get("asof"),
                              "age": age(a.get("asof"), today), "capture": a.get("capture"),
                              "currency": a.get("currency"), "src": a.get("src")})

    # questions: open decisions, each with the choices a tap can give
    types, cats = None, None
    for i, q in enumerate(jload(root, "decisions.json", {}).get("decisions", [])):
        if q.get("status") != "open":
            continue
        kind = q.get("kind")
        if kind == "transfer" and q.get("credit"):
            # money in from no named sender: what it was, in confirm.py's words
            choices = ["Pay", "Family or gift", "Other income", "Own money", "Paid back"]
        elif kind == "transfer":
            types = types if types is not None else ledger_types(root, reg)
            choices = types
        elif kind in ("merchant", "category"):
            cats = cats if cats is not None else categories(root)
            choices = cats
        else:
            choices = []
        sug = {"Payroll": "Pay"}.get(q.get("suggest"), q.get("suggest"))
        out["questions"].append({"index": i, "kind": kind, "what": q.get("what"),
                                 "default": q.get("default"), "suggest": sug,
                                 "source": q.get("source"),
                                 "choices": [c for c in choices if c != q.get("default")]})
    return out


def run(root, today=None, say=None, read=True):
    """The panel's rows (status()) plus `rc` and the readable summary as `lines` (verbs.py)."""
    emit, lines = verbs.speaker(say)
    s = status(root, today or dt.date.today(), read=read)
    mark = {"todo": "✗", "inbox": "→", "ok": "✓", "optional": "·"}
    emit(f"=== monthly import — {s['today']} · {s['inbox']} file(s) in inbox/ ===")
    for b in s["statements"]:
        gaps = "; ".join(f"{r['key']} {', '.join(r['missing'])}" for r in b["docs"] if r["missing"])
        emit(f"  {mark[b['state']]} statements  {b['bank']:<14} {gaps or 'up to date'}")
    for e in s["exports"]:
        emit(f"  {mark[e['state']]} export      {e['from']:<14} {e['key']} (newest {e['asof']})")
    for c in s["screenshots"]:
        emit(f"  {mark[c['state']]} screenshot  {c['inst']:<14} {c['capture']} (as of {c['asof']})")
    for b in s["balances"]:
        emit(f"  {mark[b['state']]} balance     {b['inst']:<14} {b['name']} (as of {b['asof']})")
    for p in s["people"]:
        emit(f"  · ledger      {p['who']:<14} only if something changed (last {p['last']})")
    for q in s["questions"]:
        emit(f"  ? question    {q['what']}  [now: {q['default']}"
             + (f", suggested: {q['suggest']}]" if q.get("suggest") else "]"))
    for n in s["unnamed"]:
        emit(f"  ✗ unnamed     {n} — nothing in it names an account; ask which it is, or whether to take it out (trash.py)")
    return verbs.result(s, 0, lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = fetch.find_root(a.root)
    if not root:
        print("✗ no workspace here (looked upward for findata/ and dashboards/)")
        return 2
    r = run(root, say=None if a.json else print)
    if a.json:
        print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
