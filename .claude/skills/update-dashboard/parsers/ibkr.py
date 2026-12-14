"""ibkr — Interactive Brokers' Activity Statement, downloaded as CSV.

The Activity Statement is the one report every IBKR account has without any setting up
(Performance & Reports › Statements › Activity › Download CSV), and the one that carries both
what the account holds and how money moved: two Wealthsimple exports' worth in one file.

The CSV is many tables in one file. Every line starts with the name of the section it belongs to
and whether it is a column header or a row:

    Account Information,Header,Field Name,Field Value
    Account Information,Data,Base Currency,USD
    Deposits & Withdrawals,Header,Currency,Settle Date,Description,Amount
    Deposits & Withdrawals,Data,USD,2026-10-27,ATON Transfer In From Account ...,200
    Deposits & Withdrawals,Data,Total,,,200

What a real file showed (2026-12-14, an account holding only cash) and this reader relies on:
  - a section may carry more than one header line (Net Asset Value: its asset classes, then the
    time-weighted return), so the columns are taken afresh at every Header line;
  - a section's columns change with the period (Cash Report: a one-day statement has `Total`,
    a longer one adds `Month to Date` and `Year to Date`, which read 0 where the HTML copy of the
    same statement shows the amount), so a value is read by its column's name and only `Total` is
    trusted;
  - a header may end in an empty column, a label may end in a space ("Cash "), and a section's
    totals are rows of their own ("Total", "Total in USD") that are not activity;
  - a section with nothing in it is not printed at all: an account that has bought nothing has
    no Open Positions, no Trades, no Dividends.

From IBKR's report guide, not yet seen in a real file (`VERIFIED` below says which): Open
Positions, Trades, Dividends, Withholding Tax, Interest, Fees, Transfers, Financial Instrument
Information. They are read by column name too, so a column moved is no harm; a column renamed
stops the file with the name it lacked.

Every reading is checked against the statement's own sums before anything is kept: the cash
(Starting Cash + every line in between = Ending Cash), the change in net asset value (Starting
Value + every line in between = Ending Value), and the net asset value against that ending value.
One that does not add up raises ParseError naming the sum, and nothing is imported.

The rows come back in the broker ledgers' shape (broker.py), so everything that reads the
ledgers reads an IBKR account without knowing it is one. Standard library only.
"""
import calendar
import csv
import datetime
import re

from . import ParseError

# Which sections a real file has confirmed (the rest are read from IBKR's report guide).
VERIFIED = {"Statement", "Account Information", "Net Asset Value", "Change in NAV", "Cash Report",
            "Deposits & Withdrawals"}

MONTHS = {m: i for i, m in enumerate(calendar.month_name) if m}

# A move of money or of positions between brokers, or between the user's own accounts at IBKR:
# never new money from a bank (FINANCE.md §3: the month's deposits count only what came from the
# bank). IBKR prints, for example, "ATON Transfer In From Account <number>".
TRANSFER = re.compile(r"\b(?:ATON|ACATS|FOP|internal\s+transfer|position\s+transfer|"
                      r"transfer\s+(?:in|out)\s+(?:from|to)\s+account)\b", re.I)
# What the Financial Instrument Information calls a fund, and what the broker ledger calls it.
SECURITY_TYPE = {"ETF": "EXCHANGE_TRADED_FUND", "COMMON": "EQUITY", "ADR": "EQUITY", "REIT": "EQUITY",
                 "PREFERRED": "EQUITY"}
CATEGORY_TYPE = {"Bonds": "BOND", "Crypto": "CRYPTOCURRENCY", "Options": "OPTION", "Futures": "FUTURE",
                 "Equity and Index Options": "OPTION"}
# The register's account kinds an IBKR account type can name; anything else is "Non-registered".
KINDS = ("TFSA", "RRSP", "FHSA", "RESP", "IRA")


