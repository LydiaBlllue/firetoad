"""live.py — is this account still in use (FINANCE.md §8a, closed accounts).

An account the user has closed carries `closed`, the day it stopped (accounts.json). The row
stays: its ledger, its filed statements and the transfers to it are history, and money moved to
it is still money moved between the user's own accounts. What changes from that day is one
thing, and every reader asks it here so no two of them answer differently: **the account is in
no total, and nothing is asked of it** — not its next statement, not a fresher balance, and it
does not hold back how far the data counts as complete.

Until 2026-12-06 there was no such thing: a closed account kept its last balance in net worth for
good, its statement was listed as still to get every month (so the app opened on the panel at
every launch), and a closed card froze "complete to" at its last statement, which stopped the
usual month, the baseline and the savings rate from advancing (measured on the demo: the card's
last statement of 20 August held "complete to" at July).

A document can stop while its account goes on: a card replaced by another product keeps its
balance and its history, and prints no more statements. That is the document's `until`, the last
month it printed one (1.5.0, where only the list of files still to fetch read it, so the page went
on showing its months as missing and it went on holding back "complete to"). Both ends are
answered here, by `doc_end` and `doc_done`, and nothing else reads `closed` or `until` to decide
what is asked.

Pure: dicts in, answers out. No file is read here.
"""
import datetime
import re


def closed_on(acct):
    """The day the account was closed, as written, or None while it is in use."""
    return (acct or {}).get("closed") or None


def is_closed(acct):
    return bool(closed_on(acct))


def open_accounts(accts):
    return [a for a in accts or [] if not is_closed(a)]


def holdings_in_use(rows, accts):
    """The broker's positions with those of closed accounts out of them. An export on file from
    before the account was closed still lists it, and would go on showing what it held. Its
    activities are not touched: what was deposited and earned is history."""
    gone = {a.get("id") for a in accts or [] if is_closed(a) and a.get("src") == "holdings_latest.csv"}
    return [r for r in rows or [] if r.get("Account Number") not in gone] if gone else rows


def foreign_in_use(fj, accts, fund_types=("bond_fund", "equity_fund")):
    """foreign.json as every total reads it: the rows of closed accounts out of it, and its
    `total` and `summary` less what those rows held. The file itself keeps them, as the register
    keeps a closed account's last balance: that is the record.

    A register row stands for every row of foreign.json at its institution (rebuild.py and D14
    match them by `inst`), so an institution is out when every register row that names it is
    closed. Until 2026-12-07 a closed account abroad left the items it is counted from and stayed
    in the file's total, which net worth adds whole: the two cuts of net worth stopped agreeing
    and the rebuild refused, or, with another account abroad beside it, went on counting it."""
    mine = [a for a in accts or [] if a.get("src") == "foreign.json"]
    shut = {a.get("inst") for a in mine if is_closed(a)} - {a.get("inst") for a in mine if not is_closed(a)}
    rows = (fj or {}).get("accounts") or []
    out = [x for x in rows if x.get("inst") in shut]
    if not out:
        return fj
    less = sum(x.get("value") or 0 for x in out)
    cash_less = sum(x.get("value") or 0 for x in out if x.get("type") not in fund_types)
    total = round((fj.get("total") or 0) - less, 2)
    res = dict(fj, accounts=[x for x in rows if x.get("inst") not in shut], total=total)
    if isinstance(fj.get("summary"), dict):
        cash = round((fj["summary"].get("cash") or 0) - cash_less, 2)
        res["summary"] = dict(fj["summary"], cash=cash, invested=round(total - cash, 2),
                              cash_share_pct=round(cash / total * 100, 1) if total else 0)
    return res


def valid_month(s):
    """`until` is a month (YYYY-MM), or it is nothing this module can read."""
    return bool(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(s or "")))


def doc_end(doc, by_key):
    """Where a document stops being expected, one of three answers:

    - None: it goes on.
    - "": nothing more is owed, not even a month it never filed — every account it covers is
      closed. One file can carry several accounts (a holdings export, a two-account statement):
      it ends only when every one of them is closed. A document that names no account, or one
      the register does not have, is not this rule's to end.
    - a month (YYYY-MM): its `until`, the last month it printed a statement. The months up to it
      are still owed, none after. An `until` that is not a month is read as none (D33 says so).

    Closed accounts come first: a closed account's document owes nothing, whatever its `until`."""
    covers = [by_key.get(k) for k in (doc or {}).get("covers") or []]
    known = [a for a in covers if a is not None]
    if known and all(is_closed(a) for a in known):
        return ""
    u = (doc or {}).get("until")
    return u if valid_month(u) else None


