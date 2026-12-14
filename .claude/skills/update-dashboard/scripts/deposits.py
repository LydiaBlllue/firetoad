"""deposits.py — what went into the broker each month on the plan's rhythm (the page's WSDEP).

A deposit from the user's bank is counted where it first lands at the broker. When the broker has
a cash account in front of the investing ones (Wealthsimple's chequing: the pay-yourself-first
transfer arrives there and is then moved on), only what lands there counts, so a move between
the user's own accounts at the broker is never counted twice. A user with no such account (the
deposit goes straight into the TFSA) has every deposit counted, wherever it lands.

Where the cash account's rows are read from changed under us (2026-12-14): until October 2026
Wealthsimple put them in its activity export; from then on only in the cash account's own
download, which the import reads into that account's ledger (csv_bank, wealthsimple_cash). So the
ledger is read for every day it covers, and the activity export only for the days before it, and
nothing is counted from both. Standard library only, no I/O.
"""
import collections
import re

# The broker's own words for money arriving from a bank, as its cash download prints them
# (csv_bank's description: transaction type, sub-type, payee): "Deposit Eft", "Deposit Eft Recurring".
EFT_IN = re.compile(r"^\s*deposit\s+eft\b", re.I)


def monthly(acts, doorways, home, half):
    """[{"ym", "amt", "nRule"}], oldest first.

    acts      the broker's activity rows (ws_activities.csv)
    doorways  [(currency, ledger rows)], one per cash account at the broker that keeps a ledger
    home      the home currency: a deposit in another currency is not the plan's
    half      one deposit as the plan has it (half the month's saving): nRule counts those
    """
    led_from = min((r["date"] for _, rows in doorways for r in rows if r.get("date")), default=None)
    doorway = bool(doorways) or any(r.get("account_type") == "Chequing" for r in acts)
    dep = collections.defaultdict(lambda: {"amt": 0.0, "nRule": 0})

    def add(day, a):
        m = dep[day[:7]]
        m["amt"] += a
        if abs(a - half) < 0.01:
            m["nRule"] += 1

    for r in acts:
        if not (r.get("activity_type") == "MoneyMovement" and r.get("activity_sub_type") == "EFT"
                and r.get("currency") == home):
            continue
        chq = r.get("account_type") == "Chequing"
        if doorway and not chq:
            continue
        day = str(r.get("effective_date") or "")[:10]
        if chq and led_from and day >= led_from:
            continue                       # the cash account's own download carries this day
        a = float(r.get("net_cash_amount") or 0)
        if a > 0:
            add(day, a)
    for cur, rows in doorways:
        if cur != home:
            continue
        for r in rows:
            a = float(r.get("amount") or 0)
            if a > 0 and EFT_IN.match(r.get("description") or ""):
                add(r["date"], a)
    last = max([str(r.get("effective_date") or "")[:7] for r in acts]
               + [r["date"][:7] for _, rows in doorways for r in rows if r.get("date")], default="")
    return [{"ym": k, "amt": round(v["amt"], 2), "nRule": v["nRule"]}
            for k, v in sorted(dep.items()) if k < last or v["amt"]]
