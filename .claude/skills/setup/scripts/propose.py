#!/usr/bin/env python3
"""propose.py — draft the setup answers from the first files the user dropped.

    python3 .claude/skills/setup/scripts/propose.py .              # read inbox/, show the draft
    python3 .claude/skills/setup/scripts/propose.py . --write      # ... and write it
    python3 .claude/skills/setup/scripts/propose.py . --json       # the draft as JSON, on stdout

The setup used to be about thirty questions typed into an answers file by hand, in a shape only
the scaffold knew — the first real clone (2026-09-11) hit eight bugs in that path. But the first
month's files already hold most of the answers: a statement says which bank, which account, what
kind, what it closed at and on which day; a holdings export lists every account at the broker.
This reads them and drafts `findata/register/setup-answers.json` in the scaffold's shape, with

  - `_proposed`: where every drafted value came from (statement, export, default), so the user
    confirms a table instead of typing it; and
  - `_open`: the questions the files cannot answer (who you are, how often you are paid, what an
    account is for when the default would be wrong, anything held abroad). The scaffold refuses
    to run while any is left — a draft is not an answer.

Files are identified by their CONTENT, never their name: every PDF is offered to every parser and
the one that reads it wins; a CSV is recognised by its columns. Nothing is written without
--write, and even then only the answers file: findata/ itself is still written by the scaffold,
after the user has confirmed.
"""
import argparse
import collections
import csv
import datetime
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard"))
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard", "scripts"))
import layout  # noqa: E402
import pay  # noqa: E402  how often pay arrives, and a month of it
import verbs  # noqa: E402
import scaffold  # noqa: E402  default_axes and the kinds the tool understands
import seen_accounts  # noqa: E402
from identify import EXPORTS, IMAGES, name_file, never, read_statement, sniff_csv  # noqa: E402  one reading of a file, for every door
from parsers import ParseError, ParserUnavailable, parse  # noqa: E402
from parsers import csv_bank  # noqa: E402
from parsers import ibkr as ibkr_reader  # noqa: E402

IGNORE = {"README.txt", ".gitkeep", ".DS_Store"}
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
# A parser's name says whose layout it reads; that is the institution the statement came from.
INST_OF_PARSER = {"rbc": "RBC", "bmo": "BMO"}
# Generic words, not anyone's employer: a credit whose description carries one is pay.
DEBIT_PURCHASE = re.compile(r"INTERAC PURCHASE|CONTACTLESS INTERAC|POINT OF SALE|DEBIT PURCHASE|POS PURCHASE", re.I)
CARD_CREDIT = re.compile(r"PAYMENT|TRSF FROM|CASHBACK|REMISES", re.I)


def pattern_of(name):
    """The bank's own filename with its date taken out: 'Chequing Statement-1234 2026-08-25.pdf'
    -> 'Chequing Statement-1234 <date>.pdf', 'August 5, 2026-2.pdf' -> '<Month D, YYYY>-2.pdf'.
    What the panel's "how do I get it" says the bank calls the file; nothing is named by it
    (identify.py names a file by what it says). A name an archive gave it ('20260812_BMO_CHQ123_…',
    the day it was filed and the document's tag) is taken off first: the setup once recorded
    those, and the user was told the bank's file would be called that (2026-12-06)."""
    stem, ext = os.path.splitext(strip_archive(name))
    s = re.sub(MONTH + r" \d{1,2}, \d{4}", "<Month D, YYYY>", stem)
    s = re.sub(r"\d{4}-\d{2}-\d{2}", "<date>", s)
    s = re.sub(r"(?<!\d)20\d{6}(?!\d)", "<date>", s)
    return s + ext


def strip_archive(name):
    """'20260812_BMO_CHQ123_April 2, 2026.pdf' -> 'April 2, 2026.pdf': the day an archive filed it
    and the tag it filed it under — words of letters and digits, each followed by "_" — taken off
    the front. Only after the eight digits of a filing day, so a bank's own name is left alone."""
    m = re.match(r"^20\d{6}_((?:[A-Za-z0-9]+_)*)(.+)$", name)
    return m.group(2) if m and m.group(1) and m.group(2) else name


def date_in_name(name):
    m = re.search(r"(20\d{2})-(\d{2})-(\d{2})|(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)", name)
    if not m:
        return None
    g = [x for x in m.groups() if x]
    return f"{g[0]}-{g[1]}-{g[2]}"


def money(v):
    if v is None:
        return "—"
    return ("-" if v < 0 else "") + f"${abs(v):,.2f}"


