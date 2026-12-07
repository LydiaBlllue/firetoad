#!/usr/bin/env python3
"""rates.py — keep findata/ledgers/rates.json filled with the Bank of Canada's daily rate for
every currency the workspace needs (money.py, schema 22).

    python3 rates.py <workspace>             what would be fetched
    python3 rates.py <workspace> --write     fetch what is missing and write

Run at each import (update.py, after the benchmark's prices, so the benchmark's currency is
known) and when the app opens, at most once a day (local-app server.py). Each currency the
workspace needs (money.needed) is filled from the day it is first needed to today; the table's
`asof` says how far it has been brought, so a weekend or a holiday, when the bank publishes
nothing, is not asked again.

The bank publishes 27 currencies (FX<CUR>CAD on its Valet service, one value a business day,
around 16:30 Eastern). A currency it does not publish is said and left to the owner, who types
its rate (source `owner`). Only the currency codes and a date range leave the machine, never an
amount. FIRETOAD_OFFLINE set means nothing is fetched. A failure leaves the table as it was; the
page goes on with the newest rate it has, and D9 says how old that is.

Exit 0 written or nothing to do, 1 a fetch failed (whatever did arrive is kept).
"""
import datetime as dt
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jlock  # noqa: E402  one writer at a time, both doors
import layout  # noqa: E402
import money  # noqa: E402
from clock import clock  # noqa: E402

VALET = "https://www.bankofcanada.ca/valet/observations/FX{cur}CAD/json?start_date={a}&end_date={b}"
FIRST = dt.date(2017, 1, 3)     # the first day the bank's Valet series have


