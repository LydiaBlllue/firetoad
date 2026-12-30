"""tracked.py — the accounts a gain can be told for (schema 29, FINANCE.md §7a).

A gain is what an account is worth less what was put into it. The holdings file gives both, the
value and the book value, and the activities export the deposits. A portfolio account with a typed
balance, or a savings account at a bank, gives the value alone. Both count in the portfolio, in net
worth and in FIRE progress. Neither counts here: until 2026-12-26 their whole balance was read as
money the market had added (issue 255).

So the two halves of Returns, the comparison with the benchmark, the change since the previous
update and the dry-powder share all read the accounts of `values`, on both sides of the sum.

Each snapshot of investment_history.json says which accounts it measured:

    cadInv     the whole portfolio at home, typed balances included (FIRE's own history)
    measured   the value of the accounts with a holdings file; null when an update made before
               schema 29 cannot be told apart
    accounts   {account key: value} of those accounts; a value is null on a snapshot from before
               29, which kept only the total, and there is no `accounts` where `measured` is null

With the accounts named, one that joins between two updates (a typed account whose first file
arrived) is money in and one that leaves (closed, or its purpose changed) is money out, at its
value: neither is a gain or a loss.

Pure: dicts in, answers out. No file is read here.
"""
import datetime

import live

FILE = "holdings_latest.csv"


def is_tracked(a):
    """In the portfolio, in use, and valued from a holdings file."""
    return a.get("role") == "grow" and a.get("src") == FILE and bool(a.get("id")) and not live.is_closed(a)


def values(accts, by_id):
    """{account key: value} of the tracked accounts. `by_id` is {account number: value in the home
    currency} from the holdings file; an account the file has no row for is not measured by it."""
    return {a["key"]: round(by_id[a["id"]], 2) for a in accts if is_tracked(a) and a["id"] in by_id}


def comparable(snap, now):
    """Did this snapshot measure the same accounts as `now` ({key: value})? If not, the difference
    between the two is an account's, not the market's."""
    return snap.get("measured") is not None and set(snap["accounts"]) == set(now)


def usable(snapshots):
    """The snapshots a comparison over time can stand on, oldest first: something was measured, and
    it is not the one before carried over."""
    out = []
    for h in sorted(snapshots, key=lambda h: h["date"]):
        if h.get("measured") and not (out and out[-1]["measured"] == h["measured"]):
            out.append(h)
    return out


def flows(snaps, moves, accts):
    """Money into and out of the measured accounts between the first of `snaps` and the last, as
    [day, amount], oldest first. `moves` is the broker's MoneyMovement rows as (day, account
    number, amount in the home currency).

    Between two snapshots the rows counted are those of the accounts in both. One that joined is
    its value in, on the later day; one that left is its value out, on the day after the earlier
    one, or its own rows where that value was not kept."""
    key_of = {a["id"]: a["key"] for a in accts if a.get("id")}
    out = []
    for a, b in zip(snaps, snaps[1:]):
        was, now = a["accounts"], b["accounts"]
        joined = set(now) - set(was)
        left = {k for k in set(was) - set(now) if was[k] is not None}
        out += [[b["date"], now[k]] for k in sorted(joined) if now[k] is not None]
        gone = (datetime.date.fromisoformat(a["date"]) + datetime.timedelta(days=1)).isoformat()
        out += [[gone, -was[k]] for k in sorted(left)]
        rows = (set(was) | set(now)) - joined - left
        out += [[day, amt] for day, num, amt in moves if key_of.get(num) in rows and a["date"] < day <= b["date"]]
    return sorted([day, round(amt, 2)] for day, amt in out if amt)
