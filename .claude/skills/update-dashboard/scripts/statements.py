"""statements.py — one row per statement filed, and the gaps between them (schema 20).

    findata/ledgers/statements.csv: account, statement, from, to, opening, closing

WHY. Until 1.4.0 the import assumed every month arrived, in order: a statement whose opening
balance was not the ledger's last balance stopped the whole batch ("a statement in between is
missing"), for every account, with no way out when that month could never be had, and a card's
missing month was not noticed at all (2026-12-04). What a statement prints about itself — the
period it covers and the balance at each end — was read and thrown away, so nothing could say
whether two statements meet. This file keeps those four numbers, one row per statement, keyed by
the register's account key and the same statement tag the ledger rows and spending rows carry.

It is a fact (the facts layer): written only by the import's parse step, from what the statement
prints; never typed. A card's balances are as the statement prints them, owed positive. A bank's
download into a ledger has a row too, for the rows it adds (update.download_record), so a
statement → download → statement run is compared across the download like any other.

EVERY ACCOUNT A STATEMENT FEEDS HAS ITS ROWS (schema 30, 2026-12-30). An account that keeps no
rows of its own — a savings account, whose statement gives a balance and nothing else — was left
out until then, so nothing could say whether a month without a statement was one the user forgot
or one the bank sent nothing for. For such an account (balance_only) the row says that and no
more: its statements are never held for not meeting or for overlapping, since no row could be in
the books twice, and its gap leaves no month out of comparisons, since its money in and out was
never in them.

A GAP IS NOT STORED. It is what two neighbouring rows of one account say (FINANCE.md §4a):

    closing == next opening              continuous, whatever the dates (a bank that sends no
                                         statement for a month without activity)
    unequal, more than HOLE days apart   a gap: both statements are filed, the stretch between
                                         is missing, and every calendar month it touches is left
                                         out of comparisons
    unequal, touching or overlapping     a mismatch: the statement being added is held in inbox/

ONE DAY CAN BELONG TO TWO STATEMENTS (2026-12-08). Some banks print the day one statement
closes as the day the next one opens (RBC: "From June 25 to July 24", then "From July 24 to
August 25"), and a row of that day is in either, by the hour it posted. So two periods that
share only that boundary day meet there; they do not overlap. What proves they meet is the
balance, as everywhere: equal is continuous, unequal is a mismatch, and with a balance missing
nothing proves it, so the one being added is held as an overlap. Until then every such
statement was held beside its neighbour (a user's two RBC statements, kept in inbox/ at every
launch), and so was a bank's download whose first new row fell on the books' last day.

A pair with a balance missing on either side is not compared. Everything that needs the gaps —
the import's questions, rebuild's MONTH_SKIP, what is still to fetch (owed.py: the import page and the
Accounts page), D1 and D32 — calls gaps() here, so a statement uploaded late closes, shrinks or splits a gap everywhere
at once.
"""
import calendar
import csv
import datetime
import os

import layout

FILE = "statements.csv"
COLS = ["account", "statement", "from", "to", "opening", "closing"]
HOLE = 7          # days: a bank's closing day moves a day or two around a weekend (2026-12-06, the maintainer)
CENT = 0.005


def _num(v):
    if v in (None, ""):
        return None
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return None


def _date(s):
    return datetime.date.fromisoformat(s)


def record(account, statement, frm, to, opening, closing):
    return {"account": account, "statement": statement, "from": frm, "to": to,
            "opening": _num(opening), "closing": _num(closing)}


def load(root):
    p = layout.path(root, FILE)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return [record(r["account"], r["statement"], r["from"], r["to"], r.get("opening"), r.get("closing"))
                for r in csv.DictReader(fh) if r.get("account") and r.get("statement")]


def ordered(recs):
    return sorted(recs, key=lambda r: (r["account"], r["to"], r["from"], r["statement"]))


