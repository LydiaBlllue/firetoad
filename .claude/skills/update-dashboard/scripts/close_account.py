#!/usr/bin/env python3
"""close_account.py — say an account is closed, or open it again.

A bank account is closed, a card is cancelled, and nothing in the files says so: the statements
just stop. Until 2026-12-06 the tool had no word for it, so the account's last balance stayed in net
worth for good, its statement was asked for every month, and a closed card held back how far the
data counted as complete. This is that word, as a verb both doors use:

    python3 .claude/skills/update-dashboard/scripts/close_account.py . bmo-sav-9032                  # say what would change
    python3 .claude/skills/update-dashboard/scripts/close_account.py . bmo-sav-9032 --date 2026-12-06 --write
    python3 .claude/skills/update-dashboard/scripts/close_account.py . bmo-sav-9032 --reopen --write

The account is named by its register key. Closing writes one thing, `closed` (the day), on its
row in accounts.json; reopening takes it away. Nothing else is touched: the row, its ledger, its
filed statements and its last balance stay, because they are history and because money moved to
the account is still money moved between the owner's own accounts. From then on the account is in
no total and nothing is asked of it (live.py, FINANCE.md §8a).

Before anything is written it says what closing does to net worth, from the same sums the page is
built with: the net worth today, and the net worth with this account out of it.

Refused, with the reason: a day that is not a day, or in the future, or earlier than the account's
own newest data; an account that a fund sits on, a plan line pays or saves into, or a debt is
secured against (point that elsewhere first); money lent (settle the loan instead).

Then the page is rebuilt and the money checks run, as after every write. A rebuild that fails is
said as that: the day is written, the page is not rebuilt, and the run ends in 2.
"""
import argparse
import copy
import datetime
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout  # noqa: E402
import jlock  # noqa: E402  one writer at a time, both doors
import live  # noqa: E402
import loans  # noqa: E402
import money  # noqa: E402  the home currency
import rebuild  # noqa: E402
import verbs  # noqa: E402
from clock import clock  # noqa: E402
from update import jload, jsave  # noqa: E402

CHECKS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "workspace-checks", "scripts")


def newest_data(root, acc):
    """The newest day the files carry for this account: its register date, and its ledger's last
    row when it has one."""
    days = [acc.get("asof") or ""]
    if acc.get("ledger"):
        try:
            import csv
            with open(layout.path(root, acc["ledger"]), encoding="utf-8") as fh:
                days += [r.get("date") or "" for r in csv.DictReader(fh)]
        except OSError:
            pass
    return max(days) or None


def net_worth(d, key=None, closed=None):
    """Net worth as the page computes it, the money abroad included; with `key`, as it would be
    with that account closed (`closed`, the day) or in use again (no day). `d` is the files as
    rebuild.load read them: what a closed account held is taken out by derive, not on reading, so
    the same files answer both."""
    if key:
        d = dict(d, accounts=copy.deepcopy(d["accounts"]))
        for a in d["accounts"]["accounts"]:
            if a.get("key") == key:
                if closed:
                    a["closed"] = closed
                else:
                    a.pop("closed", None)      # a reopen: as it would be in use again
    out = rebuild.derive(d)
    # the home side and the money abroad, each rounded once, as the page's header adds them
    return out["INVEST"]["netWorth"] + (out["FOREIGN"].get("inHome") or 0)


def ran(root, script, args):
    """Run one of the scripts that follow a write. Returns (ok, its output, the reason it failed
    in one line)."""
    p = subprocess.run([sys.executable, script] + args, cwd=root, capture_output=True, text=True)
    out, err = (p.stdout if isinstance(p.stdout, str) else ""), (p.stderr if isinstance(p.stderr, str) else "")
    why = next((l.strip() for l in reversed((out + "\n" + err).splitlines()) if l.strip()), f"exit {p.returncode}")
    return p.returncode == 0, out, why


