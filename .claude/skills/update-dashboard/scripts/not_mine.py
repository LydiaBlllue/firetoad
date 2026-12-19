#!/usr/bin/env python3
"""not_mine.py — say an account a broker's export lists is not the user's money.

A broker's export lists every account its login can see. One opened there for someone else — a
spouse's, a child's — is added by the import like any other (update.broker_accounts, 2026-12-14:
an account the export lists is no longer asked about), and from then on its money is in net
worth and the portfolio. Until 2026-12-16 only the setup could say an account was not the
user's; after it, the app had no way to take such an account out of every total. This is that
way, a verb both doors use:

    python3 .claude/skills/update-dashboard/scripts/not_mine.py . ws-tfsa-2              # say what would change
    python3 .claude/skills/update-dashboard/scripts/not_mine.py . ws-tfsa-2 --write

The account is named by its register key. It is taken out of the register's accounts, and out of
the documents that covered it, and named in `notOwned` by its number, as the setup does: every
read of a broker's file drops it (rebuild.load), the next export that lists it does not add it
again (update.broker_accounts), and nothing the files said about it is deleted — the export's
rows stay where they are, counted nowhere (FINANCE.md §8a).

Only an account whose balance a broker's export carries (`value: export`): an account the user
has used and stopped using is closed instead (close_account.py), so its history stays theirs.
Refused, with the reason: money lent, an account with no number to name it by, and one a fund,
a plan line or a debt is tied to (point that elsewhere first).

Before anything is written it says what this does to net worth, from the same sums the page is
built with. Then the page is rebuilt and the money checks run, as after every write.
"""
import argparse
import os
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
import afterwrite  # noqa: E402  what follows every write
from clock import clock  # noqa: E402
from close_account import net_worth  # noqa: E402  the page's own sums, with one account out
from update import jload, jsave  # noqa: E402


def run(root, key, write=False, say=None):
    """Take one account out as not the user's (verbs.py). Returns rc, lines, and `key`, `name`,
    `inst`, `cur`, `balance`, `asof`, `netBefore`, `netAfter`, `delta`, `tied` ([{kind, name}]
    when refused for that), `refused` (a short code) and `why` (the reason, in words),
    `written`, `rebuilt` and `findings`."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    fd = lambda n: layout.path(root, n)
    res = {"key": key, "name": None, "inst": None, "cur": None, "balance": None, "asof": None,
           "netBefore": None, "netAfter": None, "delta": None, "tied": [], "refused": None, "why": None,
           "written": False, "rebuilt": False, "findings": []}

    def no(code, text):
        res["refused"], res["why"] = code, text
        emit("  ✗ " + text)
        return verbs.result(res, 1, lines)

    reg = jload(fd("accounts.json"), {"accounts": []})
    acc = next((a for a in reg.get("accounts", []) if a.get("key") == key), None)
    if acc is None:
        return no("unknown", f"no account with key {key!r} in the register")
    res.update(name=acc.get("name"), inst=acc.get("inst"), cur=acc.get("cur") or money.home(jload(fd("profile.json"), {})),
               balance=acc.get("balance"), asof=acc.get("asof"))
    who = f"{acc.get('inst')} {acc.get('name')}"
    if loans.is_loan(acc) or acc.get("role") == "owed":
        return no("loan", f"{who} is money lent, not an account a broker's file lists")
    if acc.get("value") != "export":
        return no("own", f"{who} is not an account a broker's file lists: if it is no longer used, close it instead")
    if not acc.get("id"):
        return no("number", f"{who} has no number to name it by, so the next export could not leave it out")
    hold = live.tied(key, reg.get("accounts", []), jload(fd("funds.json"), {}))
    if hold:
        res["tied"] = [{"kind": k, "name": n} for k, n in hold]
        names = ", ".join(f"the {k} {n!r}" for k, n in hold)
        return no("tied", f"{who} is still tied to {names}. Point that to another account first.")

    today = clock(root)[0].isoformat()
    try:
        d = rebuild.load(root)
        res["netBefore"] = net_worth(d)
        res["netAfter"] = net_worth(d, key, today)
    except SystemExit as e:
        return no("sums", f"the page cannot be built without {who}: {e}")
    res["delta"] = round(res["netAfter"] - res["netBefore"], 2)

    emit(f"=== not the user's — {who} ===")
    bal = acc.get("balance")
    emit(f"  its balance, {bal:,.2f} {res['cur']}, leaves every total" if isinstance(bal, (int, float))
         else "  it has no balance on record")
    emit(f"  net worth {res['netBefore']:,.2f}  →  {res['netAfter']:,.2f}  ({res['delta']:+,.2f})")
    if not write:
        emit("\n  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)

    other = jlock.held_by_other(root)
    if other:
        emit(jlock.refusal(other))
        res["refused"] = "busy"
        return verbs.result(res, 1, lines)
    reg["accounts"] = [a for a in reg["accounts"] if a.get("key") != key]
    for doc in reg.get("documents", []):
        if key in (doc.get("covers") or []):
            doc["covers"] = [k for k in doc["covers"] if k != key]
    reg.setdefault("notOwned", []).append({"id": acc["id"], "inst": acc.get("inst"), "name": acc.get("name"),
                                           "whose": "", "why": f"{today}: not the user's money, said after the setup",
                                           "asof": today})
    jsave(fd("accounts.json"), reg)
    res["written"] = True
    return verbs.result(res, afterwrite.run(root, res, emit), lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("key", help="the account's key in accounts.json")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    return run(a.root, a.key, write=a.write, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
