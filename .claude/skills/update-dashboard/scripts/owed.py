"""owed.py — which monthly statements are due, and which never arrived. The one answer.

The monthly import's first step (fetch.py, status.py) and the Accounts page (rebuild.py
STMT_OWED) both read it here. Until 2026-12-30 each had a rule of its own: the import compared the
balances either side of a missing month and waited GRACE_DAYS for a new one; the page went by the
calendar alone, so a month the bank sent no statement for was "missing" there for good, one was
missing on the very day it closed, and one the user said cannot be had was asked for again.

A statement is missing when it is

  - due: a month after the last one filed, GRACE_DAYS past its closing day; or
  - in a gap: between two statements filed whose balances do not meet (statements.py). Balances
    that meet are continuous, whatever the dates: a bank sends none for a month with no activity.
    A gap the user said cannot be had is not asked for again.

What is due after the last statement cannot be told from a month the bank sent nothing for until
the next one arrives.
"""
import calendar
import datetime
import re

import live
import statements

# Days after a statement's closing day before it is owed: the bank issues the PDF a day or three
# after the period ends, and moves the closing day by a couple of days around weekends
# (2026-12-19, the maintainer chose 3: a card closing on the 19th was "missing December" on
# December 19, #245).
GRACE_DAYS = 3


def owed_through(day, today):
    """(year, month) of the newest statement owed today, for a document closing on `day`: a
    month's statement is owed from GRACE_DAYS after its closing day, the day taken as that
    month's last when the month is shorter (a 31st in February)."""
    y, m = today.year, today.month
    for _ in range(3):
        last = calendar.monthrange(y, m)[1]
        if today >= datetime.date(y, m, min(day, last)) + datetime.timedelta(days=GRACE_DAYS):
            return (y, m)
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return (y, m)


def months_after(ym, through):
    y, m = map(int, ym.split("-"))
    out = []
    while True:
        m += 1
        if m > 12:
            y, m = y + 1, 1
        if (y, m) > through:
            return out
        out.append(f"{y:04d}-{m:02d}")


def unavailable(decisions):
    """The ids of the gaps the user said cannot be had."""
    return {(d.get("gap") or {}).get("id") for d in decisions or []
            if d.get("kind") == "statement" and d.get("answer") == "Unavailable"}


def gaps_by_doc(documents, recs, decisions):
    """documents[].key -> the gaps of the accounts it covers still worth fetching: every gap
    statements.py finds, less the ones that cannot be had. An account two files carry (its
    statements, and a download) has its gap asked of its statements."""
    gone, out = unavailable(decisions), {}
    for g in statements.gaps(recs):
        if g["id"] in gone:
            continue
        mine = [d for d in documents if g["account"] in (d.get("covers") or []) and d.get("parser")]
        doc = next((d for d in mine if live.monthly(d)), None) or next(iter(mine), None)
        if doc:
            out.setdefault(doc["key"], []).append(g)
    return out


def of_document(doc, by_key, filed, gaps, today):
    """What one document still lacks, or None when it is never owed a month at a time (an export,
    a download, a person's ledger) or nothing more is owed at all (live.doc_end: every account it
    covers is closed — it was listed as missing every month, for good). `filed` is its months
    from filings.json, `gaps` its own from gaps_by_doc.

    last      the last month filed, or None
    after     the months owed after it; None when nothing was ever filed and nothing says from when
    gaps      the gaps between statements filed
    through   the newest month owed by today; a later one is not due yet
    end       the last month it printed a statement (`until`), or None"""
    end = live.doc_end(doc, by_key)
    if end == "" or not live.monthly(doc):
        return None
    through = owed_through(int(re.search(r"\d+", doc.get("closes") or "").group(0)), today)
    if end:
        through = min(through, tuple(map(int, end.split("-"))))
    have = sorted(filed or [])
    start = have[-1] if have else (doc.get("from") or None)
    if not start:
        after = None
    else:
        after = ([] if have or tuple(map(int, start.split("-"))) > through else [start]) + months_after(start, through)
    return {"last": have[-1] if have else None, "after": after, "gaps": gaps or [],
            "through": "%04d-%02d" % through, "end": end}


def missing_months(owed, filed):
    """Every month whose statement never arrived, for one of_document(): the ones owed after the
    last, and the ones that would have closed inside a gap."""
    inside = {m for g in owed["gaps"] for m in statements.closings(g)}
    return sorted((inside | set(owed["after"] or [])) - set(filed or []))


def for_page(documents, accounts, filed, recs, decisions, today):
    """{documents[].key: {"missing": [months], "through": month}} for every document owed one a
    month: what the Accounts page draws (STMT_OWED). A document not in it owes nothing."""
    by_key = {a.get("key"): a for a in accounts}
    holes, out = gaps_by_doc(documents, recs, decisions), {}
    for d in documents:
        got = of_document(d, by_key, filed.get(d["key"]), holes.get(d["key"]), today)
        if got:
            out[d["key"]] = {"missing": missing_months(got, filed.get(d["key"])), "through": got["through"]}
    return out