def propose(root, inbox):
    files = sorted(f for f in os.listdir(inbox) if f not in IGNORE and not f.startswith("."))
    seen = []                       # what each file was read as, for the report
    told = collections.defaultdict(list)    # file -> the accounts it was read as, for the first screen
    what = {}                       # file -> "broker", "shot" or "stub", when it is not an account's statement
    stubs = []                      # what each pay stub says (parsers/paystub.py), with its file
    stmts = {}                      # (inst, digits) -> the newest statement of that account
    every = collections.defaultdict(list)   # (inst, digits) -> every statement of it, for averages
    first = {}                      # (inst, digits) -> the earliest month seen
    holdings = activities = None
    ibkr = []                                   # (file, the statement read), one an account
    images, unknown, by_hand = [], [], []
    moves = []                      # every row, for the accounts they name (seen_accounts)
    for f in files:
        p = os.path.join(inbox, f)
        low = f.lower()
        if low.endswith(".pdf"):
            try:
                res, why = read_statement(p)
            except ParserUnavailable as e:
                by_hand.append(f)
                seen.append((f, "a PDF", f"{e}"))
                continue
            if not res:
                unknown.append(f)
                seen.append((f, "a PDF no parser reads", why))
                continue
            if res.get("parser") == "paystub":
                # a pay stub is no account's statement: what it says goes to the pay (pay.match)
                stubs.append(dict(res["stub"], **{"from": f}))
                what[f] = "stub"
                seen.append((f, "a pay stub", f"paid {res['stub']['date']}: gross {money(res['stub']['gross'])}, "
                             f"net {money(res['stub']['net'])}" + (f", {pay.HOW[res['stub']['every']]}" if res['stub'].get('every') else "")))
                continue
            for part in (res.get("accounts") or [res]):
                inst = INST_OF_PARSER.get(part["parser"].split("_")[0], part["parser"])
                k = (inst, part["account"])
                part = dict(part, _file=f, _inst=inst)
                moves += part["rows"]
                every[k].append(part)
                if k not in stmts or part["period"]["to"] > stmts[k]["period"]["to"]:
                    stmts[k] = part
                first[k] = min(first.get(k, part["period"]["to"][:7]), part["period"]["to"][:7])
                told[f].append({"inst": inst, "kind": part["kind"], "account": part["account"], "to": part["period"]["to"]})
                seen.append((f, f"{part['parser']}", f"{inst} {part.get('product') or part['kind']} …{part['account']}, "
                             f"to {part['period']['to']}, {'reconciled' if part['reconcile']['ok'] else 'DOES NOT reconcile'}"))
        elif low.endswith(".csv"):
            kind = sniff_csv(p)
            if kind == "ibkr":
                try:
                    st = ibkr_reader.read(p)
                except ParseError as e:
                    seen.append((f, "unknown", f"an IBKR statement that cannot be read: {e}"))
                    continue
                ibkr.append((f, st))
                what[f] = "broker"
                seen.append((f, "IBKR activity statement", f"account {st['account']}, {st['base']} {st['nav']:,.2f}, "
                             f"to {st['asof']}, reconciled"))
            elif kind == "holdings":
                holdings = (f, list(csv.DictReader(open(p, encoding="utf-8-sig"))))
                what[f] = "broker"
                seen.append((f, "broker holdings export", f"{len({r['Account Number'] for r in holdings[1] if r.get('Account Number')})} accounts"))
            elif kind == "activities":
                activities = (f, list(csv.DictReader(open(p, encoding="utf-8-sig"))))
                what[f] = "broker"
                seen.append((f, "broker activities export", f"{len(activities[1])} rows"))
            else:
                # A bank's own transaction download (2026-11-03): its layout is recognised, never
                # guessed, and the map that reads it goes into the register for the user to check.
                prof = csv_bank.detect(p)
                if prof and csv_bank.PROFILES[prof].get("notYet"):
                    seen.append((f, f"a {csv_bank.PROFILES[prof]['label']} download", "not read yet: left out"))
                    continue
                spec = csv_bank.spec_of(prof) if prof else None
                try:
                    res = csv_bank.parse(p, spec) if spec else None
                except ParseError as e:
                    res, why = None, str(e)
                if not res:
                    unknown.append(f)
                    seen.append((f, "a CSV", "a layout no map reads yet: show the first lines and draft its `csv` map"))
                    continue
                inst = csv_bank.PROFILES[prof]["label"]
                # One download can carry several accounts, each row naming its own (RBC's, a
                # broker's cash accounts): each is an account of its own, numbered by its rows.
                # A download of one account prints no number; the file's name may carry it.
                for one in (res.get("accounts") or [res]):
                    if res.get("accounts"):
                        digits, nodigits = one["account"], False
                    else:
                        named = re.findall(r"\d{3,}", f)
                        digits, nodigits = (named[-1][-4:] if named else f"{prof}{len(stmts) + 1}"), not named
                    card = one.get("owed") or prof == "scotia_card" or one.get("kind") == "Credit card"
                    part = dict(one, parser="csv", account=digits, kind="Credit card" if card else (one.get("kind") or "Chequing"),
                                _file=f, _inst=inst, _csv=spec, _verified=csv_bank.PROFILES[prof]["verified"],
                                _nodigits=nodigits)
                    k = (inst, digits)
                    moves += part["rows"]
                    every[k].append(part)
                    if k not in stmts or part["period"]["to"] > stmts[k]["period"]["to"]:
                        stmts[k] = part
                    first[k] = min(first.get(k, part["period"]["to"][:7]), part["period"]["to"][:7])
                    told[f].append({"inst": inst, "kind": part["kind"], "account": "" if nodigits else digits,
                                    "to": part["period"]["to"]})
                seen.append((f, f"a {inst} download", f"{len(res['rows'])} rows to {res['period']['to']}, "
                             + ("balances follow" if res["reconcile"]["ok"] else "no running balance")
                             + ("" if csv_bank.PROFILES[prof]["verified"] else " — layout not yet confirmed on a real file")))
        elif low.endswith((".ofx", ".qfx")):
            # A bank's OFX/QFX download (2026-11-04): one standard, the bank's own balance, every
            # account in it named by the bank's id. Which bank, and which of the user's accounts
            # each id is, the file cannot say in words: _open asks.
            try:
                res = parse(p, "ofx")
            except ParseError as e:
                unknown.append(f)
                seen.append((f, "an OFX file", f"not read: {e}"))
                continue
            for part in (res.get("accounts") or [res]):
                card = part["kind"] in scaffold.DEBT_KINDS
                k = ("OFX", part["account"])
                part = dict(part, parser="ofx", _file=f, _inst="OFX", _ofx=True,
                            closing=-part["closing"] if card else part["closing"])   # a card: owed, positive
                moves += part["rows"]
                every[k].append(part)
                stmts[k] = part
                first[k] = part["period"]["to"][:7]
                told[f].append({"inst": "", "kind": part["kind"], "account": part["account"][-4:], "to": part["asof"]})
                seen.append((f, "an OFX download", f"{part['kind']} {part['cur']} …{part['account'][-4:]}, "
                             f"{len(part['rows'])} rows, the bank's balance {part['closing']:,.2f} on {part['asof']}"))
        elif low.endswith(IMAGES):
            images.append(f)
            what[f] = "shot"
            seen.append((f, "a screenshot", "read with you — balances abroad, usually"))
        else:
            unknown.append(f)
            seen.append((f, "unknown", "not a statement, export or screenshot"))

    accounts, proposed, questions = [], {}, []
    def src(field, how):
        proposed[field] = how

    # --- the exchange rate first: the holdings export's USD positions need it
    fx, fx_note, fx_day = None, None, None
    if activities:
        by_day = collections.defaultdict(list)
        for r in activities[1]:
            m = re.search(r"FX Rate: ([\d.]+)", r.get("description", ""))
            if m:
                by_day[r["effective_date"]].append(float(m.group(1)))
        if by_day:
            day = max(by_day)
            fx, fx_day = round(statistics.median(by_day[day]), 4), day
            fx_note = f"median of {len(by_day[day])} 'FX Rate:' rows on {day}"
    # --- accounts from the statements
    holders = collections.Counter()
    # Pay, measured (pay.py, 2026-12-08): every pay deposit in every statement brought, of every
    # account that is not a card, one source a payer into an account. It was the commonest
    # amount of the newest statement of one account, doubled.
    pay_rows, spans = [], {}
    for k, parts in every.items():
        if (stmts[k].get("kind") or "Chequing") in scaffold.DEBT_KINDS:
            continue
        seen_row = set()
        for part in parts:
            for r in part["rows"]:
                key = (r["date"], r["amount"], r["description"])
                if key not in seen_row:
                    seen_row.add(key)
                    pay_rows.append({**r, "account": k})
        ends = [(q["period"].get("from") or q["period"]["to"], q["period"]["to"]) for q in parts if q.get("period")]
        if ends:
            spans[k] = (min(e[0] for e in ends), max(e[1] for e in ends))
    paid = pay.match(pay.sources(pay_rows, spans), stubs)
    index_of = {}
    # Within a bank: chequing, then savings, then cards — the order a user thinks of them in.
    KORDER = {"Chequing": 0, "Savings": 1, "Credit card": 2}
    for (inst, digits), s in sorted(stmts.items(), key=lambda kv: (kv[0][0], KORDER.get(kv[1].get("kind"), 3), kv[0][1])):
        kind = s.get("kind") or "Chequing"
        name = s.get("product") or (kind if s.get("_nodigits") else f"{kind} {digits[-4:] if s.get('_ofx') else digits}")
        card = kind in scaffold.DEBT_KINDS
        rows = s["rows"]
        debit = any(DEBIT_PURCHASE.search(r["description"]) for r in rows)
        ledger = None if card or kind != "Chequing" else re.sub(r"\W+", "_", f"{inst}_{kind}_{digits}").lower() + ".csv"
        if s.get("holder"):
            holders[s["holder"]] += 1
        acc = {"inst": inst, "name": name, "kind": kind, "id": "—" if s.get("_nodigits") or s.get("_ofx") else "…" + digits,
               "cur": s.get("cur") or "CAD",
               "balance": -s["closing"] if card and s["closing"] is not None else s["closing"],
               "asof": s["period"]["to"], "feeds": "Spending" if card else ("Cash flow" if ledger else "")}
        if ledger:
            acc["ledger"] = ledger
            if debit:
                acc["feeds"] += ", Spending"
        if s.get("_ofx"):
            acc["ofxId"] = digits
            acc["asof"] = s.get("asof") or acc["asof"]
        acc["doc"] = {"file": s["_file"] if s.get("_csv") or s.get("_ofx") else pattern_of(s["_file"]),
                      "closes": "any time" if s.get("_csv") or s.get("_ofx") else int(s["period"]["to"][8:]),
                      "from": first[(inst, digits)], "parser": s["parser"],
                      **({"csv": s["_csv"]} if s.get("_csv") else {}),
                      "into": "spending.csv" if card else (ledger or "banks.json"),
                      "reconcile": s["reconcile"]["rule"] if (card or ledger) else "balance and as-of only"}
        acc.update({k: v for k, v in scaffold.default_axes({**acc, "src": "banks.json"}).items() if k in ("role", "reach")})
        index_of[(inst, digits)] = len(accounts)
        accounts.append(acc)
        src(f"accounts.{name}", f"statement {s['_file']} ({s['parser']}, {'reconciled' if s['reconcile']['ok'] else 'NOT reconciled'})")
    # the ledger pay lands in is the one the largest source is paid into
    payroll_key = index_of.get(paid[0]["account"]) if paid else None
    if payroll_key is not None:
        a = accounts[payroll_key]
        a["feeds"] = "Income, " + (a["feeds"] or "Cash flow")

    # --- accounts from the broker's exports
    broker_names = []
    if holdings:
        f, rows = holdings
        tot, meta = collections.OrderedDict(), {}
        for r in rows:
            n = r.get("Account Number")
            if not n:
                continue
            mv = float(r.get("Market Value") or 0) * ((fx or 1.0) if r.get("Market Value Currency") == "USD" else 1.0)
            tot[n] = tot.get(n, 0.0) + mv
            meta.setdefault(n, (r.get("Account Name", "").strip(), r.get("Account Type", "").strip()))
        used = {a["name"] for a in accounts}
        for n, v in tot.items():
            nick, typ = meta[n]
            kind = typ if typ in scaffold.INVEST_KINDS else "Investment"
            name = nick if nick and nick.isascii() else (typ or "Investment")
            if name in used:
                name = f"{name} {n[-4:]}"
            used.add(name)
            acc = {"inst": EXPORTS["holdings"]["inst"], "name": name, "kind": kind, "id": n, "cur": "CAD",
                   "balance": round(v, 2), "asof": date_in_name(f), "feeds": ""}
            if nick and nick != name:
                acc["seenAs"] = nick            # the user's own nickname, shown so they recognise it
            ax = scaffold.default_axes({**acc, "src": "holdings_latest.csv"})
            acc.update({k: ax[k] for k in ("role", "reach")})
            if "saving" in (nick or "").lower() and acc["role"] == "grow":
                acc["role"], acc["reach"] = "set-aside", "spoken"
                src(f"accounts.{name}.role", "its name says savings — set aside, outside the portfolio (confirm)")
            accounts.append(acc)
            broker_names.append(name)
            src(f"accounts.{name}", f"holdings export {f}")
        month = (date_in_name(f) or datetime.date.today().isoformat())[:7]
        accounts[len(accounts) - len(tot)]["doc"] = {
            "key": "Holdings", "file": pattern_of(f), "closes_label": "any time", "from": month,
            "into": EXPORTS["holdings"]["into"], "reconcile": EXPORTS["holdings"]["reconcile"],
            "alsoCovers": broker_names[1:]}
    # An IBKR statement is one account's, with its own currency and its net asset value; one
    # document covers every IBKR account, the way one Wealthsimple export does.
    if ibkr:
        used = {a["name"] for a in accounts}
        first_i = len(accounts)
        for f, st in sorted(ibkr, key=lambda x: x[1]["asof"]):
            if any(a.get("id") == st["account"] for a in accounts):
                continue
            name = st["alias"] if st["alias"] and st["alias"].isascii() else "IBKR"
            if name in used:
                name = f"{name} {st['account'][-4:]}"
            used.add(name)
            # in the home currency, like every account valued from its holdings (the scaffold
            # writes no balance for one: the first import reads it)
            acc = {"inst": EXPORTS["ibkr"]["inst"], "name": name, "kind": st["kind"], "id": st["account"],
                   "cur": "CAD", "balance": None, "asof": st["asof"], "feeds": ""}
            ax = scaffold.default_axes({**acc, "src": "holdings_latest.csv"})
            acc.update({k: ax[k] for k in ("role", "reach")})
            accounts.append(acc)
            src(f"accounts.{name}", f"IBKR activity statement {f}")
        f0 = sorted(ibkr, key=lambda x: x[1]["asof"])[0]
        accounts[first_i]["doc"] = {
            "key": "Activity statement", "translations": {"zh": {"key": "活动报表"}, "fr": {"key": "Relevé d’activité"}}, "file": pattern_of(f0[0]), "closes_label": "any time", "from": f0[1]["asof"][:7],
            "export": "ibkr", "into": EXPORTS["ibkr"]["into"], "reconcile": EXPORTS["ibkr"]["reconcile"], "tags": ["IBKR"],
            "alsoCovers": [a["name"] for a in accounts[first_i + 1:]]}
    cash_asked = []
    if activities:
        f, rows = activities
        known = {a["id"] for a in accounts}
        extra = collections.OrderedDict()
        for r in rows:
            if r.get("account_id") and r["account_id"] not in known:
                extra.setdefault(r["account_id"], r.get("account_type", "").strip())
        month = (date_in_name(f) or datetime.date.today().isoformat())[:7]
        host = None
        for n, typ in extra.items():
            kind = "Chequing" if "chequ" in typ.lower() else "Savings"
            name = typ or kind
            acc = {"inst": EXPORTS["activities"]["inst"], "name": name, "kind": kind, "id": n,
                   "cur": "USD" if n.endswith("USD") or "usd" in typ.lower() else "CAD",
                   "balance": None, "asof": date_in_name(f), "feeds": ""}
            ax = scaffold.default_axes({**acc, "src": "banks.json"})
            acc.update({k: ax[k] for k in ("role", "reach")})
            accounts.append(acc)
            cash_asked.append(name)
            src(f"accounts.{name}", f"activities export {f} (it names the account but carries no balance)")
            host = host or acc
        host = host or next((a for a in accounts if a["inst"] == EXPORTS["activities"]["inst"] and "doc" not in a), None)
        if host is not None:
            others = [a["name"] for a in accounts if a["inst"] == EXPORTS["activities"]["inst"] and a is not host]
            host["doc"] = {"key": "Activities", "file": pattern_of(f), "closes_label": "any time", "from": month,
                           "into": EXPORTS["activities"]["into"], "reconcile": EXPORTS["activities"]["reconcile"],
                           "alsoCovers": others}

    # --- the plan
    plan = {}
    for x in paid:
        i = index_of.get(x["account"])
        x["account"] = f"{accounts[i]['inst']} {accounts[i]['name']}" if i is not None else ""
    if paid:
        plan["pay"] = paid                       # the screen says each payer, the one-offs too
    if stubs:
        plan["stubs"] = [s["from"] for s in stubs]   # the register files them (scaffold: a paystub document)
    usual = pay.regular(paid)
    left = sum(len(x["extra"]) for x in paid)
    aside = f" ({left} other deposit{'' if left == 1 else 's'} not counted.)" if left else ""
    if usual:
        how = pay.HOW
        said = [f"{money(x['per'])} {how[x['every']]}" + ("" if x["sure"] else " (not sure how often)") for x in usual]
        plan["takeHome"] = pay.total(paid)
        plan["takeHomeNote"] = pay.said(paid)
        src("plan.takeHome", "; ".join(
            f"{x['n']} pay deposit(s) into {x['account']} ({x['name']}): "
            + (f"usually {money(x['per'])}, {how[x['every']]}" if x in usual else "no rhythm")
            + (f", {len(x['extra'])} deposit(s) left out: " + ", ".join(f"{money(e['amount'])} on {e['date']}" for e in x["extra"]) if x["extra"] else "")
            for x in paid))
        questions.append({"id": "pay", "q": "Your pay: " + "; ".join(said) + f" — income {money(plan['takeHome'])} a month?" + aside,
                          "suggest": plan["takeHome"]})
    elif paid:
        questions.append({"id": "pay", "q": "No regular pay in these statements." + aside + " What is your income a month?"})
    else:
        questions.append({"id": "pay", "q": "No payroll deposit in these statements. What is your income a month?"})
    if activities:
        dep = collections.defaultdict(list)
        for r in activities[1]:
            # money reaching the broker from a bank: an EFT into any of its accounts — the chequing
            # doorway some users use, or straight into a TFSA or RRSP (the first full simulation
            # on the demo, 2026-11-07, drafted no investing figure because the demo deposits there)
            if (r.get("activity_type") == "MoneyMovement" and r.get("activity_sub_type") == "EFT"
                    and r.get("currency") == "CAD"):
                a = float(r.get("net_cash_amount") or 0)
                if a > 0:
                    dep[r["effective_date"][:7]].append(a)
        newest = max((r["effective_date"][:7] for r in activities[1]), default="")
        done = [m for m in sorted(dep) if m < newest] or sorted(dep)
        if done:
            m = done[-1]
            plan["invest"] = round(sum(dep[m]))
            src("plan.invest", f"{len(dep[m])} transfer(s) reached the broker in {m}: " + ", ".join(money(x) for x in dep[m]))
            questions.append({"id": "invest", "q": f"In {m}, {' + '.join(money(x) for x in dep[m])} reached your broker. "
                                                  f"Is {money(plan['invest'])} a month your standing investment?", "suggest": plan["invest"]})
    if "invest" not in plan:
        questions.append({"id": "invest", "q": "How much do you move to your broker each month?"})
    # The everyday figure is a month of card purchases, averaged over every month brought: three
    # months of statements draft from three, not from the newest one (2026-11-12). A PDF
    # statement is one month; an OFX or CSV download can span many, so it is split into calendar
    # months and its first and last, usually partial, are left out when there are three or more
    # (nine months of purchases were once offered as the monthly amount, 2026-11-07).
    spend, n_months = 0.0, 0
    for k, s in stmts.items():
        if (s.get("kind") or "") not in scaffold.DEBT_KINDS:
            continue
        parts = every.get(k) or [s]
        rows = {}
        for part in parts:
            for r in part["rows"]:
                if r["amount"] < 0 and not CARD_CREDIT.search(r["description"]):
                    rows[(r["date"], r["amount"], r["description"])] = r     # a row in two files once
        if s.get("_ofx") or s.get("_csv"):
            by_month = collections.defaultdict(float)
            for r in rows.values():
                by_month[r["date"][:7]] += -r["amount"]
            months_ = sorted(by_month)
            use = months_[1:-1] if len(months_) >= 3 else months_[:1]
        else:
            by_month = collections.defaultdict(float)
            for part in parts:
                by_month[part["period"]["to"]] += 0.0
            for r in rows.values():
                to = min((p["period"]["to"] for p in parts if p["period"]["to"] >= r["date"]), default=max(by_month))
                by_month[to] += -r["amount"]
            use = sorted(by_month)
        if use:
            spend += sum(by_month[m] for m in use) / len(use)
            n_months = max(n_months, len(use))
    if spend:
        plan["everyday"] = int(round(spend / 50.0) * 50)
        src("plan.everyday", f"{money(spend)} a month of card purchases, the average of {n_months} month(s), rounded"
            if n_months > 1 else f"{money(spend)} of card purchases on the newest statements, rounded")
        questions.append({"id": "everyday", "q": (f"Your cards show about {money(spend)} of everyday spending a month, "
                                                  f"the average of {n_months} months. " if n_months > 1 else
                                                  f"Your cards show {money(spend)} of everyday spending this month. ") +
                                                 f"Set the guilt-free everyday amount at {money(plan['everyday'])}?",
                          "suggest": plan["everyday"]})
    else:
        questions.append({"id": "everyday", "q": "What everyday amount a month — the guilt-free line, no categories under it?"})
    questions.append({"id": "committed", "q": "Anything paid every month before you choose anything — rent, a mortgage, a loan? "
                                              "And rent you do not pay now but will after FIRE?"})
    # Asked once, in plain words (1.0.1): the FIRE pages show only for yes. Skipped leaves it out,
    # and the page reads that as yes only for someone already investing.
    questions.append({"id": "fire", "q": "Is retiring early — reaching the point where work is optional (FIRE) — something "
                                         "you are working toward? Yes, no, or skip."})
    # Asked as what the government will pay after retirement, not money held today, and age first:
    # the amount follows from the age each starts (2026-12-10).
    questions.append({"id": "pensions", "q": "Government pensions after you retire, if you know them: at what age will CPP "
                                             "and OAS each start, and what will each pay a month from then (CPP: your My "
                                             "Service Canada estimate; OAS: the full amount × your years in Canada after 18 "
                                             "÷ 40)? They pay part of what retirement takes. Skip if not."})
    questions.append({"id": "planBase", "q": "Your planning spend for the FIRE target, a month, rent after FIRE included?",
                      "suggest": plan.get("everyday")})
    plan["planBase"] = plan.get("everyday")

    # --- the investing rule
    grow_ids = {a["id"] for a in accounts if a.get("role") == "grow"}
    tickers = sorted({r["Symbol"] for r in (holdings[1] if holdings else [])
                      if r.get("Symbol") and r.get("Security Type") != "CURRENCY" and r.get("Account Number") in grow_ids})
    # no cap on how many holdings (2026-11-16): a user who never set one was told
    # "inside your limit of 16", the count of the day written in as a rule
    rules = {"buckets": [{"key": "rest", "name": "Holdings", "catchAll": True}]}
    if tickers:
        src("rules", f"{len(tickers)} holdings in the invested accounts; one bucket, no target range, by default")
        questions.append({"id": "buckets", "q": f"You hold {len(tickers)}: {', '.join(tickers)}. Group them into buckets, and does one "
                                                f"have a target range?"})

    # --- the rest, which no file carries
    holder = holders.most_common(1)[0][0] if holders else None
    questions.insert(0, {"id": "user", "q": (f"Your statements say {holder}. " if holder else "") +
                                             "What name should show under FIRE Toad?",
                         "suggest": holder.title() if holder else None})
    questions.insert(1, {"id": "born", "q": "Roughly what year were you born? (Only the retirement-age arithmetic uses it.)"})
    questions.insert(2, {"id": "accounts", "q": f"Is the accounts table right? Change a name, a kind, what an account is for, "
                                                f"or which ones keep a line-by-line ledger."})
    # Accounts the statements show money moving to or from, with no statement of their own: a
    # card-only user's chequing account is one (2026-10-28). Asked by number.
    named = seen_accounts.unregistered(moves, [d for (_i, d) in stmts])
    if named:
        seen_q = "; ".join(f"…{n} ({c} time{'s' if c > 1 else ''}"
                           + "".join(f", {money(v)} {w}" for v, w in ((i, "in"), (o, "out")) if v) + ")"
                           for n, (c, i, o) in sorted(named.items(), key=lambda kv: -(kv[1][1] + kv[1][2])))
        questions.insert(3, {"id": "missing", "q": f"Money moved to or from accounts these files have no statement for: {seen_q}. "
                                                   f"Which are yours — the bank, the kind, the currency, today's balance? "
                                                   f"And any other account these files do not show — a loan, a home, an account abroad?",
                             "seen": sorted(named)})
    else:
        questions.insert(3, {"id": "missing", "q": "Any account these files do not show — savings with no statement this month, "
                                                   "a loan, a home, an account abroad?"})
    if cash_asked:
        questions.insert(4, {"id": "cash", "q": f"What balance does the app show for {', '.join(cash_asked)}? The exports name "
                                                f"{'them' if len(cash_asked) > 1 else 'it'} but carry no balance."})
    others = [r for s in stmts.values() for r in s["rows"]
              if r["amount"] > 0 and "e-transfer" in r["description"].lower()
              and not (holder and holder.replace(" ", "") in r["description"].upper().replace(" ", ""))]
    if others:
        questions.append({"id": "counterparty", "q": "e-Transfers came in from someone else ("
                          + ", ".join(f"{money(r['amount'])} on {r['date']}" for r in others[:4])
                          + "). Is anyone paying you back a loan? Their payments are never counted as income."})
    questions.append({"id": "foreign", "q": (f"You dropped {len(images)} screenshot(s). " if images else "") +
                                            "Anything held in another currency? The bank, the balance, the currency and today's rate."})
    # One OFX file is one document: the first account carries it and it covers the rest.
    by_file = collections.defaultdict(list)
    for a in accounts:
        if a.get("ofxId"):
            by_file[a["doc"]["file"]].append(a)
    for f_, accs in by_file.items():
        accs[0]["doc"]["alsoCovers"] = [x["name"] for x in accs[1:]]
        accs[0]["doc"]["reconcile"] = "the bank's balance less every transaction is the balance the books end on"
        for x in accs[1:]:
            x.pop("doc", None)
        questions.append({"id": f"ofx:{f_}", "q": f"{f_} is an OFX download from which bank? And which of your accounts is each: "
                          + "; ".join(f"…{x['ofxId'][-4:]} ({x['kind']}, {x['cur']} {x['balance']:,.2f})" for x in accs) + "?"})
    # A download's kind and balance are not in the file the way a statement prints them.
    for a in accounts:
        if a.get("doc", {}).get("csv"):
            questions.append({"id": f"csv:{a['name']}", "q": f"{a['inst']} download {a['doc']['file']}: is it a chequing account, a savings "
                              f"account or a credit card (drafted as {a['kind']}), in Canadian or US dollars (the file does not say; drafted as "
                              f"{a['cur']}), and what balance does your banking app show for it today?"})
    # A file that can never be imported as it is waits for no answer: the first import moves it to the
    # Trash (update.bin_unreadable), so it is not among those the monthly import takes up (issue 224)
    reg = {"documents": [a["doc"] for a in accounts if a.get("doc")] + [pay.stub_doc()]}
    for f in unknown + by_hand:
        r = dict(name_file(os.path.join(inbox, f), reg), path=os.path.join(inbox, f))
        if not r["doc"] and never(r, reg):
            what[f] = "never"
    unknown, by_hand = ([f for f in fs if what.get(f) != "never"] for fs in (unknown, by_hand))
    if unknown or by_hand:
        # `files`: the names, for the setup's last screen to say in the user's language (wizard `later`)
        questions.append({"id": "files", "q": "These files were not recognised: " + ", ".join(unknown + by_hand) +
                                              ". What are they?", "files": unknown + by_hand})

    answers = {"user": None, "born": None, "currency": "CAD", "importDay": 1,
               "accounts": accounts, "plan": plan, "rules": rules,
               "foreign": None, "fx": fx, "fxAsof": fx_day,
               "_proposed": proposed, "_open": questions,
               "_files": [{"file": f, "read_as": w, "detail": d} for f, w, d in seen],
               # what the first screen says beside each file (2026-12-04): the accounts it was read
               # as, in fields the page words in the user's language; "" when nothing read it
               "_told": [{"file": f, "accounts": told.get(f, []), "what": what.get(f, "")} for f in files]}
    src("importDay", "default: the 1st")
    if fx:
        src("fx", fx_note)
    return answers


