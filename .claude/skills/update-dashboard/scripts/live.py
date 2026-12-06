"""live.py — is this account still in use (FINANCE.md §8a, closed accounts).

An account the owner has closed carries `closed`, the day it stopped (accounts.json). The row
stays: its ledger, its filed statements and the transfers to it are history, and money moved to
it is still money moved between the owner's own accounts. What changes from that day is one
thing, and every reader asks it here so no two of them answer differently: **the account is in
no total, and nothing is asked of it** — not its next statement, not a fresher balance, and it
does not hold back how far the data counts as complete.

Until 2026-12-06 there was no such thing: a closed account kept its last balance in net worth for
good, its statement was listed as still to get every month (so the app opened on the panel at
every launch), and a closed card froze "complete to" at its last statement, which stopped the
usual month, the baseline and the savings rate from advancing (measured on the demo: the card's
last statement of 20 August held "complete to" at July).

Pure: dicts in, answers out. No file is read here.
"""
import datetime


def closed_on(acct):
    """The day the account was closed, as written, or None while it is in use."""
    return (acct or {}).get("closed") or None


def is_closed(acct):
    return bool(closed_on(acct))


def open_accounts(accts):
    return [a for a in accts or [] if not is_closed(a)]


def doc_live(doc, by_key):
    """A document is still expected while any account it covers is in use. One file can carry
    several accounts (a holdings export, a two-account statement): it ends only when every one of
    them is closed. A document that names no account, or one the register does not have, is left
    to whoever asked — it is not this rule's to end."""
    covers = [by_key.get(k) for k in (doc or {}).get("covers") or []]
    known = [a for a in covers if a is not None]
    return not known or any(not is_closed(a) for a in known)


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
