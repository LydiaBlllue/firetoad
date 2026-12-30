#!/usr/bin/env python3
"""typed_account.py — an account no file shows, typed after the setup; or one typed by mistake, removed.

The setup lets the user type an account that has no statement: its bank, its name, today's
balance. After it there was no way to (2026-12-26): cash, or an account at a broker nothing here
reads, stayed out of net worth for good. This is that row as a verb both doors use, made by the
setup's own code (scaffold.typed_row, scaffold.build), so an account typed later is exactly the
one the setup would have written:

    python3 .claude/skills/setup/scripts/typed_account.py . --inst BMO --name "Rainy day" --kind Savings --balance 1200
    python3 .claude/skills/setup/scripts/typed_account.py . --inst BMO --name "Rainy day" --kind Savings --balance 1200 --write
    python3 .claude/skills/setup/scripts/typed_account.py . --remove bmo-rainyday --write

From then on it is any typed account: the monthly import asks for its balance, and its first
statement is attached to it (add_account.py), after which the statement's balance counts.

Removing is for an account typed by mistake. It takes the row out, as if it had not been typed.
An account that was really used is closed instead (close_account.py), so its history stays.
Refused, with the reason: an account a file reads or has read, money lent, and one a fund, a plan
line or a debt is tied to (point that elsewhere first).

A home or a car is not added here: it is something owned, not an account, and the Accounts page
lists none (DESIGN.md §4).

Then the page is rebuilt and the money checks run, as after every write.
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard", "scripts"))
import layout  # noqa: E402
import scaffold  # noqa: E402  the row, as the setup writes it
import jlock  # noqa: E402  one writer at a time, both doors
import live  # noqa: E402
import loans  # noqa: E402
import money  # noqa: E402  the home currency
import names  # noqa: E402
import rebuild  # noqa: E402
import verbs  # noqa: E402
import afterwrite  # noqa: E402  what follows every write
from balance import parse_amount  # noqa: E402  a number the way an app prints it
from clock import clock  # noqa: E402
from close_account import net_worth  # noqa: E402  the page's own sums, with one account out
from update import jload, jsave  # noqa: E402

# The kinds in the order the form lists them, and the purposes it offers. The register's own sets
# (scaffold.py) say what exists; tests hold this list to them.
KINDS = ("Chequing", "Savings", "Money market", "TFSA", "RRSP", "FHSA", "Non-registered", "Investment",
         "Brokerage", "Crypto", "Credit card", "Line of credit", "Loan", "Mortgage")
ROLES = tuple(r for r in scaffold.CHOSEN_ROLES if r != "none")


def choices():
    """What the form offers: each kind with the purpose its money starts with (None for a debt),
    and the purposes."""
    return {"kinds": [{"kind": k, "role": scaffold.default_axes({"kind": k}).get("role")} for k in KINDS],
            "roles": list(ROLES)}


def _start(root, say, **more):
    emit, lines = verbs.speaker(say)
    res = {"key": None, "name": None, "inst": None, "refused": None, "why": None,
           "written": False, "rebuilt": False, "findings": [], **more}

    def no(code, text):
        res["refused"], res["why"] = code, text
        emit("  ✗ " + text)
        return verbs.result(res, 1, lines)
    return os.path.abspath(root), emit, lines, res, no


def _taken(reg, inst, name, banked):
    """The account already in the register this one cannot stand beside: the same bank and name;
    the same name where both balances live in banks.json, which is joined by name (update.py); or
    money lent to someone of that name (loans.py)."""
    same = lambda a, b: (a or "").strip().casefold() == b.casefold()
    return next((r for r in reg["accounts"] if same(r.get("name"), name)
                 and (same(r.get("inst"), inst) or (banked and r.get("src") == "banks.json") or loans.is_loan(r))), None)


def add(root, inst, name, kind, role=None, balance=None, write=False, say=None):
    """Add one typed account (verbs.py). Returns rc, lines, and `key`, `name` (as every screen
    names it), `inst`, `balance`, `refused` (missing, kind, role, amount, name, setup, busy),
    `taken` (the name of the account that has it already, when refused for that) and `why`, `written`, `rebuilt` and `findings`."""
    root, emit, lines, res, no = _start(root, say, balance=None, taken=None)
    fd = lambda n: layout.path(root, n)
    inst, name = " ".join(str(inst or "").split()), " ".join(str(name or "").split())
    reg, profile = jload(fd("accounts.json"), None), jload(fd("profile.json"), {})
    if reg is None or profile.get("blank"):
        return no("setup", "this folder is not set up yet: the setup takes the first accounts")
    if not inst or not name:
        return no("missing", "an account needs its bank or broker and a name")
    if kind not in KINDS:
        return no("kind", f"{kind!r} is not a kind of account this adds: {', '.join(KINDS)}")
    if role and role not in ROLES:
        return no("role", f"{role!r} is not a purpose this offers: {', '.join(ROLES)}")
    bal = None
    if balance is not None and str(balance).strip():
        try:
            bal = parse_amount(balance)
        except (TypeError, ValueError):
            bal = math.nan
        if not math.isfinite(bal):
            return no("amount", f"{balance!r} is not an amount")

    acc = scaffold.with_purpose(scaffold.typed_row({"inst": inst, "name": name, "kind": kind, "balance": bal},
                                                   clock(root)[0].isoformat(), money.home(profile)), role)
    built = scaffold.build({"user": "—", "currency": money.home(profile), "accounts": [acc], "funds": []},
                           clock(root)[0].isoformat())
    row = json.loads(built[layout.rel("accounts.json")])["accounts"][0]
    hit = _taken(reg, inst, name, row["src"] == "banks.json")
    if hit:
        res["taken"] = hit["name"]
        return no("name", f"there is already an account named {hit['name']} ({hit['inst']})")
    row["key"] = scaffold.acc_key(row, {a.get("key") for a in reg["accounts"]})
    res.update(key=row["key"], name=names.account(row), inst=inst, balance=row["balance"])

    emit(f"=== add — {inst} {name} ({kind}) ===")
    emit(f"  balance {row['balance']:,.2f} {row['cur']} as of {row['asof']}" if row["balance"] is not None
         else "  no balance yet: the monthly import asks for it")
    if not write:
        emit("\n  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)
    other = jlock.held_by_other(root)
    if other:
        return no("busy", jlock.refusal(other))
    if row["src"] == "banks.json":
        new, banks = json.loads(built[layout.rel("banks.json")]), jload(fd("banks.json"), {"assets": [], "debts": []})
        for side in ("assets", "debts"):
            banks.setdefault(side, []).extend(new[side])
        jsave(fd("banks.json"), banks)
    reg["accounts"].append(row)
    jsave(fd("accounts.json"), reg)
    res["written"] = True
    return verbs.result(res, afterwrite.run(root, res, emit), lines)


def removable(acc, reg):
    """An account only the user's word is behind: typed, and in no document, so no file has read it."""
    return (acc.get("value") == "stated" and acc.get("src") in ("banks.json", "none", None) and not acc.get("ledger")
            and not loans.is_loan(acc) and acc.get("role") != "owed"
            and not any(acc.get("key") in (d.get("covers") or []) for d in reg.get("documents", [])))