def run(root, key, date=None, reopen=False, write=False, say=None):
    """Close or reopen one account (verbs.py). Returns rc, lines, and `key`, `name`, `inst`,
    `kind`, `side`, `cur`, `balance` and `asof` (the account's last balance, its own currency, as
    the register has it; a row that names no currency is in the home currency), `closed` (the day, or None after a reopen), `was` (the day it had been
    closed on, for a reopen), `earliest` and `today` (the days a closing day may lie between: the
    account's own newest data, and today, or that data's day where it is the later), `netBefore`, `netAfter`, `delta`, `tied` ([{kind,
    name}] when refused for that), `refused` (a short code when refused) and `why` (the reason, in words), `written`, `rebuilt`
    (False when the day was written and the rebuild after it failed) and `findings`."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    fd = lambda n: layout.path(root, n)
    res = {"key": key, "name": None, "inst": None, "kind": None, "side": None, "cur": None, "balance": None, "asof": None,
           "closed": None, "was": None, "earliest": None, "today": None, "netBefore": None, "netAfter": None, "delta": None, "tied": [], "refused": None, "why": None,
           "written": False, "rebuilt": False, "findings": []}

    def no(code, text):
        res["refused"], res["why"] = code, text
        emit("  ✗ " + text)
        return verbs.result(res, 1, lines)

    reg = jload(fd("accounts.json"), {"accounts": []})
    acc = next((a for a in reg.get("accounts", []) if a.get("key") == key), None)
    if acc is None:
        return no("unknown", f"no account with key {key!r} in the register")
    res.update(name=acc.get("name"), inst=acc.get("inst"), kind=acc.get("kind"), side=acc.get("side"),
               cur=acc.get("cur") or money.home(jload(fd("profile.json"), {})), balance=acc.get("balance"), asof=acc.get("asof"), was=live.closed_on(acc))
    who = f"{acc.get('inst')} {acc.get('name')}"
    today = clock(root)[0]

    if reopen:
        if not live.is_closed(acc):
            return no("open", f"{who} is not closed")
        day = None
    else:
        if live.is_closed(acc):
            return no("closed", f"{who} was already closed on {acc['closed']}")
        if loans.is_loan(acc) or acc.get("role") == "owed":
            return no("loan", f"{who} is money lent: what is owed is derived from its agreed figure and the repayments. "
                              f"Settle the loan instead of closing it.")
        newest = newest_data(root, acc)
        # The day lies between the account's own newest data and today. Data dated after "today"
        # exists only in the demo, whose clock is its newest bank fact while its broker's export
        # is a day later (clock.py): there the last day is that data's, or the range would be
        # empty and the demo's broker accounts could not be closed at all (D33 reads it the same).
        last = max(today.isoformat(), newest[:10]) if newest else today.isoformat()
        day = str(date)[:10] if date else last
        res.update(earliest=newest[:10] if newest else None, today=last)
        if not live.valid_day(day):
            return no("date", f"{date!r} is not a date (YYYY-MM-DD)")
        if day > last:
            return no("future", f"{day} is in the future")
        if newest and day < newest[:10]:
            return no("early", f"{who} has data to {newest[:10]}, after {day}. Close it on that day or later.")
        hold = live.tied(key, reg.get("accounts", []), jload(fd("funds.json"), {}))
        if hold:
            res["tied"] = [{"kind": k, "name": n} for k, n in hold]
            names = ", ".join(f"the {k} {n!r}" for k, n in hold)
            return no("tied", f"{who} is still tied to {names}. Point that to another account first, then close this one.")
    res["closed"] = day

    # The page's own sums, before and after. They refuse a register whose two cuts of net worth
    # disagree (SystemExit, DESIGN.md §4); that is a reason not to write, said as one.
    try:
        d = rebuild.load(root)
        res["netBefore"] = net_worth(d)
        res["netAfter"] = net_worth(d, key, day)
    except SystemExit as e:
        return no("sums", f"the page cannot be built with {who} {'open again' if reopen else 'closed'}: {e}")
    res["delta"] = round(res["netAfter"] - res["netBefore"], 2)

    bal = acc.get("balance")
    emit(f"=== {'reopen' if reopen else 'close'} — {who} ===")
    if reopen:
        emit(f"  closed on {res['was']}; open again, it counts as {bal:,.2f} {res['cur']} (as of {acc.get('asof')})"
             if isinstance(bal, (int, float)) else f"  closed on {res['was']}; open again")
    else:
        emit(f"  its last balance is {bal:,.2f} {res['cur']} (as of {acc.get('asof')}); closed on {day}, it counts as 0"
             if isinstance(bal, (int, float)) else f"  closed on {day}; it has no balance on record")
    emit(f"  net worth {res['netBefore']:,.2f}  →  {res['netAfter']:,.2f}  ({res['delta']:+,.2f})")
    if not write:
        emit("\n  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)

    other = jlock.held_by_other(root)
    if other:
        emit(jlock.refusal(other))
        res["refused"] = "busy"
        return verbs.result(res, 1, lines)
    if reopen:
        acc.pop("closed", None)
    else:
        acc["closed"] = day
    jsave(fd("accounts.json"), reg)
    res["written"] = True
    # What follows a write, each asked whether it finished: a rebuild that failed leaves the old
    # page, and saying "rebuilt" over it was the one thing here that was not true (2026-12-07).
    res["rebuilt"], _, why = ran(root, os.path.join(HERE, "rebuild.py"), [".", "--write"])
    failed = [] if res["rebuilt"] else [f"✗ the rebuild failed: {why}"]
    ok, _, why = ran(root, os.path.join(HERE, "preflight.py"), [".", "--reseed"])
    if not ok:
        failed.append(f"✗ preflight.py did not finish: {why}")
    ok, out, why = ran(root, os.path.join(CHECKS, "check_data.py"), [".", "--money"])
    res["findings"] = failed + [l.strip() for l in out.splitlines() if l.strip().startswith(("✗", "⚠"))]
    if not ok and not any(f.startswith("✗") for f in res["findings"][len(failed):]):
        res["findings"].append(f"✗ check_data.py did not finish: {why}")     # it failed without naming a finding
    emit(("  written; the page is rebuilt." if res["rebuilt"] else "  written; the page is NOT rebuilt.")
         + ("" if not res["findings"] else "\n  the checkers found:" if res["rebuilt"] and not failed else "\n  what went wrong:"))
    for f in res["findings"]:
        emit("  " + f)
    return verbs.result(res, 2 if any(f.startswith("✗") for f in res["findings"]) else 0, lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("key", help="the account's key in accounts.json")
    ap.add_argument("--date", help="the day it was closed (default: today)")
    ap.add_argument("--reopen", action="store_true", help="the account is in use after all")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    return run(a.root, a.key, date=a.date, reopen=a.reopen, write=a.write, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
