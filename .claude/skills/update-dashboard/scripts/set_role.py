#!/usr/bin/env python3
"""set_role.py — say what an account's money is for, after the setup.

The interview asks once what each account is for — cash on hand, long-term investments, set
aside for something, or a non-financial asset — and until 2026-12-11 nothing could change the
answer but a chat editing the register by hand. The answer decides a great deal: only
long-term money is the portfolio, the FIRE target is measured against it, and money set aside
(a first home, an emergency fund) is in neither. This is that change, as a verb both doors use:

    python3 .claude/skills/update-dashboard/scripts/set_role.py . ws-fhsa-1 set-aside           # say what would change
    python3 .claude/skills/update-dashboard/scripts/set_role.py . ws-fhsa-1 set-aside --write

The account is named by its register key, the purpose by its role: buffer, grow, set-aside,
none. It writes three things on the account's row in accounts.json: `role`; `reach`, which
follows from it (scaffold.reach_for, the interview's own rule); and `roleChanged`, the day. An
update recorded before that day counted the account the old way, so the Portfolio page does not
compare today's figures with it. Net worth does not move; what
moves is said first, from the same sums the page is built with: the portfolio, the money set
aside, and the progress to the FIRE target.

Refused, with the reason: a purpose that is not one of the four, the one it already has, a
debt (what it is for is the asset it sits against), money lent (a loan stays one), and an
account that is closed.

Then the page is rebuilt and the money checks run, as after every write; a rebuild that fails
is said as that, and the run ends in 2.
"""
import argparse
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "setup", "scripts"))
import close_account  # noqa: E402  ran(): what follows a write, each asked whether it finished
import jlock  # noqa: E402  one writer at a time, both doors
import layout  # noqa: E402
import live  # noqa: E402
import loans  # noqa: E402
import rebuild  # noqa: E402
import scaffold  # noqa: E402  the purposes, and how soon each is reached
import verbs  # noqa: E402
from clock import clock  # noqa: E402
from update import jload, jsave  # noqa: E402

CHECKS = close_account.CHECKS


def sums(d, key=None, role=None):
    """{portfolio, setAside, firePct} as the page computes them; with `key`, as they would be with
    that account's purpose `role`."""
    if key:
        d = dict(d, accounts=copy.deepcopy(d["accounts"]))
        for a in d["accounts"]["accounts"]:
            if a.get("key") == key:
                a["role"], a["reach"] = role, scaffold.reach_for(a, role)
    out = rebuild.derive(d)
    inv, fire = out.get("INVEST") or {}, out.get("FIRE") or {}
    return {"portfolio": inv.get("portfolio"), "setAside": inv.get("earmarked"),
            "firePct": fire.get("pct") if isinstance(fire, dict) else None}


def run(root, key, role, write=False, say=None):
    """Change one account's purpose (verbs.py). Returns rc, lines, and `key`, `name`, `inst`,
    `was` and `role` (the purpose before and after), `before` and `after` (sums()), `refused` (a
    short code) and `why`, `written`, `rebuilt` and `findings`."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    fd = lambda n: layout.path(root, n)
    res = {"key": key, "name": None, "inst": None, "was": None, "role": role, "before": None, "after": None,
           "refused": None, "why": None, "written": False, "rebuilt": False, "findings": []}

    def no(code, text):
        res["refused"], res["why"] = code, text
        emit("  ✗ " + text)
        return verbs.result(res, 1, lines)

    reg = jload(fd("accounts.json"), {"accounts": []})
    acc = next((a for a in reg.get("accounts", []) if a.get("key") == key), None)
    if acc is None:
        return no("unknown", f"no account with key {key!r} in the register")
    res.update(name=acc.get("name"), inst=acc.get("inst"), was=acc.get("role"))
    who = f"{acc.get('inst')} {acc.get('name')}"
    if role not in scaffold.CHOSEN_ROLES:
        return no("role", f"{role!r} is not a purpose; there are: {', '.join(scaffold.CHOSEN_ROLES)}")
    if acc.get("side") == "liability":
        return no("debt", f"{who} is a debt: what it is for is the asset it sits against, not a purpose of its own")
    if loans.is_loan(acc) or acc.get("role") == "owed":
        return no("loan", f"{who} is money lent; it stays a loan until it is settled")
    if live.is_closed(acc):
        return no("closed", f"{who} was closed on {acc['closed']}; it is in no total")
    if acc.get("role") == role:
        return no("same", f"{who} is already {role}")

    try:
        d = rebuild.load(root)
        res["before"], res["after"] = sums(d), sums(d, key, role)
    except SystemExit as e:
        return no("sums", f"the page cannot be built with {who} as {role}: {e}")

    b, a_ = res["before"], res["after"]
    emit(f"=== purpose — {who} ===")
    emit(f"  {res['was']}  →  {role}")
    emit(f"  portfolio  {b['portfolio']:,.0f}  →  {a_['portfolio']:,.0f}")
    emit(f"  set aside  {b['setAside']:,.0f}  →  {a_['setAside']:,.0f}")
    if b["firePct"] is not None and a_["firePct"] is not None:
        emit(f"  FIRE       {b['firePct']}%  →  {a_['firePct']}%")
    if not write:
        emit("\n  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)

    other = jlock.held_by_other(root)
    if other:
        emit(jlock.refusal(other))
        res["refused"] = "busy"
        return verbs.result(res, 1, lines)
    acc["role"], acc["reach"] = role, scaffold.reach_for(acc, role)
    # the day it changed: an update recorded before it counted this account the old way, and the
    # page does not compare today's portfolio with such a record (DESIGN.md, Portfolio)
    acc["roleChanged"] = clock(root)[0].isoformat()
    jsave(fd("accounts.json"), reg)
    res["written"] = True
    res["rebuilt"], _, why = close_account.ran(root, os.path.join(HERE, "rebuild.py"), [".", "--write"])
    failed = [] if res["rebuilt"] else [f"✗ the rebuild failed: {why}"]
    ok, _, why = close_account.ran(root, os.path.join(HERE, "preflight.py"), [".", "--reseed"])
    if not ok:
        failed.append(f"✗ preflight.py did not finish: {why}")
    ok, out, why = close_account.ran(root, os.path.join(CHECKS, "check_data.py"), [".", "--money"])
    res["findings"] = failed + [l.strip() for l in out.splitlines() if l.strip().startswith(("✗", "⚠"))]
    if not ok and not any(f.startswith("✗") for f in res["findings"][len(failed):]):
        res["findings"].append(f"✗ check_data.py did not finish: {why}")
    emit(("  written; the page is rebuilt." if res["rebuilt"] else "  written; the page is NOT rebuilt.")
         + ("" if not res["findings"] else "\n  the checkers found:" if res["rebuilt"] and not failed else "\n  what went wrong:"))
    for f in res["findings"]:
        emit("  " + f)
    return verbs.result(res, 2 if any(f.startswith("✗") for f in res["findings"]) else 0, lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("key", help="the account's key in accounts.json")
    ap.add_argument("role", help="buffer, grow, set-aside or none")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    return run(a.root, a.key, a.role, write=a.write, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