def report(a):
    out = [f"=== setup draft — {len(a['_files'])} file(s) read from inbox/", "", "FILES"]
    for x in a["_files"]:
        out.append(f"  {x['file'][:44]:44}  {x['read_as']:26}  {x['detail']}")
    out += ["", f"ACCOUNTS ({len(a['accounts'])})",
            f"  {'bank':13} {'name':24} {'kind':15} {'number':15} {'balance':>13} {'as of':11} {'for':10} {'reach':7} ledger"]
    for x in a["accounts"]:
        out.append(f"  {x['inst'][:13]:13} {(x['name'] + (' ('+x['seenAs']+')' if x.get('seenAs') else ''))[:24]:24} "
                   f"{x['kind'][:15]:15} {x['id'][:15]:15} {money(x['balance']):>13} {str(x['asof'] or '—'):11} "
                   f"{x.get('role') or '—':10} {x.get('reach') or '—':7} {'yes' if x.get('ledger') else '—'}")
    docs = [(x, x["doc"]) for x in a["accounts"] if x.get("doc")]
    out += ["", f"MONTHLY FILES ({len(docs)})"]
    for x, d in docs:
        out.append(f"  {d.get('file', '')[:44]:44}  closes {str(d.get('closes') or d.get('closes_label')):9} "
                   f"{d.get('parser') or '—':15} → {d['into']}")
    out += ["", "PLAN"]
    for k in ("takeHome", "invest", "everyday"):
        if k in a["plan"]:
            out.append(f"  {k:13} {money(a['plan'][k]):>11}   {a['_proposed'].get('plan.' + k, '')}")
    out += ["", f"QUESTIONS ({len(a['_open'])}) — the scaffold will not run until every one is answered"]
    for i, q in enumerate(a["_open"], 1):
        out.append(f"  {i:2}. {q['q']}" + (f"  [suggested: {q['suggest']}]" if q.get("suggest") not in (None, "") else ""))
    return "\n".join(out)