def monthly(doc):
    """Is this document owed once a month — a statement a bank prints on its closing day, a PDF?
    A download or an export is not: it is a span of rows or a snapshot of positions, taken on any
    day, and one taken later covers what an earlier one would have. It is owed only when the
    balance it carries has grown old (status.py, one cycle), never month by month. A person's
    ledger is asked for by a question, never owed.

    One answer for the panel's list (status.py), the list of statements to fetch (fetch.py) and
    the page's months (rebuild.py `monthly`, docMonth). Until 2026-12-16 the page counted an
    export by the month it was filed in, the panel by how old its balance was, and an activities
    export downloaded on 14 December, holding every day of November, left November "missing"."""
    d = doc or {}
    return (str(d.get("file") or "").lower().endswith(".pdf") and not d.get("counterparty")
            and bool(re.search(r"\d+", str(d.get("closes") or ""))))


def doc_live(doc, by_key, month):
    """Is this document's statement for `month` (YYYY-MM, or a day in it) still expected."""
    end = doc_end(doc, by_key)
    return end is None or str(month)[:7] <= end


def carried_by(acct, docs):
    return [d for d in docs or [] if (acct or {}).get("key") in (d.get("covers") or [])]


def acct_asked(acct, docs, by_key, month):
    """Is anything still asked of this account in `month`: not once it is closed, and not once
    every document that carries it has ended. An account no document carries (a balance typed
    each month) is asked while it is open."""
    if is_closed(acct):
        return False
    mine = carried_by(acct, docs)
    return not mine or any(doc_live(d, by_key, month) for d in mine)


def doc_done(doc, by_key, filed):
    """True when this document reports nothing further: every account it covers is closed, or it
    has an `until` and that month's statement is filed. `filed` is filings.json's {document key:
    [months]}. The page asks the same of the same two facts (docDone: DOC_ENDED and SUBMITTED),
    so the rebuild and the page cannot answer differently; until 2026-12-07 the rebuild went by
    the day the account's newest statement closes instead."""
    end = doc_end(doc, by_key)
    if end is None:
        return False
    return end == "" or end in ((filed or {}).get((doc or {}).get("key")) or [])


def acct_reached(acct, docs, by_key, filed):
    """True when this account reports nothing further: it is closed, or every document that
    carries it is done (doc_done). Such an account holds back nothing — not how far the data
    counts as complete. One whose last statement is still missing goes on holding it back: that
    month's spending is not all in. An account no document carries goes on."""
    if is_closed(acct):
        return True
    mine = carried_by(acct, docs)
    return bool(mine) and all(doc_done(d, by_key, filed) for d in mine)


def tied(key, accounts, funds):
    """What still points at this account, as (kind, name): a fund that sits on it, a plan line
    that pays it or saves into it, a debt secured against it. An account with any of these cannot
    simply stop counting: the fund, the line or the debt would point at nothing."""
    out = []
    plan = (funds or {}).get("plan") or {}
    for f in plan.get("funds") or (funds or {}).get("funds") or []:
        if f.get("account") == key:
            out.append(("fund", f.get("name") or f.get("key")))
    for f in plan.get("flows") or []:
        if key in (f.get("to"), f.get("pays")):
            out.append(("flow", f.get("name") or f.get("key")))
    for a in accounts or []:
        if a.get("against") == key and not is_closed(a):
            out.append(("debt", a.get("name") or a.get("key")))
    return out


def valid_day(s):
    """`closed` is a real day (YYYY-MM-DD), or it is nothing this module can read."""
    try:
        return datetime.date.fromisoformat(str(s)) and len(str(s)) == 10
    except ValueError:
        return False


def after_close(acct, day):
    """True when `day` (YYYY-MM-DD) is later than the day the account was closed: a statement or a
    row dated so is not history, it says the account is in use after all."""
    c = closed_on(acct)
    return bool(c and day and str(day)[:10] > c)
