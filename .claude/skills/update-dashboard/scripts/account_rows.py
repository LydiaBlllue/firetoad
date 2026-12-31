"""account_rows.py — every transaction of every account, for the table on Accounts (the page's ACCT_ROWS).

The table read the bank ledgers only until 2026-12-31, so a card or a broker's account was in the
list above it and in none of its rows, and nothing said so. An account's rows are read from the one
file that carries them, so no transaction is said twice:

- an account with a ledger: its ledger. A debit purchase is in spending.csv too, and is not read there;
- a card: its purchases and refunds (spending.csv, the interest and fees its statement lists among
  them) and the cash back it paid (rewards.csv). card_interest.csv is a total of rows already there;
  a payment to a card is in no file, and shows in the account it was paid from;
- a broker's account: the broker's activities. One that keeps a ledger as well has its activities
  read only for the days before that ledger begins (as deposits.py reads them).

Standard library only, no I/O.
"""
import re

# "Money transfer out of the account (executed at 2026-01-02)": the day is the row's own date
EXECUTED = re.compile(r"\s*\(executed at [^)]*\)\s*$", re.I)
TRADE = {"BUY": "Buy", "SELL": "Sell", "FX": "Currency exchange"}
KIND = {"Dividend": "Dividend", "Interest": "Interest", "Tax": "Withholding tax", "Fee": "Fee"}


def activity_type(r):
    """The table's word for a broker's activity (`ledger.type.*` in strings.json)."""
    kind, sub = r.get("activity_type"), r.get("activity_sub_type")
    if kind == "Trade":
        return TRADE.get(sub, "Other")
    if kind == "MoneyMovement":
        return "Purchase" if sub == "SPEND" else "Transfer"
    return KIND.get(kind, "Other")


def rows(accounts, ledgers, spending, rewards, acts, home):
    """[{date, desc, type, amount, acct}], oldest first; `raw` beside a desc that is not the source's
    own words, so a search finds those too, and `cur` when it is not the home currency.

    accounts  the register's
    ledgers   {account key: rows}; a row not typed yet is not shown
    spending  the page's SPENDING: a purchase is positive, `acct` the account's key or None
    rewards   [(account key or None, row of rewards.csv)]
    acts      the brokers' activity rows
    """
    by_key = {a["key"]: a for a in accounts}
    by_id = {a["id"]: a for a in accounts if a.get("id")}
    kept = {a["key"] for a in accounts if a.get("ledger")}
    out = []

    def add(acct, date, desc, kind, amount, cur, raw=None):
        out.append({"date": date, "desc": desc, "type": kind, "amount": round(float(amount), 2), "acct": acct,
                    **({"raw": raw} if raw and raw != desc else {}),
                    **({"cur": cur} if cur and cur != home else {})})

    for key in kept:
        for r in ledgers.get(key, []):
            if r.get("type"):
                add(key, r["date"], r.get("label") or r["description"], r["type"], r["amount"],
                    by_key[key].get("cur"), r["description"])
    for e in spending:
        if e.get("acct") in by_key and e["acct"] not in kept:
            kind = "Refund" if e["amount"] < 0 else "Fee" if e["category"] == "Fees" else "Purchase"
            add(e["acct"], e["date"], e["note"], kind, -e["amount"], e.get("currency"))
    for key, r in rewards:
        if key in by_key and key not in kept:
            add(key, r["date"], re.sub(r"\s*\[[^\]]*\]\s*$", "", r["note"]), "Cash back", r["amount"], r.get("currency"))
    begins = {k: min((r["date"] for r in ledgers.get(k, []) if r.get("date")), default="9999") for k in kept}
    for r in acts:
        a = by_id.get(r.get("account_id"))
        day = str(r.get("effective_date") or "")[:10]
        if not a or not day or r.get("net_cash_amount") in (None, "") or day >= begins.get(a["key"], "9999"):
            continue
        said = EXECUTED.sub("", r.get("description") or "")
        name, sym = r.get("name") or "", r.get("symbol") or ""
        add(a["key"], day, f"{name} ({sym})" if name and sym else said, activity_type(r),
            r["net_cash_amount"], r.get("currency"), said)
    # one order whatever file a row came from; same-day rows keep their file's order
    order = {a["key"]: i for i, a in enumerate(accounts)}
    out.sort(key=lambda r: (r["date"], order[r["acct"]]))
    return out