def save(root, recs):
    layout.ensure(root)
    fmt = lambda v: "" if v is None else f"{v:.2f}"
    with open(layout.path(root, FILE), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        for r in ordered(recs):
            w.writerow([r["account"], r["statement"], r["from"], r["to"], fmt(r["opening"]), fmt(r["closing"])])


def upsert(recs, new):
    """recs with `new` in place of any row of the same account and statement."""
    out = [r for r in recs if (r["account"], r["statement"]) != (new["account"], new["statement"])]
    return out + [new]


def balance_only(acc):
    """An account whose statement gives its balance and no rows: no ledger, and not a card."""
    return not (acc or {}).get("ledger") and not (acc or {}).get("spendTag")


def hole(prev, nxt):
    """Whole days strictly between two statements: 0 when one opens the day after the other
    closes, -1 when they share that day, less when they overlap."""
    return (_date(nxt["from"]) - _date(prev["to"])).days - 1


def judge(prev, nxt):
    """'continuous', 'gap', 'mismatch', or None when a balance is missing on either side."""
    if prev["closing"] is None or nxt["opening"] is None:
        return None
    if abs(prev["closing"] - nxt["opening"]) < CENT:
        return "continuous"
    return "gap" if hole(prev, nxt) > HOLE else "mismatch"


def overlaps(a, b):
    """Two periods with more in common than a boundary day (the module's note: that one day can
    belong to both)."""
    return a["from"] < b["to"] and b["from"] < a["to"]


def shares_day(prev, nxt):
    """The later one opens on the day the earlier one closes."""
    return prev["to"] == nxt["from"]


def unproven(prev, nxt):
    """They share the boundary day and a balance is missing: nothing says the day's rows are not
    in both."""
    return shares_day(prev, nxt) and judge(prev, nxt) is None


def of_account(recs, account):
    return sorted((r for r in recs if r["account"] == account), key=lambda r: (r["to"], r["from"]))


def place(recs, new):
    """Where `new` would sit among its account's rows: (previous, next, the rows it overlaps).
    A row of the same statement is not counted — that is the same statement dropped again."""
    mine = [r for r in of_account(recs, new["account"]) if r["statement"] != new["statement"]]
    over = [r for r in mine if overlaps(r, new)]
    rest = [r for r in mine if not overlaps(r, new)]
    prev = next((r for r in reversed(rest) if r["to"] <= new["from"]), None)       # the boundary day may be shared
    nxt = next((r for r in rest if r["from"] >= new["to"] and r is not prev), None)
    return prev, nxt, over


def fits(recs, new):
    """None if `new` can be filed beside what is there, else (why, other): 'overlap' (its period
    covers part of a statement already filed, or shares a neighbour's boundary day with no
    balance to prove they meet) or 'mismatch' (it meets a neighbour with a different balance).
    A gap on either side is fine: it is recorded, not refused."""
    prev, nxt, over = place(recs, new)
    if over:
        return "overlap", over[0]
    if prev and judge(prev, new) == "mismatch":
        return "mismatch", prev
    if nxt and judge(new, nxt) == "mismatch":
        return "mismatch", nxt
    if prev and unproven(prev, new):
        return "overlap", prev
    if nxt and unproven(new, nxt):
        return "overlap", nxt
    return None


def gap_id(g):
    return f"{g['account']}:{g['from']}:{g['to']}"


def gaps(recs):
    """Every gap, oldest first within each account: {account, from, to, before, after, diff, prev,
    next, id}. `from`/`to` are the first and last day missing; `before` is what the earlier
    statement closed at, `after` what the later one opened at, `diff` the net movement nobody has
    the rows for.

    Each is compared with the one before it that reaches furthest. A balance-only account may have
    a download over months its statements also cover (nothing is held for that), and the days the
    download covers are not missing."""
    out = []
    for acc in sorted({r["account"] for r in recs}):
        mine = sorted(of_account(recs, acc), key=lambda r: (r["from"], r["to"]))
        reach = mine[0]
        for b in mine[1:]:
            a = reach
            if b["to"] <= a["to"]:
                continue                                # inside what is already covered
            reach = b
            if judge(a, b) != "gap":
                continue
            g = {"account": acc,
                 "from": (_date(a["to"]) + datetime.timedelta(days=1)).isoformat(),
                 "to": (_date(b["from"]) - datetime.timedelta(days=1)).isoformat(),
                 "before": a["closing"], "after": b["opening"], "diff": round(b["opening"] - a["closing"], 2),
                 "prev": a["statement"], "next": b["statement"]}
            g["id"] = gap_id(g)
            out.append(g)
    return out


def mismatches(recs):
    """Neighbours already filed that do not meet: what D32 reports (the import never files one)."""
    out = []
    for acc in sorted({r["account"] for r in recs}):
        mine = of_account(recs, acc)
        for a, b in zip(mine, mine[1:]):
            if overlaps(a, b) or judge(a, b) == "mismatch" or unproven(a, b):
                out.append((a, b))
    return out


def months(g):
    """Every calendar month (YYYY-MM) a gap touches."""
    d, end, out = _date(g["from"]).replace(day=1), _date(g["to"]), []
    while d <= end:
        out.append(d.strftime("%Y-%m"))
        d = (d + datetime.timedelta(days=32)).replace(day=1)
    return out


def closings(g):
    """The months (YYYY-MM) whose statement would have closed inside a gap: its last day, and the
    same day of each month before, while still inside. A gap from May 6 to June 5 is June's
    statement, though it touches May."""
    end, first, out = _date(g["to"]), _date(g["from"]), []
    d = end
    while d >= first:
        out.append(d.strftime("%Y-%m"))
        d = month_before(d)
    return out[::-1]


def breaks(recs):
    """{(statement before, statement after)} for every gap: where a ledger's balance chain is
    allowed to jump (D1), because the rows between were never had."""
    return {(g["prev"], g["next"]) for g in gaps(recs)}


def month_before(d):
    """The same day a month earlier (that month's last day when it is shorter)."""
    y, m = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def first_from(to):
    """Where a statement that closes on `to` opens when nothing before it says: the day after the
    same date a month before (rebuild's first-month rule reads it the same way)."""
    return (month_before(_date(to)) + datetime.timedelta(days=1)).isoformat()


def from_ledger(rows, account):
    """Records for a ledger's statements, from the rows alone: what the migration writes for a
    statement no parser can read again (an archive copy that is gone or unreadable). The opening
    is the first row's balance before its amount, the closing the last row's balance, the period
    ends on the tag's date and starts the day after the statement before it ends (for the first,
    a month before it closes, or on its first row if that is earlier)."""
    by = {}
    for r in rows:
        if r.get("statement"):
            by.setdefault(r["statement"], []).append(r)
    out, prev_to = [], None
    for tag in sorted(by, key=lambda t: t[-8:]):
        sel = by[tag]
        end = f"{tag[-8:-4]}-{tag[-4:-2]}-{tag[-2:]}"
        try:
            _date(end)
        except ValueError:
            continue
        start = (_date(prev_to) + datetime.timedelta(days=1)).isoformat() if prev_to else first_from(end)
        start = min(start, min(r["date"] for r in sel))
        try:
            opening = round(float(sel[0]["balance"]) - float(sel[0]["amount"]), 2)
            closing = round(float(sel[-1]["balance"]), 2)
        except (TypeError, ValueError, KeyError):
            opening = closing = None
        out.append(record(account, tag, start, end, opening, closing))
        prev_to = end
    return out
