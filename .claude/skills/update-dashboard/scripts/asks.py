"""What still waits for the user's answer: what each question is about, what it can be answered
with, and where the dashboard shows it (2026-12-30).

An import files what it cannot be sure of and asks (findata/history/decisions.json). A question is
answered beside what it is about: a purchase, or money sent, on Monthly spending; money that came
in, or pay that changed, on Income; the FIRE goal on FIRE. `placed()` is that list, built into the
page by rebuild.py; `confirm.py` writes the answers, by the keys made here. This module writes
nothing and reads no file.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "workspace-checks", "scripts"))
import categories  # noqa: E402
import pay  # noqa: E402
import recall  # noqa: E402
from check_data import merchant_key  # noqa: E402  the one definition

SEEN = re.compile(r"^(.*?), seen for the first time\.")
# what a missing statement can be answered with (1.4.0, R6): it will be downloaded — the gap
# stays listed among the statements to fetch until it arrives, and the next import asks again
# (update.plan_gaps) — or it cannot be had, and both stop. Either way its months stay out of comparisons until the statement is filed.
STATEMENT = {"Download": "download", "Unavailable": "unavailable"}
# what money coming in from no named sender can be: the ledger type, and how it is said
INCOMING = {"Payroll": "Pay", "Gift": "Family or gift", "Other": "Other income", "Transfer": "Own money", "Repayment": "Paid back"}

UNSURE = "Not sure"      # an answer too: the question is closed and stays as it is filed (confirm.py)


def merchant_of(item):
    if item.get("match"):
        return item["match"]
    m = SEEN.match(item.get("what") or "")
    return m.group(1) if m else None


def key_of(d):
    """What a question is about, as a handle that stays the same between the look before an
    import and the import itself (2026-12-10: the questions are answered before anything is
    written, so the answers are carried to the write by this, not by a row's place in the file).
    A merchant by its name, money moved by its row, a missing statement by its gap, the FIRE goal
    by itself."""
    kind = d.get("kind")
    if kind == "merchant":
        return "m:" + (merchant_of(d) or "")
    row = d.get("row") or d.get("credit")
    if row:
        return "t:" + "|".join(str(row.get(k) or "") for k in ("ledger", "date", "amount", "statement", "note"))
    if d.get("gap"):
        g = d["gap"]
        return "g:" + str(g.get("id") or "|".join(str(g.get(k) or "") for k in ("account", "from", "to")))
    if kind == "pay":
        return "p:" + str((d.get("facts") or {}).get("key") or "")
    if kind == "fire":
        return "fire"
    return f"{kind}:{d.get('what') or ''}"


def keys_of(items):
    """key_of for each open item, in order; the same thing asked twice (two e-Transfers of one
    amount on one day in one statement) is told apart by its turn: the second is "…#2"."""
    seen, out = {}, []
    for d in items:
        k = key_of(d)
        seen[k] = seen.get(k, 0) + 1
        out.append(k if seen[k] == 1 else f"{k}#{seen[k]}")
    return out


def same_question(d):
    """Money moved with no name on it, the same amount through the same account, is one
    question however many times it happened."""
    row = d.get("row") or d.get("credit")
    f = d.get("facts") or {}
    if d.get("kind") != "transfer" or not row or not row.get("ledger") or f.get("other") or f.get("to") or f.get("sender") or d.get("sender"):
        return None
    return ("out" if d.get("row") else "in", row["ledger"], round(abs(float(row["amount"])), 2))


def choices(kind, credit=False, spent=False, ask=None):
    """What a question can be answered with. `credit`: money that came in; `spent`: money sent
    that may have been spent; `ask`: which question about pay."""
    if kind == "fire":
        return ["Yes", "No"]
    if kind == "statement":
        return list(STATEMENT)
    if kind == "pay":
        return list(pay.ANSWERS.get(ask, ()))
    if credit:
        return list(INCOMING.values())
    if kind == "merchant" or (kind == "transfer" and spent):
        return list(categories.CATEGORIES)
    return []


def paid_from_bank(spend, accounts):
    """The merchants paid from a bank account rather than a card: a bank often prints only
    "BILL PMT", so who was paid is asked beside the category."""
    tags = {a.get("spendTag") for a in accounts if a.get("ledger") and a.get("spendTag")}
    return {merchant_key(r["note"]) for r in spend
            if (m := re.search(r"\[([A-Za-z]+\d+)/\d{8}\]", r["note"])) and m.group(1) in tags}


def placed(decisions, spend, accounts):
    """The open questions as the dashboard draws them, newest first on each page. Each has
    `k`, the keys one answer goes to (several when the same amount moved several times: one
    question); `pg`, the page it is on, or None for one the dashboard has no place for (a missing
    statement, answered where statements are added); `kind`; `at`, the entries it is about as
    {d, a, cur}; `choices`; `unsure`, the answer that says so, where it is one; `now`, how it is counted until it is answered (None: not counted); and
    what the page says it with. `spend` is spending.csv, row for row."""
    items = [d for d in decisions if d.get("status") == "open"]
    keys = {id(d): k for d, k in zip(items, keys_of(items))}
    bought = {}
    for r in spend:
        bought.setdefault(merchant_key(r["note"]), []).append(
            {"d": r["date"], "a": round(float(r["amount"]), 2), "cur": r["currency"], "cat": r["category"]})
    from_bank = paid_from_bank(spend, accounts)
    together = {id(d): g for g in recall.groups(items, same_question).values() for d in g}
    out, done = [], set()
    for d in items:
        if id(d) in done:
            continue
        kind, f, row = d.get("kind"), d.get("facts") or {}, d.get("row") or d.get("credit")
        group = together.get(id(d), [d])
        done.update(id(x) for x in group)
        q = {"k": [keys[id(x)] for x in group], "pg": None, "kind": kind, "at": [], "now": d.get("default"),
             "choices": choices(kind, bool(d.get("credit")), bool(d.get("row")), f.get("ask"))}
        if kind in ("merchant", "transfer"):
            q["unsure"] = UNSURE
        if d.get("suggest"):
            q["suggest"] = INCOMING.get(d["suggest"], d["suggest"]) if d.get("credit") else d["suggest"]
            q["ai"] = d.get("suggestBy") == "model"
        if kind == "merchant":
            who = merchant_of(d)
            rows = bought.get(who, [])
            if rows:
                q.update(pg="cat", who=who, bank=who in from_bank, now=rows[-1]["cat"],
                         at=[{k: r[k] for k in ("d", "a", "cur")} for r in rows])
        elif kind == "transfer" and row:
            out_ = bool(d.get("row"))
            cur = {a.get("ledger"): a.get("cur") for a in accounts}
            q.update(pg="cat" if out_ else "income", way="out" if out_ else "in",
                     who=f.get("to") or f.get("sender") or d.get("sender"), desc=f.get("desc"),
                     at=[{"d": r["date"], "a": round(abs(float(r["amount"])), 2), "cur": r.get("cur") or cur.get(r.get("ledger")) or "CAD"}
                         for r in (x.get("row") or x.get("credit") for x in group)])
            if out_:
                q["now"] = None                        # a transfer is not spending until the user says so
        elif kind == "pay" and q["choices"]:
            q.update(pg="income", ask=f.get("ask"), who=f.get("payer"), old=f.get("old"), new=f.get("new"), last=f.get("last"))
        elif kind == "fire":
            q["pg"] = "fire"
        q["at"].sort(key=lambda r: r["d"], reverse=True)
        out.append(q)
    out.sort(key=lambda q: q["at"][0]["d"] if q["at"] else "", reverse=True)
    return out