def run(root, inbox=None, write=False, say=None):
    """Draft the answers from the files in `inbox` (verbs.py). Returns rc, lines (the readable
    report), `draft` (the answers, what --json prints) and `written` (the file, or None)."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    inbox = os.path.abspath(inbox or os.path.join(root, "inbox"))
    if not os.path.isdir(inbox):
        emit(f"  ✗ no inbox at {inbox}", loud_line=True)
        return verbs.result({"draft": None, "written": None}, 1, lines)
    a = propose(root, inbox)
    emit(report(a))
    written = None
    if write:
        dst = os.path.join(root, layout.rel("setup-answers.json"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as fh:
            json.dump(a, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        written = os.path.relpath(dst, root)
        emit(f"\n  → {written} (a draft: answer the questions, then run scaffold.py)")
    else:
        emit("\n  nothing written. Re-run with --write to save the draft.")
    return verbs.result({"draft": a, "written": written}, 0, lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--inbox", help="where the first files are (default: <root>/inbox)")
    ap.add_argument("--write", action="store_true", help="write findata/register/setup-answers.json")
    ap.add_argument("--json", action="store_true", help="print the draft as JSON instead of the report")
    args = ap.parse_args(argv[1:])
    # --json prints the draft alone; the report and the "written" line are the readable form.
    r = run(args.root, inbox=args.inbox, write=args.write, say=None if args.json else print)
    if args.json and r["draft"] is not None:
        print(json.dumps(r["draft"], ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    # How long the draft took, so one setup can be compared with another (2026-11).
    import time
    _t = time.monotonic()
    _rc = main(sys.argv)
    if "--json" not in sys.argv:
        print(f"  time: {time.monotonic() - _t:.1f}s to read the files and draft")
    sys.exit(_rc)
