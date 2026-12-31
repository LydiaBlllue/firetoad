"""broker.py — the two broker ledgers, and how a broker's file is read into them.

Every broker's holdings and activity land in the same two files, in one shape:

    holdings_latest.csv     what each account holds today, a row a position and a row a currency
                            of cash (HOLD_COLS); replaced account by account, never whole
    broker_activities.csv   how money moved: deposits, trades, dividends, tax, interest, fees
                            (ACT_COLS); only added to

The shape is Wealthsimple's, the first broker the tool read, so its two exports go in as they are.
Another broker's file is translated into it by its reader (parsers/ibkr.py), and nothing that
reads the ledgers needs to know which broker a row came from: an account's institution is the
register's to say (accounts.json `inst`, by the account's number), never a column here.

Until schema 28 (2026-12-14) the activity ledger was ws_activities.csv and the holdings export
replaced holdings_latest.csv whole, which would have wiped a second broker's positions at every
Wealthsimple import. Now a file replaces the positions of the accounts it speaks for and no other.
"""
import csv
import os

import layout

HOLD_COLS = [
    "Account Name", "Account Type", "Account Classification", "Account Number", "Symbol",
    "Exchange", "MIC", "Name", "Security Type", "Quantity", "Position Direction", "Market Price",
    "Market Price Currency", "Book Value (CAD)", "Book Value Currency (CAD)",
    "Book Value (Market)", "Book Value Currency (Market)", "Market Value",
    "Market Value Currency", "Market Unrealized Returns", "Market Unrealized Returns Currency",
]
ACT_COLS = [
    "effective_date", "effective_time", "settlement_date", "account_id", "account_type", "account_name",
    "activity_type", "activity_sub_type", "description", "direction", "symbol", "underlying symbol", "name",
    "currency", "quantity", "unit_price", "commission", "net_cash_amount",
]
HOLDINGS, ACTIVITIES = "holdings_latest.csv", "broker_activities.csv"


def read(path, kind, rate=None):
    """A broker's file, as {"holdings": [row] | None, "activities": [row] | None,
    "accounts": [account number], "asof": "YYYY-MM-DD" | None, "checks": [...]}.

    kind      identify.sniff_csv's word for it: "holdings" or "activities" (Wealthsimple's two
              exports, in the ledgers' shape already) or "ibkr" (an IBKR Activity Statement)
    rate      rate(cur, day) → the home currency per unit, for a book value IBKR gives in the
              position's currency only
    Raises parsers.ParseError when the file cannot be read, or does not add up."""
    if kind == "ibkr":
        from parsers import ibkr
        r = ibkr.read(path, rate)
        return {"holdings": r["holdings"], "activities": r["activities"], "accounts": [r["account"]],
                "asof": r["asof"], "checks": r["checks"], "statement": r}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    col = "Account Number" if kind == "holdings" else "account_id"
    accounts = list(dict.fromkeys(r.get(col) for r in rows if r.get(col)))
    return {"holdings": rows if kind == "holdings" else None, "activities": rows if kind == "activities" else None,
            "accounts": accounts, "asof": None, "checks": []}


def columns(p):
    """The header of a ledger on disk, [] when there is none yet."""
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return next(csv.reader(fh), None) or []


def _load(p):
    if not os.path.exists(p):
        return [], []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        return list(rd.fieldnames or []), [r for r in rd if any((v or "").strip() for v in r.values())]


def _grow(header, rows, default):
    """The ledger's header with every column these rows bring that it does not have yet, in the
    order they bring them (a broker adds a column now and then: 2026-12 'account_name')."""
    out = list(header or default)
    for r in rows:
        for c in r:
            if c is not None and c not in out:
                out.append(c)
    return out


def merge_holdings(root, rows, accounts):
    """Replace the positions of `accounts` with `rows`, keeping every other account's. A file
    speaks for every account it names and, for Wealthsimple's export, every account its document
    covers (an account sold down to nothing is not in the file and has to go too)."""
    p = layout.path(root, HOLDINGS)
    header, have = _load(p)
    gone = set(accounts)
    keep = [r for r in have if r.get("Account Number") not in gone]
    header = _grow(header, rows, HOLD_COLS)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, quoting=csv.QUOTE_ALL, extrasaction="ignore")
        w.writeheader()
        w.writerows({c: (r.get(c) or "") for c in header} for r in keep + list(rows))


def new_columns(root, rows):
    """The columns these activity rows bring that the ledger does not have yet ([] for a ledger
    not started): said while planning, added by merge_activities."""
    header = columns(layout.path(root, ACTIVITIES))
    return [c for c in _grow(header, rows, header) if header and c not in header]


def new_activities(root, rows):
    """The rows the ledger does not have yet. A row is the same row when every column both the
    ledger and the new rows carry agrees: a column just added is blank in the ledger's rows, so it
    cannot say two rows differ."""
    old, have = _load(layout.path(root, ACTIVITIES))
    rows = list(rows)
    brought = {c for r in rows for c in r if c is not None}
    header = _grow(old, rows, ACT_COLS)
    common = [c for c in header if c in brought and (not old or c in old)]
    key = lambda r: tuple((r.get(c) or "") for c in common)
    # Against the ledger only: two equal rows in one file are two real ones (two buys of the same
    # fund at the same price on one day), and a statement that overlaps the last one repeats rows
    # the ledger already has.
    seen = {key(r) for r in have}
    return [r for r in rows if key(r) not in seen]


def merge_activities(root, rows):
    """Add the rows the ledger does not have yet (new_activities). Returns how many were added."""
    p = layout.path(root, ACTIVITIES)
    old, have = _load(p)
    rows = list(rows)
    header = _grow(old, rows, ACT_COLS)
    added = new_activities(root, rows)
    out = sorted(have + added, key=lambda r: (r.get("effective_date") or "", r.get("effective_time") or ""))
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        w.writerows({c: (r.get(c) or "") for c in header} for r in out)
    return len(added)