def remove(root, key, write=False, say=None):
    """Take out one account typed by mistake (verbs.py). Returns rc, lines, and `key`, `name`,
    `inst`, `cur`, `balance`, `netBefore`, `netAfter`, `delta`, `tied` ([{kind, name}] when
    refused for that), `refused` (unknown, read, tied, sums, busy) and `why`, `written`,
    `rebuilt` and `findings`."""
    root, emit, lines, res, no = _start(root, say, cur=None, balance=None, netBefore=None, netAfter=None, delta=None, tied=[])
    fd = lambda n: layout.path(root, n)
    reg = jload(fd("accounts.json"), {"accounts": []})
    acc = next((a for a in reg["accounts"] if a.get("key") == key), None)
    if acc is None:
        return no("unknown", f"no account with key {key!r} in the register")
    who = f"{acc.get('inst')} {acc.get('name')}"
    res.update(key=key, name=names.account(acc), inst=acc.get("inst"), balance=acc.get("balance"),
               cur=acc.get("cur") or money.home(jload(fd("profile.json"), {})))
    if not removable(acc, reg):
        return no("read", f"{who} is not only typed by hand: if it is no longer used, close it instead")
    hold = live.tied(key, reg["accounts"], jload(fd("funds.json"), {}))
    if hold:
        res["tied"] = [{"kind": k, "name": n} for k, n in hold]
        return no("tied", f"{who} is still tied to {', '.join(f'the {k} {n!r}' for k, n in hold)}. Point that to another account first.")
    try:
        d = rebuild.load(root)
        res["netBefore"] = net_worth(d)
        res["netAfter"] = net_worth(d, key, clock(root)[0].isoformat())
    except SystemExit as e:
        return no("sums", f"the page cannot be built without {who}: {e}")
    res["delta"] = round(res["netAfter"] - res["netBefore"], 2)

    emit(f"=== remove — {who} ===")
    emit(f"  net worth {res['netBefore']:,.2f}  →  {res['netAfter']:,.2f}  ({res['delta']:+,.2f})")
    if not write:
        emit("\n  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)
    other = jlock.held_by_other(root)
    if other:
        return no("busy", jlock.refusal(other))
    if acc.get("src") == "banks.json":
        banks = jload(fd("banks.json"), {"assets": [], "debts": []})
        side = "debts" if acc.get("side") == "liability" else "assets"
        banks[side] = [x for x in banks.get(side, []) if not (x.get("account") == acc.get("name") and x.get("inst") == acc.get("inst"))]
        jsave(fd("banks.json"), banks)
    reg["accounts"] = [a for a in reg["accounts"] if a.get("key") != key]
    jsave(fd("accounts.json"), reg)
    res["written"] = True
    return verbs.result(res, afterwrite.run(root, res, emit), lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--inst", help="the bank or broker")
    ap.add_argument("--name", help="what the user calls the account")
    ap.add_argument("--kind", default="Savings", help=", ".join(KINDS))
    ap.add_argument("--role", help="what its money is for, when not its kind's own: " + ", ".join(ROLES))
    ap.add_argument("--balance", help="today's balance, in the home currency; left out, the import asks for it")
    ap.add_argument("--remove", metavar="KEY", help="take out an account typed by mistake")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.remove:
        return remove(a.root, a.remove, write=a.write, say=print)["rc"]
    return add(a.root, a.inst, a.name, a.kind, role=a.role, balance=a.balance, write=a.write, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