def is_statement(path):
    """Whether the file is an IBKR Activity Statement in CSV: its first lines say so."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            head = [next(csv.reader(fh), []) for _ in range(1)][0]
            if head[:2] != ["Statement", "Header"]:
                return False
            fh.seek(0)
            for i, row in enumerate(csv.reader(fh)):
                if row[:3] == ["Statement", "Data", "Title"]:
                    return len(row) > 3 and row[3].strip() == "Activity Statement"
                if i > 20:
                    return False
    except (OSError, UnicodeDecodeError, StopIteration, csv.Error):
        return False
    return False


def sections(path):
    """{section: [table]}, a table being [{column: value}] under one Header line. Only `Data`
    lines are rows: `Total`, `SubTotal` and `Notes` lines are the statement's own sums."""
    out = {}
    cols = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.reader(fh):
            if len(row) < 2:
                continue
            name, kind, rest = row[0].strip(), row[1].strip(), row[2:]
            if kind == "Header":
                while rest and not rest[-1].strip():
                    rest = rest[:-1]
                cols[name] = [c.strip() for c in rest]
                out.setdefault(name, []).append([])
            elif kind == "Data" and name in cols:
                out[name][-1].append({c: (rest[i].strip() if i < len(rest) else "")
                                      for i, c in enumerate(cols[name])})
    return out


def num(s):
    s = str(s or "").replace(",", "").strip()
    if s in ("", "--"):
        return 0.0
    try:
        return float(s.rstrip("%"))
    except ValueError:
        raise ParseError(f"not a number: {s!r}")


def _need(row, *names, where):
    for n in names:
        if n not in row:
            raise ParseError(f"{where} has no column {n!r}; IBKR may have renamed it")


def _is_total(v):
    return str(v or "").strip().lower().startswith("total")


def _fields(tables):
    """A Field Name / Field Value section as one dict."""
    return {r.get("Field Name", ""): r.get("Field Value", "") for t in tables for r in t}


def _day(s):
    s = str(s or "").strip()
    try:
        return datetime.date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        pass
    for fmt in ("%Y%m%d", "%m/%d/%Y"):
        try:
            return datetime.datetime.strptime(s.split(",")[0].strip(), fmt).date().isoformat()
        except ValueError:
            continue
    raise ParseError(f"not a date: {s!r}")


def period(text):
    """{"from", "to"} from the statement's own Period line: "October 27, 2026", "October 27, 2026
    - December 11, 2026", or a month, "November 2026"."""
    def one(s, end):
        s = s.strip()
        m = re.fullmatch(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})", s)
        if m and m.group(1) in MONTHS:
            return datetime.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
        m = re.fullmatch(r"([A-Z][a-z]+) (\d{4})", s)
        if m and m.group(1) in MONTHS:
            y, mo = int(m.group(2)), MONTHS[m.group(1)]
            return datetime.date(y, mo, calendar.monthrange(y, mo)[1] if end else 1)
        raise ParseError(f"the statement's period {text!r} is not one this reader knows")
    parts = [p for p in re.split(r"\s+-\s+", str(text or "").strip()) if p]
    if not parts:
        raise ParseError("the statement prints no period")
    return {"from": one(parts[0], False).isoformat(), "to": one(parts[-1], True).isoformat()}


def _between(table, label_col, start, end, value_col="Total", where=""):
    """(start, the lines between, end) of a running sum: Starting … Ending."""
    lines = [(r.get(label_col, "").strip(), r) for r in table]
    names = [n for n, _ in lines]
    if start not in names or end not in names:
        raise ParseError(f"{where} has no {start!r} / {end!r} line")
    i, j = names.index(start), names.index(end)
    _need(lines[i][1], value_col, where=where)
    return (num(lines[i][1][value_col]), [(n, num(r.get(value_col))) for n, r in lines[i + 1:j]],
            num(lines[j][1][value_col]))