def fetch(cur, start, end, timeout):
    """[[day, rate, "boc"]] for one currency, or None when the bank does not publish it."""
    url = VALET.format(cur=cur, a=start.isoformat(), b=end.isoformat())
    req = urllib.request.Request(url, headers={"User-Agent": "fire-toad rates.py"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            j = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    key = f"FX{cur}CAD"
    return [[o["d"], float(o[key]["v"]), "boc"] for o in j.get("observations", [])
            if (o.get(key) or {}).get("v") not in (None, "")]


def plan(root, today):
    """[(currency, start, end)] still to fetch: before the table's first point back to the day
    the currency is first needed, and after the table's `asof` up to today."""
    doc = money.read(root)
    upto = dt.date.fromisoformat(doc["asof"]) if doc.get("asof") else None
    todo = []
    for cur, since in sorted(money.needed(root, today).items()):
        since = max(since, FIRST)
        pts = [p for p in doc.get("rates", {}).get(cur, []) if p[2] == "boc"]
        if not pts:
            todo.append((cur, since, today))
            continue
        first = dt.date.fromisoformat(pts[0][0])
        if since < first - dt.timedelta(days=4):   # four: a long weekend before the first point
            todo.append((cur, since, first - dt.timedelta(days=1)))
        last = max(dt.date.fromisoformat(pts[-1][0]), upto or FIRST)
        if last < today:
            todo.append((cur, last + dt.timedelta(days=1), today))
    return todo


def copy_holdings(root, day):
    """A rate that moved moves the home-currency value of every position held in that currency:
    the register's copy of each holdings account follows (the copy update.py writes and D14
    holds). Its as-of day stays the export's. Returns whether anything changed."""
    p = layout.path(root, "accounts.json")
    if not os.path.exists(p):
        return False
    reg = json.load(open(p, encoding="utf-8"))
    bal, changed = money.holdings_balances(root, day=day), False
    for a in reg.get("accounts", []):
        if a.get("src") == "holdings_latest.csv" and a.get("id") in bal and a.get("balance") is not None:
            v = round(bal[a["id"]], 2)
            if abs(v - a["balance"]) > 0.005:
                a["balance"], changed = v, True
    if changed:
        json.dump(reg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        open(p, "a", encoding="utf-8").write("\n")
    return changed


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def _keeping_undo(root, write):
    """Run `write()` — rates.json and the register's copies — without taking Undo away from the
    last import. update.py's undo refuses when findata/ changed since the import, and a rate
    fetched when the app opens the next day is not an edit of the owner's: so when both files are
    still what the import left, the import's record of them follows the new rates. A file the
    owner did edit since is left out of that, and Undo still refuses."""
    entry = None
    top = os.path.join(root, ".undo")
    for d in sorted(os.listdir(top), reverse=True) if os.path.isdir(top) else []:
        p = os.path.join(top, d, "undo.json")
        try:
            j = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if j.get("after"):
            entry = (p, j)
            break
    base = os.path.join(root, "findata")
    files = [layout.path(root, "rates.json"), layout.path(root, "accounts.json")]
    untouched = entry is not None and all(entry[1]["after"].get(os.path.relpath(f, base)) == _sha(f) for f in files)
    write()
    if untouched:
        p, j = entry
        for f in files:
            if os.path.exists(f):
                j["after"][os.path.relpath(f, base)] = _sha(f)
        json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def refresh(root, write=True, timeout=30, today=None, budget=None, keep_undo=False):
    """Fetch what plan() says is missing and merge it in. Returns (exit code, one line, how many
    rates were added or changed).

    `timeout` is the most one request may wait; `budget`, when given, the most all of them may
    take together (the app, which holds the page until they are done). `keep_undo` is for a fetch
    outside an import (the app, this script by hand): Undo of the last import keeps working.

    The table's `asof` is brought to the newest day the bank answered for, and at least to
    yesterday: the bank publishes a day's rate in its afternoon, so a morning fetch that found
    none for today asks for today again next time instead of leaving a hole."""
    if os.environ.get("FIRETOAD_OFFLINE"):
        return 0, "offline: exchange rates not fetched", 0
    prof = json.load(open(layout.path(root, "profile.json"), encoding="utf-8"))
    if money.home(prof) != "CAD":
        return 0, f"no exchange-rate source for a home currency of {money.home(prof)} yet", 0
    today = today or clock(root)[0]
    todo = plan(root, today)
    if not todo:
        if write:   # a rate the owner typed: the register's copies follow it too (D14)
            _keeping_undo(root, lambda: copy_holdings(root, today.isoformat())) if keep_undo \
                else copy_holdings(root, today.isoformat())
        return 0, "exchange rates up to date", 0
    if not write:
        return 0, "would fetch " + ", ".join(f"{c} {a} → {b}" for c, a, b in todo), 0
    doc = money.read(root)
    doc.setdefault("sources", {}).update(money.SOURCES)
    got, missing, failed, newest = {}, [], None, None
    t0 = time.monotonic()
    for cur, a, b in todo:
        left = None if budget is None else budget - (time.monotonic() - t0)
        if left is not None and left <= 0:
            failed = f"stopped after {budget} seconds"
            break
        try:
            pts = fetch(cur, a, b, timeout if left is None else max(1.0, min(timeout, left)))
        except Exception as e:  # noqa: BLE001 — the network: said, and the table stays
            failed = f"{type(e).__name__}: {e}"
            break
        if pts is None:
            missing.append(cur)
            continue
        if pts and not any(p[2] == "boc" for p in doc.get("rates", {}).get(cur, [])):
            # the bank's first rates replace a setup's stand-in from the broker
            doc["rates"][cur] = [p for p in doc["rates"].get(cur, []) if p[2] != "broker"]
        got[cur] = got.get(cur, 0) + money.add(doc, cur, pts)
        if pts:
            newest = max(newest or pts[-1][0], pts[-1][0])
    if failed is None:
        doc["asof"] = max(x for x in (doc.get("asof"), newest, (today - dt.timedelta(days=1)).isoformat()) if x)

    def put():
        if got or failed is None:
            money.write(root, doc)
        copy_holdings(root, today.isoformat())
    _keeping_undo(root, put) if keep_undo else put()
    parts = [f"{c} +{n}" for c, n in sorted(got.items()) if n]
    if missing:
        parts.append("not published by the Bank of Canada, type its rate: " + ", ".join(sorted(missing)))
    n = sum(got.values())
    if failed:
        return 1, "✗ exchange rates not fully fetched (" + failed + "); the last ones stay" + \
            (" — " + "; ".join(parts) if parts else ""), n
    return 0, "✓ exchange rates " + ("; ".join(parts) if parts else f"checked to {today}"), n


def main(argv):
    root = os.path.abspath(argv[1] if len(argv) > 1 and not argv[1].startswith("-") else ".")
    write = "--write" in argv
    today = dt.date.fromisoformat(os.environ["JADE_TODAY"]) if os.environ.get("JADE_TODAY") else None
    other = jlock.held_by_other(root) if write else None
    if other:
        print("  " + jlock.refusal(other)); return 1
    rc, line, _ = refresh(root, write=write, today=today, keep_undo=True)
    print("  " + line)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