def _adds_up(a, mid, b, what):
    got = round(a + sum(v for _, v in mid), 2)
    if abs(got - b) > max(0.02, 0.01 * (len(mid) + 1)):
        raise ParseError(f"{what} does not add up: {a:.2f} + {sum(v for _, v in mid):.2f} = {got:.2f}, "
                         f"and the statement says {b:.2f}")
    return {"rule": what, "ok": True, "detail": f"{a:.2f} + {sum(v for _, v in mid):.2f} = {b:.2f}"}


def kind_of(account_type):
    t = str(account_type or "").upper()
    return next((k for k in KINDS if re.search(rf"\b{k}\b", t)), "Non-registered")


def _symbol_of(desc):
    """The ticker a dividend or tax line is about: "VTI(US9229087690) Cash Dividend …" → VTI."""
    m = re.match(r"\s*([A-Z0-9.\-]+)\s*\(", desc or "")
    return m.group(1) if m else ""


def read(path, rate=None):
    """The statement, read and checked:

        {"account", "kind", "type", "alias", "base", "period": {"from", "to"}, "asof",
         "nav", "cash": {cur: amount}, "holdings": [row], "activities": [row], "checks": [...]}

    `holdings` and `activities` are rows in the broker ledgers' columns (broker.HOLD_COLS,
    broker.ACT_COLS). `rate(cur, day)` is what one unit of `cur` was worth in the home currency
    that day, for the book value in the home currency; without it, or without a rate, that column
    stays blank. Raises ParseError when the file is not one, or does not add up."""
    if not is_statement(path):
        raise ParseError("not an IBKR Activity Statement")
    s = sections(path)
    st = _fields(s.get("Statement", []))
    info = _fields(s.get("Account Information", []))
    acct = info.get("Account", "").strip()
    if not acct:
        raise ParseError("the statement names no account")
    if len(s.get("Account Information", [])) > 1 or "," in acct:
        raise ParseError("a statement of more than one account: download one statement per account")
    base = info.get("Base Currency", "").strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", base):
        raise ParseError("the statement names no base currency")
    per = period(st.get("Period"))
    asof = per["to"]
    checks = []

    # --- the sums the statement prints about itself
    nav_total = None
    for t in s.get("Net Asset Value", []):
        for r in t:
            if r.get("Asset Class", "").strip() == "Total" and "Current Total" in r:
                nav_total = num(r["Current Total"])
    change = (s.get("Change in NAV") or [[]])[0]
    if change:
        a, mid, b = _between(change, "Field Name", "Starting Value", "Ending Value", "Field Value", "Change in NAV")
        checks.append(_adds_up(a, mid, b, "Change in NAV: starting value + changes = ending value"))
        if nav_total is not None and abs(nav_total - b) > 0.02:
            raise ParseError(f"Net Asset Value says {nav_total:.2f} and Change in NAV ends at {b:.2f}")
        nav_total = b if nav_total is None else nav_total
    if nav_total is None:
        raise ParseError("the statement prints no net asset value")

    cash_rep = (s.get("Cash Report") or [[]])[0]
    by_cur = {}
    for r in cash_rep:
        by_cur.setdefault(r.get("Currency", "").strip(), []).append(r)
    cash = {}
    for cur, rows in by_cur.items():
        if not cur:
            continue
        a, mid, b = _between(rows, "Currency Summary", "Starting Cash", "Ending Cash", where=f"Cash Report ({cur})")
        checks.append(_adds_up(a, mid, b, f"Cash Report ({cur}): starting cash + changes = ending cash"))
        if cur != "Base Currency Summary":
            cash[cur.upper()] = b
        elif len(by_cur) == 1:
            cash[base] = b              # one currency only: the base summary is that currency
    if not cash_rep:
        cash = {}

    # --- what the account holds: its positions, and its cash as one row a currency
    instr = {}
    for t in s.get("Financial Instrument Information", []):
        for r in t:
            if r.get("Symbol"):
                instr[r["Symbol"]] = r
    holdings = []
    common = {"Account Name": info.get("Account Alias") or info.get("Account Type", ""),
              "Account Type": info.get("Account Type", ""), "Account Classification": "",
              "Account Number": acct, "Exchange": "", "MIC": ""}

    def book_home(amount, cur):
        if rate is None:
            return ""
        x = rate(cur, asof)
        return f"{amount * x:.2f}" if x else ""

    for t in s.get("Open Positions", []):
        for r in t:
            if r.get("DataDiscriminator", "Summary") not in ("Summary", "") or _is_total(r.get("Asset Category")):
                continue
            _need(r, "Symbol", "Currency", "Quantity", "Value", where="Open Positions")
            q, cur = num(r["Quantity"]), r["Currency"].upper()
            cost = num(r.get("Cost Basis"))
            info_i = instr.get(r["Symbol"], {})
            sec = SECURITY_TYPE.get(info_i.get("Type", "").upper()) or CATEGORY_TYPE.get(r.get("Asset Category", ""), "")
            holdings.append(dict(common, **{
                "Symbol": r["Symbol"], "Name": info_i.get("Description") or r["Symbol"], "Security Type": sec,
                "Quantity": r["Quantity"].replace(",", ""), "Position Direction": "SHORT" if q < 0 else "LONG",
                "Market Price": r.get("Close Price", "").replace(",", ""), "Market Price Currency": cur,
                "Book Value (CAD)": book_home(cost, cur), "Book Value Currency (CAD)": "",
                "Book Value (Market)": f"{cost:.2f}", "Book Value Currency (Market)": cur,
                "Market Value": f"{num(r['Value']):.2f}", "Market Value Currency": cur,
                "Market Unrealized Returns": f"{num(r.get('Unrealized P/L')):.2f}",
                "Market Unrealized Returns Currency": cur}))
    for cur, amt in sorted(cash.items()):
        if abs(amt) < 0.005:
            continue
        holdings.append(dict(common, **{
            "Symbol": cur, "Name": f"{cur} cash", "Security Type": "CURRENCY", "Quantity": f"{amt:.2f}",
            "Position Direction": "SHORT" if amt < 0 else "LONG", "Market Price": "1", "Market Price Currency": cur,
            "Book Value (CAD)": book_home(amt, cur), "Book Value Currency (CAD)": "",
            "Book Value (Market)": f"{amt:.2f}", "Book Value Currency (Market)": cur,
            "Market Value": f"{amt:.2f}", "Market Value Currency": cur,
            "Market Unrealized Returns": "0.00", "Market Unrealized Returns Currency": cur}))

    # Holdings and cash in the base currency only: then they have to make up the net asset value
    # (with another currency in it, IBKR's own rate would be needed, and it prints none per line).
    if all(h["Market Value Currency"] == base for h in holdings):
        held = round(sum(num(h["Market Value"]) for h in holdings), 2)
        accrued = sum(num(r.get("Current Total")) for t in s.get("Net Asset Value", []) for r in t
                      if "accru" in r.get("Asset Class", "").lower())
        if abs(held + accrued - nav_total) > max(0.02, 0.01 * (len(holdings) + 1)):
            raise ParseError(f"the positions and cash come to {held:.2f}, and the net asset value is {nav_total:.2f}")
        checks.append({"rule": "positions + cash = net asset value", "ok": True,
                       "detail": f"{held:.2f} = {nav_total:.2f}"})

    # --- how money moved
    acts = []
    a_common = {"account_id": acct, "account_type": info.get("Account Type", ""),
                "account_name": info.get("Account Alias", ""), "settlement_date": "", "direction": "",
                "underlying symbol": "", "effective_time": ""}

    def act(day, kind, sub, desc, cur, amount, **kw):
        acts.append(dict(a_common, effective_date=day, activity_type=kind, activity_sub_type=sub,
                         description=desc, currency=cur.upper(), net_cash_amount=f"{amount:.2f}",
                         symbol=kw.get("symbol", ""), name=kw.get("name", ""), quantity=kw.get("quantity", ""),
                         unit_price=kw.get("unit_price", ""), commission=kw.get("commission", ""),
                         **({"effective_time": kw["time"]} if kw.get("time") else {})))

    def money_lines(section, kind, date_col="Date"):
        for t in s.get(section, []):
            for r in t:
                if _is_total(r.get("Currency")) or not r.get("Description"):
                    continue
                _need(r, "Currency", date_col, "Description", "Amount", where=section)
                yield r, _day(r[date_col]), num(r["Amount"])

    for r, day, amt in money_lines("Deposits & Withdrawals", "MoneyMovement", "Settle Date"):
        desc = r["Description"]
        act(day, "MoneyMovement", "TRANSFER" if TRANSFER.search(desc) else "EFT", desc, r["Currency"], amt)
    for r, day, amt in money_lines("Dividends", "Dividend"):
        act(day, "Dividend", "", r["Description"], r["Currency"], amt, symbol=_symbol_of(r["Description"]))
    for r, day, amt in money_lines("Withholding Tax", "Tax"):
        act(day, "Tax", "", r["Description"], r["Currency"], amt, symbol=_symbol_of(r["Description"]))
    for r, day, amt in money_lines("Interest", "Interest"):
        act(day, "Interest", "", r["Description"], r["Currency"], amt)
    for r, day, amt in money_lines("Fees", "Fee"):
        act(day, "Fee", r.get("Subtitle", ""), r["Description"], r["Currency"], amt)
    for t in s.get("Trades", []):
        for r in t:
            if r.get("DataDiscriminator", "Order") not in ("Order", "Trade") or _is_total(r.get("Asset Category")):
                continue
            _need(r, "Currency", "Symbol", "Date/Time", "Quantity", "Proceeds", where="Trades")
            comm = next((num(v) for k, v in r.items() if k.startswith("Comm")), 0.0)
            q, when = num(r["Quantity"]), r["Date/Time"]
            fx = r.get("Asset Category") == "Forex"
            act(_day(when), "Trade", "FX" if fx else ("SELL" if q < 0 else "BUY"),
                f"{r['Symbol']}: {'Sold' if q < 0 else 'Bought'} {abs(q):g} at {r.get('T. Price', '')}",
                r["Currency"], num(r["Proceeds"]) + comm, symbol=r["Symbol"], quantity=f"{q:g}",
                unit_price=r.get("T. Price", "").replace(",", ""), commission=f"{comm:.2f}",
                time=(when.split(",")[1].strip() if "," in when else ""))
    # Positions moved in or out from another broker (ATON): money in or out of the account at
    # their market value, so performance does not count a transfer in as a gain.
    for t in s.get("Transfers", []):
        for r in t:
            if _is_total(r.get("Asset Category")) or not r.get("Symbol"):
                continue
            _need(r, "Currency", "Date", "Direction", "Market Value", where="Transfers")
            sign = -1 if r["Direction"].strip().lower().startswith("out") else 1
            act(_day(r["Date"]), "MoneyMovement", "TRANSFER",
                f"{r['Symbol']}: {r.get('Qty', '')} transferred {r['Direction'].lower()} "
                f"({r.get('Xfer Company', '')})".strip(), r["Currency"], sign * abs(num(r["Market Value"])),
                symbol=r["Symbol"], quantity=r.get("Qty", ""))
    acts.sort(key=lambda a: (a["effective_date"], a["effective_time"]))

    return {"account": acct, "kind": kind_of(info.get("Account Type")), "type": info.get("Account Type", ""),
            "alias": info.get("Account Alias", ""), "base": base, "period": per, "asof": asof,
            "nav": round(nav_total, 2), "cash": cash, "holdings": holdings, "activities": acts,
            "checks": checks}
