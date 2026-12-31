#!/usr/bin/env python3
"""Build both dashboards from findata/. Every data constant in the HTML comes from here.

WHY THIS EXISTS. The dashboards bake their data in as constants. Until 2026-09-09 about twenty of
those constants had no source but the page itself — the classified chequing rows, the net-worth
history, the open tasks, the filing grid, the planning assumptions, the investment theses — so a
public copy had to be scrubbed of one person's life, and the setup skill had to "hand over" a page
that still carried the previous user's holdings. Now the page is a template and this is the only
build step: nothing in dashboards/ is typed by hand, and a template with every constant emptied
(`--template`) contains nobody.

Every derivation was checked against the live page before being encoded here — the acceptance
test for the change was that a rebuild from the new files rendered every page byte for byte.

    rebuild.py [root]                 # check only: what would change, and what is already in sync
    rebuild.py [root] --write         # apply, to both dashboards
    rebuild.py [root] --template DIR  # write the dashboards to DIR with every constant emptied
"""
import sys, os, re, io, json, csv, collections
import datetime, calendar

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clock import clock  # noqa: E402
from flows import totals as flow_totals   # the plan's sums, read from its flows -- one place
from flows import unset as flow_unset    # the numbers the user never gave
NOT_SET = "Not set"                       # what dashboards/figures.md says for one of them
import layout                              # where each findata file lives (schema 6)
import loans                               # what a borrower still owes, read from the ledgers -- one place
import deposits                            # what went into the broker each month -- one place
import asks                                # the questions still open, and where the page shows each
import categories                          # the spending categories and their groups -- one place
import languages                           # the languages the page speaks -- one table
import verbs                               # the shape run() returns, shared by every script a month goes through
import tracked  # noqa: E402  the accounts a gain can be told for
import usual                               # a usual month -- computed once, here
import settings                            # the numbers that are the user's to choose -- one table
import fixed                               # which spending rows are a declared committed payment
import fire                                # the FIRE target, progress and months to go -- computed once, here
import savings                             # the savings rate and the years it takes -- computed once, here
import drawdown                            # living on the portfolio and late-life care, at the plan's own ages
import owed                                # which statements are due, and which never arrived
import statements                          # one row per statement, and the gaps between them -- worked out there
import live                                # whether an account is still in use -- one place
import names as naming                     # what an account and a document are called on every screen -- one place
import identify                            # which documents are a broker's export -- one place
import money                               # the home currency and the table of exchange rates -- one place

MAIN_NAMES = ("ly_finance_dashboard.html", "finance_dashboard.html")   # a user's copy, or the template's
INV_NAME = "investment_dashboard.html"
FUND_TYPES = ("bond_fund", "equity_fund")
# What kind of asset a holding is, for the Investing overview's asset-type split. The broker's
# export says it for everything but a fund: cash, crypto, a precious metal and a single stock are
# what they say they are, but an ETF can hold stocks, bonds or gold, so an ETF's class is the
# user's word in rules.json `assetClass` (symbol -> class). A fund abroad says it in foreign.json.
ASSET_CLASSES = ("stocks", "bonds", "cash", "gold", "crypto")
CLASS_OF_TYPE = {"CURRENCY": "cash", "CRYPTOCURRENCY": "crypto", "PRECIOUS_METAL": "gold", "EQUITY": "stocks"}
CLASS_OF_FUND = {"bond_fund": "bonds", "equity_fund": "stocks"}


# What common single-asset ETFs hold, shipped with the setup and owned by nobody (1.0.7, feedback
# 106: eight common funds landed in Not classified). Read only where the user has not said.
_STARTER_CLASSES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                "setup", "data", "starter_asset_classes.json")
try:
    STARTER_CLASSES = json.load(open(_STARTER_CLASSES, encoding="utf-8")).get("classes", {})
except (OSError, ValueError):
    STARTER_CLASSES = {}


def asset_class(sym, sec_type, declared):
    """A holding's class: the user's word, else what the export's type says, else the starter
    map; None when nobody can say (a balanced fund no one has classified)."""
    return declared.get(sym) or CLASS_OF_TYPE.get(sec_type) or STARTER_CLASSES.get(sym)

# The two cuts of net worth, one row per value of one axis (FINANCE.md §8a). The label is what
# the page says, the colour is design (DESIGN.md palette), and both are keyed by the axis value
# so a row keeps its colour whatever else is present.
ROLES = ("grow", "set-aside", "buffer", "owed", "none")
# The by-purpose card (the maintainer, 2026-10-27: each card has to say clearly what it means): one
# row per purpose, read off `role`; cash is split by where it is, because cash abroad is spent
# through a border. The label says what the money is for, the definition behind its ? says
# exactly what counts, and the line under it names the accounts. `where`: all / home / abroad.
PART_ROWS = (
    ("grow", "all", "For FIRE", "#2a78d6",
     "Money whose job is to grow until you stop working. FIRE progress is measured on this, whatever it "
     "holds today: stocks, bonds, or cash waiting to be invested."),
    ("set-aside", "all", "Set aside", "#eda100",
     "Money already promised to a goal, such as a first home or a trip. It is left out of FIRE progress "
     "and out of dry powder."),
    ("buffer", "home", "Cash", "#1baf7a",
     "Bank and cash accounts at home that you live on and can spend today."),
    ("buffer", "abroad", "Cash in {abroad}", "#4a3aa7",
     "Cash held abroad, in the currency it is held in. It counts in net worth, but spending it here "
     "means converting and transferring it first."),
    ("owed", "all", "Owed to you", "#e87ba4",
     "Money you lent, counted until it is paid back."),
    ("none", "all", "Other assets", "#b7bfba",
     "Things you own that are not money, such as a home or a car, at the value you last stated."),
)
# The page reads each row's words from the string table (templates/dashboards/strings.json) by key:
# `t` the label, `qt` the definition; "k" stays the English label, which plan.json's descriptions
# are keyed by. A reach row's key is "reach.<value>", its generic line "reach.<value>.desc".
PART_KEY = {("grow", "all"): "nw.part.for_fire", ("set-aside", "all"): "nw.part.set_aside",
            ("buffer", "home"): "nw.part.cash", ("buffer", "abroad"): "nw.part.cash_abroad",
            ("owed", "all"): "nw.part.owed", ("none", "all"): "nw.part.other"}
REACH_ROWS = (("today", "Spendable today", "#1baf7a"), ("costs", "Taxed to take out", "#eda100"),
              ("spoken", "Promised to a goal", "#eb6834"), ("lent", "Lent out", "#e87ba4"),
              ("locked", "In property", "#c98500"), ("abroad", "Held abroad", "#4a3aa7"))


# The shape of findata/ this script builds from. profile.json carries the same number; when
# they differ the workspace needs tools/migrate_<from>to<to>.py before anything is rebuilt.
# 2 = page constants moved into findata (2026-09-09); 3 = alerts.json replaced by imports.json
# and decisions.json (2026-09-10); 4 = every account row carries the five axes side / role /
# reach / value / against, and feeds keeps only the flow words (2026-09-10, FINANCE.md §8a);
# 5 = the monthly plan is flows (income / committed / saving / everyday) and plan.json's
# imputedRent is a committed flow that starts after FIRE (2026-09-10, FINANCE.md §8b); 6 =
# findata/ is three folders, register / ledgers / history, one per layer (2026-09-10, layout.py);
# 11 = spending is what it is, not how it was paid: fifteen categories in three groups, no
# Subscription category, and chequing rent, bills, cash and fees in spending.csv (2026-10-29);
# 12 = every merchant held against the fifteen categories, a better fit asked (2026-10-30);
# 13 = a card's cash back is income in rewards.csv, filed again from the archive (2026-10-30);
# 22 = a home currency in profile.json and one table of exchange rates, rates.json (money.py),
# in place of fx.json, foreign.json's cadPerUnit and prices.json's usdcad (2026-12-06).
# 23 = what a user typed carries its words in other languages under `translations`, keyed by
# language ({"translations": {"zh": {"name": …}}}), not in a `zh` object (2026-12-06).
# 24 = an account's row may carry `closed`, the day it stopped being used (live.py): no file
# changes shape, and a tool at 23, which would count a closed account again, refuses the folder
# (2026-12-07).
# 25 = the income flow may carry `pay`, each payer's deposit and what a pay stub says (gross, the
# deductions, net), and a pay stub is a document filed in archive/ (pay.py, 2026-12-10).
# 26 = every register has the pay stub document (pay.stub_doc): at 25 only a setup that brought a
# stub had it, and a stub dropped later was "not recognised" (2026-12-10).
# 27 = an account is named one way on every screen (names.py): `stmtLabel`, its second name, is
# gone, and so are an account's translated name and kind; spending rows, "complete to" and the
# statement gaps name an account by its key (2026-12-11).
# 28 = the broker ledgers belong to every broker (broker.py): ws_activities.csv is
# broker_activities.csv (2026-12-14).
# 29 = a snapshot says which accounts it measured (tracked.py): `measured`, and `accounts` with
# each one's value, so an account with a typed balance is never read as a gain (2026-12-26).
# 30 = statements.csv has a row for every statement, an account that keeps only its balance
# included, so a month its bank sent none for is told from one that is missing (2026-12-30).
# 31 = a statement is in the books once: a card statement an earlier import recorded twice has one
# copy left, held against its original in archive/ (2026-12-30).
SCHEMA = 31


def same(a, b):
    """Deep equality that compares numbers by value, so 0 and 0.0 are not a difference."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-9
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


# ---------------------------------------------------------------- source data
def blank(root):
    """A folder made by the app and not set up yet: profile.json says `blank`, and there is no
    register. Since 1.3.0 the setup has a Skip (2026-12-02), which opens the dashboard of such a folder; it is built from the register the setup
    would write for no account at all, held in memory — nothing is written to findata/."""
    if os.path.exists(layout.path(root, "accounts.json")):
        return False
    try:
        return bool(json.load(open(layout.path(root, "profile.json"), encoding="utf-8")).get("blank"))
    except (OSError, ValueError):
        return False


def empty_register(today):
    """{findata file name: parsed content} for no account at all, from the setup's own scaffold."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "setup", "scripts"))
    import scaffold
    out = {}
    for rel, text in scaffold.build({"user": "", "accounts": []}, today).items():
        name = os.path.basename(rel)
        out[name] = json.loads(text) if name.endswith(".json") else list(csv.DictReader(io.StringIO(text)))
    return out


def load(root):
    fd = lambda n: layout.path(root, n)
    empty = empty_register(datetime.date.today().isoformat()) if blank(root) else {}
    # A workspace someone has just set up has balances but no history yet, and it never has the
    # ledger files named after somebody else's banks. Missing CSVs read as empty rather than
    # crashing; missing JSON is a real problem, because those carry the structure — except the
    # few that a workspace legitimately lacks, which get an empty default below.
    def rd(n):
        p = fd(n)
        return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []
    def jd(n, default=None):
        p = fd(n)
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))
        if n in empty:
            return empty[n]
        if default is None:
            raise SystemExit(f"{layout.rel(n)} is missing — the setup skill writes it")
        return default
    accounts = jd("accounts.json")
    d = {"spending": rd("spending.csv"), "rewards": rd("rewards.csv"), "acts": rd("broker_activities.csv"),
         "hold": rd("holdings_latest.csv"),
         "banks": jd("banks.json"), "foreign": jd("foreign.json"), "profile": jd("profile.json"),
         "rules": jd("rules.json"), "accounts": accounts, "funds": jd("funds.json"),
         "plan": jd("plan.json"),
         "tasks": jd("tasks.json", {"tasks": []}),
         "filings": jd("filings.json", {"filed": {}}),
         "imports": jd("imports.json", {"imports": []}),
         "decisions": jd("decisions.json", {"decisions": []}),
         "statements": statements.load(root),
         "nw_hist": jd("networth_history.json", {"snapshots": []}),
         # The ledgers this workspace actually has, keyed by account key.
         "ledgers": {a["key"]: rd(a["ledger"]) for a in accounts["accounts"] if a.get("ledger")},
         "hist": jd("investment_history.json", {"snapshots": []}),
         # the benchmark's daily prices (prices.py); absent until the first fetch
         "prices": jd("prices.json", {}),
         "returns": jd("returns.json", {}),
         "merchants": jd("merchants.json")}
    # A broker's export covers every account the login can see, including one held there that is
    # not the user's money (`notOwned` in the register). Those rows are dropped here, once, so no
    # total, position or income figure can count them.
    others = {x["id"] for x in accounts.get("notOwned", [])}
    d["hold"] = [r for r in d["hold"] if r.get("Account Number") not in others]
    d["acts"] = [r for r in d["acts"] if r.get("account_id") not in others]
    have = int(d["profile"].get("schema", 2))
    if have < SCHEMA:
        raise SystemExit(f"findata/ is schema {have} and this tool builds schema {SCHEMA} — run "
                         f"tools/migrate_{have}to{have+1}.py on the workspace first, then rebuild")
    if have > SCHEMA:
        raise SystemExit(f"findata/ is schema {have}, newer than this tool ({SCHEMA}) — sync a newer tool")
    d["card_interest"] = rd("card_interest.csv")   # absent until the first import after 1.0.1
    d["clock"] = clock(root)[0].isoformat()     # the date age is measured from (clock.py)
    # Exchange rates (money.py, schema 22): one table, the Bank of Canada's rate by day. A balance
    # in US dollars is valued at the newest rate on or before today; a currency with no rate yet
    # counts as nothing and D9 says so, never as 1. (Flows taking their own day's rate is the
    # next step of the multi-currency plan; until then they take today's too, as before.)
    d["rates"] = money.Rates(jd("rates.json", money.empty(money.home(d["profile"]))), money.home(d["profile"]))
    d["held"] = sorted(money.held(root))          # the currencies other than home it holds
    # an amount in any currency in the home one, at today's rate; no rate yet → nothing (D9)
    d["home"] = lambda amt, cur: d["rates"].to_home(float(amt), cur or d["rates"].home, d["clock"]) or 0.0
    d["strings"] = page_strings(root)            # the page's sentences, every language
    return d


def cashflow_rows(d, accs, half, wsinc):
    """The monthly cash-flow rows, from the typed ledgers (schema 9; they used to be copied into
    cashflow.json by the import, and nothing checked the copy). One row per month from the first
    ledger row to the newest: what payroll delivered, what came in typed Gift / Other /
    Repayment, the cash back a card paid (rewards.csv), what moved to the broker and back (a Transfer whose label names the broker), how
    many of the outgoing ones were exactly half the monthly investing amount, and the broker's
    own income for the month. Only ledgers whose `feeds` include "Cash flow" count."""
    # every broker that holds part of the portfolio: a transfer to any of them is investing
    brokers = {(a.get("inst") or "").lower() for a in accs if a.get("role") == "grow" and a.get("value") == "export"} - {""}
    rows = collections.defaultdict(lambda: {"payroll": 0.0, "wsOut": 0.0, "wsIn": 0.0, "gift": 0.0,
                                            "other": 0.0, "repaid": 0.0, "inv": 0.0, "rewards": 0.0, "nRule": 0})
    for a in accs:
        if not a.get("ledger") or "Cash flow" not in (a.get("feeds") or ""):
            continue
        for r in d["ledgers"].get(a["key"], []):
            t, amt, lab = r.get("type") or "", float(r["amount"] or 0), (r.get("label") or "").lower()
            m = rows[r["date"][:7]]
            if t == "Payroll" and amt > 0: m["payroll"] += amt
            elif t == "Gift" and amt > 0: m["gift"] += amt
            elif t in ("Other", "Government", "Rent") and amt > 0: m["other"] += amt   # a refund, a benefit, or rent received, shown with Other
            elif t == "Repayment" and amt > 0: m["repaid"] += amt
            elif t == "Transfer" and any(x in lab for x in brokers):
                if amt < 0:
                    m["wsOut"] += -amt
                    if abs(-amt - half) < 0.01: m["nRule"] += 1
                else:
                    m["wsIn"] += amt
    for w in wsinc:
        rows[w["ym"]]["inv"] += w["div"] + w["int"] + w["lend"] + w["tax"]
    # a deposit straight into the broker that the user says was a gift (plan.json `brokerGifts`):
    # no ledger ever shows it, and the export cannot say where it came from. D29 holds each to it.
    for g in (d.get("plan") or {}).get("brokerGifts", []):
        rows[g["date"][:7]]["gift"] += d["home"](g.get("counted", g["amount"]), g.get("currency"))
    # a card's cash back (rewards.csv): income, on its own line, never pay -- like the broker's
    # income, it never reaches chequing
    for r in d.get("rewards", []):
        rows[r["date"][:7]]["rewards"] += d["home"](r["amount"], r.get("currency"))
    return [dict(ym=ym, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in m.items()})
            for ym, m in sorted(rows.items())]


def account_sets(d):
    """Which broker account is what. The classification is NOT in the code and NOT in the
    holdings export -- it is the `role` axis of accounts.json (schema 4). Dry powder is not an
    axis: rules.json names the symbols, and they are counted inside every `grow` account."""
    port, earm = set(), set()
    for a in d["accounts"]["accounts"]:
        if a.get("src") != "holdings_latest.csv":
            continue
        if a.get("role") == "grow": port.add(a["id"])
        if a.get("role") == "set-aside": earm.add(a["id"])
    return port, earm, set(port)


def holdings_by_account(d):
    mv, bv = collections.defaultdict(float), collections.defaultdict(float)
    sym = collections.defaultdict(lambda: collections.defaultdict(float))
    for r in d["hold"]:
        n, v, cur = r.get("Account Number"), r.get("Market Value"), r.get("Market Value Currency")
        if not n or not v:
            continue
        cad = d["home"](v, cur)
        mv[n] += cad
        sym[n][r.get("Symbol")] += cad
        if r.get("Book Value (CAD)"):
            bv[n] += float(r["Book Value (CAD)"])
    return mv, bv, sym


def return_history(d, positions, fgn_funds, by_id):
    """The Drawdown page's backtest: every year since 1928, as one real return for the portfolio
    mixed the way it is today. The mix is the growth accounts' holdings by asset class (the same
    classes as the Portfolio page's split, foreign funds included); each class takes its column of
    returns.json, and the year's inflation is taken out. Crypto has no century of history, so it is
    counted as stocks, which understates how much it swings; a holding nobody has classified, or
    of a class with no history, is counted as stocks too. {} when the returns have not been fetched."""
    rows = (d.get("returns") or {}).get("years") or []
    if not rows:
        return {}
    mix = collections.defaultdict(float)
    for p in positions:
        if (by_id.get(p["_id"]) or {}).get("role") == "grow":
            mix[p.get("class") or "stocks"] += p["mv"]
    for f in fgn_funds:
        mix[CLASS_OF_FUND.get(f["type"]) or "stocks"] += f["value"] * f["_rate"]
    col = {"stocks": 1, "cash": 2, "bonds": 3, "gold": 4}
    for k in [k for k in mix if k not in col]:      # crypto, and a class D25 will name
        mix["stocks"] += mix.pop(k)
    tot = sum(mix.values()) or 1
    w = {k: round(v / tot, 4) for k, v in mix.items() if v > 0}
    real = [[r[0], round((1 + sum(w[k] * r[col[k]] for k in w)) / (1 + r[5]) - 1, 5)] for r in rows]
    # what this mix earned a year, after inflation, over the whole record: said beside the return
    # setting (1.0.7), a fact about the past, never a suggestion
    g = 1.0
    for _, x in real:
        g *= 1 + x
    avg = round(g ** (1 / len(real)) - 1, 4) if real else None
    return {"mix": w, "years": real, "avg": avg, "source": d["returns"]["source"], "asof": d["returns"]["asof"]}


def benchmark_run(d):
    """The Performance page's one comparison: the same money, put into the benchmark on the days
    it actually went in. It starts from the first snapshot that measured an account — the furthest
    back the value is known — buys the benchmark with that value, then with every amount that
    moved into or out of the accounts afterwards (the broker's MoneyMovement rows, both
    directions, US dollars at the Bank of Canada rate of the day), and values the units on the
    newest snapshot's date. Both sides are the accounts with a holdings file (tracked.py): a typed
    balance has no deposits on file, and the foreign funds' deposits are not in any export.
    {} when no benchmark is named or its prices have not been fetched; {"symbol", "have"} alone
    when one is named and fewer than two snapshots can be compared."""
    bench, pr = d["rules"].get("benchmark") or {}, d.get("prices") or {}
    sym = bench.get("symbol")
    if not sym:
        return {}
    snaps = tracked.usable(d["hist"]["snapshots"])
    if len(snaps) < 2:
        return {"symbol": sym, "have": len(snaps)}
    if (pr.get("benchmark") or {}).get("symbol") != sym:
        return {}
    px = pr["benchmark"]["series"]
    bcur = pr["benchmark"].get("currency", "USD")
    def at(series, day, default=None):
        v = default
        for dd, x in series:
            if dd > day:
                break
            v = x
        return v
    # the rate of the day; before the table's first one, the earliest it has
    first = d["rates"].series.get(bcur, [[None, None]])[0][1]
    rate = lambda cur, day: d["rates"].rate(cur, day) or (first if cur == bcur else d["rates"].rate(cur)) or 0.0
    cad = lambda day: at(px, day) * rate(bcur, day)
    t0, t1 = snaps[0]["date"], snaps[-1]["date"]
    if at(px, t0) is None or not rate(bcur, t0):   # no price, or no rate for its currency yet (D9)
        return {}
    moves = [(r["effective_date"], r.get("account_id"),
              float(r.get("net_cash_amount") or 0) * rate(r.get("currency") or d["rates"].home, r["effective_date"]))
             for r in d["acts"] if r.get("activity_type") == "MoneyMovement"]
    flows = tracked.flows(snaps, moves, d["accounts"]["accounts"])
    units, path, fi = snaps[0]["measured"] / cad(t0), [], 0
    # every day with a price, and every day money moved: a weekend has no price of its own
    for day in sorted({dd for dd, _ in px} | {f[0] for f in flows}):
        if day < t0 or day > t1:
            continue
        while fi < len(flows) and flows[fi][0] <= day:
            units += flows[fi][1] / cad(flows[fi][0]); fi += 1
        path.append([day, round(units * cad(day))])
    while fi < len(flows):
        units += flows[fi][1] / cad(flows[fi][0]); fi += 1
    shadow = round(units * cad(t1))
    source = dict(pr.get("source", {}))
    if bcur != d["rates"].home:          # and where the rate of each day came from
        used = sorted({p[2] for p in d["rates"].series.get(bcur, [])}, key=lambda x: money.RANK.get(x, 9))
        source["rates"] = "; ".join(money.SOURCES.get(x, x) for x in used)
    return {"symbol": sym, "name": bench.get("name", sym), "why": bench.get("why", ""),
            **tr_as(bench, {"name": "name", "why": "why"}),   # DESIGN.md §5b″
            "from": t0, "to": t1, "start": round(snaps[0]["measured"]), "end": round(snaps[-1]["measured"]),
            "put": round(sum(f[1] for f in flows)), "flows": flows, "shadow": shadow,
            "benchRet": round(cad(t1) / cad(t0) - 1, 4), "path": path,
            "actual": [[h["date"], round(h["measured"])] for h in snaps],
            "pricesAsof": pr.get("asof"), "source": source}


def clean(obj):
    """Strip the editor-facing keys (`note`, `zh_*`, `fr_*`…) from a findata object before it
    reaches a page."""
    return {k: v for k, v in obj.items() if not languages.editor_only(k)}


def tr_as(o, names):
    """A user record's translations ({"translations": {"zh": {field: …}}}, DESIGN.md §5b″)
    under the names the page gives its fields: {"translations": {"zh": {page_name: …}}}, or {}
    when it carries none. `names` is {field: page_name}; a map keyed by label says {label: "d"}."""
    tr = {}
    for lang, fields in ((o or {}).get("translations") or {}).items():
        got = {k: fields[f] for f, k in names.items() if isinstance(fields, dict) and fields.get(f)}
        if got and languages.known(lang):
            tr[lang] = got
    return {"translations": tr} if tr else {}


# ---------------------------------------------------------------- derivations
def derive(d):
    out = {}
    out["STR"] = d["strings"]
    out["LANGS"] = languages.page_table()
    accs = d["accounts"]["accounts"]
    # An account the user closed is in no total from then on (live.py, FINANCE.md §8a): what it
    # held at the broker and abroad is taken out here, once, before any sum. Here and not where the
    # files are read, so that close_account.py can ask this function, on the same files, what net
    # worth is with one account closed or open again (until 2026-12-07 the positions were dropped
    # on reading, and opening a closed broker account again was said to change nothing).
    d = dict(d, hold=live.holdings_in_use(d["hold"], accs), foreign=live.foreign_in_use(d["foreign"], accs, FUND_TYPES))
    port, earm, dry = account_sets(d)
    mv, bv, sym = holdings_by_account(d)
    fj, bank, plan, prof = d["foreign"], d["banks"], d["plan"], d["profile"]
    by_id = {a["id"]: a for a in accs}
    label_of = lambda acct_id: (by_id.get(acct_id) or {}).get("label") or (by_id.get(acct_id) or {}).get("name") or acct_id

    # --- SPENDING: a straight copy of the ledger, with the statement tag split off the note
    # a row's account is the account's key; the page names it (names.py, ACCT.accounts[].shown)
    ACCT_OF = {a["spendTag"]: a["key"] for a in accs if a.get("spendTag")}
    spend = []
    for r in d["spending"]:
        m = re.search(r'\s*\[([A-Za-z]+\d+)/\d{8}\]\s*$', r["note"])
        spend.append({"date": r["date"], "amount": round(float(r["amount"]), 2),
                      "currency": r["currency"], "category": r["category"],
                      "note": r["note"][:m.start()].strip() if m else r["note"].strip(),
                      "acct": ACCT_OF.get(m.group(1)) if m else None})
    spend_unsorted = list(spend)                 # row for row with d["spending"], for the marks below
    # a purchase whose merchant still waits for its category (asks.py): counted as filed, and marked
    open_m = {asks.merchant_of(x) for x in d["decisions"]["decisions"] if x.get("status") == "open" and x.get("kind") == "merchant"}
    for e, r in zip(spend, d["spending"]):
        if asks.merchant_key(r["note"]) in open_m:
            e["ask"] = 1
    spend.sort(key=lambda e: e["date"])          # stable: same-day rows keep ledger order
    # Fixed costs are only what the user declared (fixed.py, 1.0.7): the rows that are a committed
    # flow's payment carry `fx`; everything else spent is everyday, whatever its category.
    for i in fixed.mark(spend, flow_totals(d["funds"]["plan"])["committedNow"], categories.groups(plan)):
        spend[i]["fx"] = 1
    out["SPENDING"] = spend

    # --- CHEQUING: the classified rows of every ledger. The classification is the `type`
    # column of the ledger itself (a row without one is not shown); `label` overrides the bank's
    # description for display. Until 2026-09-09 this list was typed into the page.
    chq = []
    for a in accs:
        if not a.get("ledger"):
            continue
        for r in d["ledgers"].get(a["key"], []):
            if r.get("type"):
                # `raw` is the bank's own words, kept beside a label so a search by merchant finds it
                chq.append({"date": r["date"], "desc": r.get("label") or r["description"],
                            "type": r["type"], "amount": float(r["amount"]), "acct": a["key"],
                            **({"raw": r["description"]} if r.get("label") and r["label"] != r["description"] else {})})
    chq.sort(key=lambda r: r["date"])
    out["CHEQUING"] = chq

    # --- CATS: the categories, their group (the user's moves applied) and colour, from
    # categories.py -- the page used to carry its own list of seven.
    out["CATS"] = categories.page_table(plan)

    # --- SUB_KEYS: the charges that repeat, measured from the rows (categories.recurring) --
    # until 2026-10-29 a list of brands filed as Subscription in merchants.json. Each spending row
    # of one is marked `sub` with its name, which is what the subscriptions list and "a
    # subscription" page reads.
    # several spellings of one service, named once by the user (merchants.json `brand`)
    brands = {categories.brand_of(m["match"]): m["brand"] for m in d["merchants"]["merchants"] if m.get("brand")}
    rec = categories.recurring(d["spending"], brands)
    names = {}
    for r, e in zip(d["spending"], spend_unsorted):
        b = categories.brand_of(r["note"])
        b = brands.get(b, b)
        if b in rec and r.get("category") not in categories.NEVER_RECURRING:
            e["sub"] = names.setdefault(b, b if b in brands.values() else b.title())
    out["SUB_KEYS"] = [{"name": names[b], "amount": v["amount"], "months": v["months"]}
                       for b, v in sorted(rec.items()) if b in names]
    # a charge paid once a year (said so in merchants.json, or seen a year apart) is marked `yr`:
    # months are compared with it spread over the twelve it pays for (FINANCE.md §3a)
    said = {brands.get(categories.brand_of(m["match"]), categories.brand_of(m["match"]))
            for m in d["merchants"]["merchants"] if m.get("every") == "year"}
    yr = categories.yearly(d["spending"], brands, said)
    for r, e in zip(d["spending"], spend_unsorted):
        b = categories.brand_of(r["note"])
        if brands.get(b, b) in yr and float(r["amount"]) > 0:
            e["yr"] = 1

    # The demo's "today" is its own newest data, the same clock the checkers use (clock.py).
    today = d["clock"]
    out["TODAY"] = today
    out["PROFILE"] = clean(prof)
    out["RULES"] = clean(d["rules"])
    out["IMPORT_DAY"] = prof.get("importDay", 1)
    # The institutions that hold the portfolio. Its name was written into a dozen strings on
    # both pages; now every one of them reads this. Two brokers are both named (2026-12-14).
    broker = " / ".join(dict.fromkeys(a["inst"] for a in accs if a.get("role") == "grow" and a.get("value") == "export")) \
        or "your broker"
    out["BROKER"] = broker
    out["BORN"] = prof.get("born")
    # The register, with each account's and each one-account document's name on every screen
    # (`shown`, names.py): the page reads it and never makes a name of its own (2026-12-11).
    # `brokerFile` says a document is a broker's export (identify.export_of): it lists every
    # account at the broker, and carries the balance only of those whose value is "export", so
    # the Accounts page dates and counts an account by the documents that carry its balance
    # (2026-12-15: a cash account was dated by the activities export, which never carries it).
    out["ACCT"] = dict(d["accounts"],
                       accounts=[dict(a, shown=naming.account(a)) for a in accs],
                       documents=[dict(x, brokerFile=bool(identify.export_of(x)),
                                       **({"shown": naming.document(x, accs)} if len(x.get("covers") or []) == 1 else {}))
                                  for x in d["accounts"].get("documents", [])])
    out["FUNDS"] = d["funds"]

    # --- the user's plan: the figure the FIRE target is built on, the months excluded from
    # every comparison, and the projection / late-life care assumptions
    out["PLAN_BASE_DEFAULT"] = plan["planBase"]
    # The FIRE goal is a declaration (1.0.1): true, false, or None when never asked. The page
    # reads None as yes only for someone already investing.
    out["FIRE_GOAL"] = (plan.get("fire") or {}).get("goal")
    # The fixed part of the planning figure: every committed flow still paid after FIRE, paid
    # today or not (a user who does not pay rent yet has one that starts at FIRE). Added to the
    # measured average on FIRE so the two can be compared.
    out["COMMITTED_KEEP"] = flow_totals(d["funds"]["plan"])["committedKeep"]
    out["MONTH_SKIP"] = plan.get("skipMonths", {})
    ret = plan.get("retirement", {})
    out["ANCHOR_Y"] = ret.get("anchorYear", int(today[:4]))
    out["LIFE_TO"] = ret.get("lifeTo", 95)
    # The return the years-to-go figures assume: the user's setting (settings.py `growth`), else
    # the retirement block's own, else 5%. Coast and the drawdown read it too, so one page never
    # grows money at two rates.
    _files = {"plan.json": plan, "funds.json": d["funds"], "profile.json": prof}
    growth = settings.value("growth", _files) if settings.stored("growth", _files) is not None else round(ret.get("coastR", 0.05) * 100, 2)
    out["COAST_R"] = growth / 100
    out["HOME_CARE"] = ret.get("homeCare", {})
    # Government pensions (1.0.1): CPP and OAS as the user gives them, in today's dollars a month,
    # from the age each starts (at setup, or in Settings since 2026-12-10). They pay part of what the drawdown takes.
    # Where each figure comes from is named by the pension (CPP: the My Service Canada estimate;
    # OAS: worked out from years in Canada), never read from a stored `source`: a folder from
    # 1.7.x still carries "My Service Canada" on OAS, which estimates CPP only (2026-12-10).
    # A name may carry its translations beside it (DESIGN.md §5b″); the page's own() picks them.
    out["PENSIONS"] = [{"k": p["name"], "v": p["monthly"], "from": p.get("from", 65), "asof": p.get("asof", ""),
                        **tr_as(p, {"name": "k"})}
                       for p in ret.get("pensions", []) if p.get("monthly")]   # 0 or none: not counted
    out["LTC_TIERS"] = ret.get("ltcTiers", [])

    out["NW_HISTORY"] = [{k: v for k, v in h.items() if k in ("ym", "v", "cadOnly")}
                         for h in d["nw_hist"]["snapshots"]]
    # The portfolio, one value per month (newest snapshot in each), for the FIRE trajectory's
    # "actual" line. FIRE is measured on the portfolio, not on net worth.
    ph = {}
    for h in d["hist"]["snapshots"]:
        ph[h["date"][:7]] = round(h["cadInv"] + (h.get("foreign") or 0))
    out["PORT_HISTORY"] = [{"ym": k, "v": v} for k, v in sorted(ph.items())]
    out["PERF"] = benchmark_run(d)
    out["TASKS"] = d["tasks"]["tasks"]
    out["GAPS"] = d["accounts"].get("missing", [])
    out["SUBMITTED"] = d["filings"]["filed"]

    # --- WSINC: dividends, interest, stock lending and withholding tax, in the home currency
    # `by` splits the month's dividends by fund, so the page can say which holdings pay and how often.
    inc = collections.defaultdict(lambda: collections.defaultdict(float))
    by = collections.defaultdict(lambda: collections.defaultdict(float))
    curs = collections.defaultdict(set)     # the currencies other than home paid in, so the note names only their rates
    for r in d["acts"]:
        ym = r["effective_date"][:7]
        a = d["home"](r["net_cash_amount"] or 0, r["currency"])
        t, desc = r["activity_type"], r["description"].lower()
        if t in ("Dividend", "Interest", "Tax") and r["currency"] and r["currency"] != d["rates"].home:
            curs[ym].add(r["currency"])
        if t == "Dividend":
            inc[ym]["div"] += a
            by[ym][r.get("symbol") or "Other"] += a
        elif t == "Interest": inc[ym]["lend" if "lending" in desc else "int"] += a
        elif t == "Tax": inc[ym]["tax"] += a
    out["WSINC"] = [{"ym": k, "div": round(v["div"], 2), "int": round(v["int"], 2),
                     "lend": round(v["lend"], 2), "tax": round(v["tax"], 2),
                     "by": {s: round(x, 2) for s, x in sorted(by[k].items())},
                     **({"cur": sorted(curs[k])} if curs[k] else {})}
                    for k, v in sorted(inc.items())]

    # --- WSDEP: what went into the broker each month (deposits.py): where a deposit first lands,
    # the broker's cash account when there is one, read from that account's own ledger once it
    # keeps one (2026-12-14: the broker's activity export stopped carrying it, and November read 0).
    half = round(flow_totals(d["funds"]["plan"])["invest"] / 2, 2)
    brokers = {a["inst"] for a in accs if a.get("value") == "export"}
    doors = [(a["inst"], a.get("cur") or d["rates"].home, d["ledgers"].get(a["key"], [])) for a in accs
             if a.get("inst") in brokers and a.get("kind") == "Chequing" and a.get("ledger")]
    out["WSDEP"] = deposits.monthly(d["acts"], doors, d["rates"].home, half,
                                    {a["id"]: a["inst"] for a in accs if a.get("id")})

    # --- STMT_END / LEDGER_THRU / DOC_LATEST: how far each source reaches, read off the files
    def newest(rows, col, tag):
        ds = set()
        for r in rows:
            for m in re.finditer(tag + r'/(\d{8})', r.get(col) or ""):
                ds.add(m.group(1))
        return max(ds) if ds else None
    iso = lambda s: s and f"{s[:4]}-{s[4:6]}-{s[6:]}"
    stmt, thru = {}, {}
    for a in accs:
        # a closed account reports nothing further, so it holds nothing back (live.py): one closed
        # card kept "complete to" at its last statement, and the usual month with it
        if live.is_closed(a):
            continue
        if a.get("ledger") and a.get("stmtTag"):
            thru[a["key"]] = iso(newest(d["ledgers"].get(a["key"], []), "statement", a["stmtTag"]))
        # the sources of spending (a spendTag), by account key: a month is fully reported when each
        # of them reaches its end. Until 2026-12-11 this read stmtLabel, which the setup wrote on
        # every account with a ledger and never on a card, so a set-up user's card held nothing back.
        if not a.get("spendTag"):
            continue
        if a.get("ledger") and a.get("stmtTag"):
            stmt[a["key"]] = thru[a["key"]]
        else:
            stmt[a["key"]] = iso(newest(d["spending"], "note", a["spendTag"]))
        # its last statement is in (a document's `until`, live.py): it reports nothing further
        # either, and holds nothing back from then on
        if live.acct_reached(a, d["accounts"].get("documents", []), {x.get("key"): x for x in accs}, d["filings"].get("filed")):
            stmt.pop(a["key"], None)
    out["STMT_END"] = stmt
    out["LEDGER_THRU"] = thru
    # A first month is a full month only if every source with spending in it covers its first day
    # (1.0.7: eleven days of one card were counted as one of three full months and
    # pulled a usual month down). A statement carries its closing day; the first one is taken to
    # open the day after the same date a month before. Such a month is left out of comparisons
    # the way a user's own skipped month is, and says why; its totals stay whole.
    def oldest(rows, col, tag):
        ds = [m.group(1) for r in rows for m in re.finditer(tag + r'/(\d{8})', r.get(col) or "")]
        return min(ds) if ds else None
    start = {}
    for a in accs:
        if not a.get("spendTag"):
            continue
        o = oldest(d["ledgers"].get(a["key"], []), "statement", a["stmtTag"]) if a.get("ledger") and a.get("stmtTag") \
            else oldest(d["spending"], "note", a["spendTag"]) if a.get("spendTag") else None
        if o:
            y, m, dd = int(o[:4]), int(o[4:6]), int(o[6:])
            py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
            opened = datetime.date(py, pm, min(dd, calendar.monthrange(py, pm)[1])) + datetime.timedelta(days=1)
            start[a["key"]] = opened.isoformat()
    if spend:
        m0 = spend[0]["date"][:7]
        late = sorted({e["acct"] for e in spend if e["date"].startswith(m0) and e.get("acct") and start.get(e["acct"], "") > m0 + "-01"})
        if late and m0 not in out["MONTH_SKIP"]:
            # the page's own sentence, as a key the page reads in its language (the user's reasons are strings)
            out["MONTH_SKIP"] = dict(out["MONTH_SKIP"], **{m0: {"t": "usual.skip_partial_first", "accounts": late}})
    # A gap between two statements of one account (statements.py, FINANCE.md §4a, 1.4.0): every
    # calendar month it touches has money that moved with no rows, so it is left out of every
    # comparison and average, and says which account. A user's own reason for a month stands.
    # The gap is listed on the Accounts page with the balances on each side; one the user said
    # cannot be had is marked so, and its months stay out all the same.
    # An account that keeps only its balance leaves no month out: its money in and out was never in
    # them. What its gap says, a month whose statement is missing, is on its own row (STMT_OWED).
    gone = owed.unavailable(d["decisions"]["decisions"])
    stmt_gaps = []
    for g in statements.gaps(d["statements"]):
        if statements.balance_only(next((x for x in accs if x["key"] == g["account"]), None)):
            continue
        name = g["account"]          # the account's key: the page names it (names.py)
        for m in statements.months(g):
            had = out["MONTH_SKIP"].get(m)
            if had is None or (isinstance(had, dict) and had.get("t") == "usual.skip_partial_first"):
                out["MONTH_SKIP"] = dict(out["MONTH_SKIP"], **{m: {"t": "usual.skip_gap", "accounts": [name]}})
            elif isinstance(had, dict) and had.get("t") == "usual.skip_gap" and name not in had["accounts"]:
                had["accounts"] = had["accounts"] + [name]
        stmt_gaps.append({"kind": "statement", "acct": name, "from": g["from"], "to": g["to"], "before": g["before"],
                          "after": g["after"], "diff": g["diff"], "unavailable": g["id"] in gone})
    out["GAPS"] = out["GAPS"] + stmt_gaps
    by_key = {a["key"]: a for a in accs}
    acts_latest = max((r["effective_date"] for r in d["acts"]), default=None)
    bank_asof = {x["account"]: x.get("asof") for x in bank["assets"] + bank["debts"]}
    latest = {}
    for doc in d["accounts"]["documents"]:
        into = doc.get("into")
        acc = by_key.get((doc.get("covers") or [None])[0])
        if into == "holdings_latest.csv" and acc:
            v = acc.get("asof")
        elif into == "broker_activities.csv":
            v = acts_latest
        elif into == "foreign.json":
            v = fj.get("asof")
        elif acc and acc["key"] in thru:
            v = thru[acc["key"]]
        elif acc and acc.get("spendTag"):
            v = iso(newest(d["spending"], "note", acc["spendTag"]))
        elif into == "banks.json" and acc:
            v = bank_asof.get(acc.get("name"))
        else:
            v = None
        latest[doc["key"]] = v
    out["DOC_LATEST"] = latest
    # Where each document stops being expected (live.doc_end): "" when every account it covers is
    # closed, nothing more owed; a month when it has an `until`, owed up to it and not after. A
    # document that goes on is not in it. The page's filing grid, its overdue count and
    # "complete to" under the net worth read this: the page never works out for itself whether
    # an account is still in use, or a document still printed.
    in_use = {a.get("key"): a for a in accs}
    ended = {}
    for doc in d["accounts"].get("documents", []):
        end = live.doc_end(doc, in_use)
        if end is not None:
            ended[doc["key"]] = end
    out["DOC_ENDED"] = ended
    # Which months' statements never arrived, and how far one is due, for each document owed one
    # a month (owed.py): the answer the monthly import's first step gives, so the two cannot
    # differ (until 2026-12-30 the page went by the calendar alone).
    out["STMT_OWED"] = owed.for_page(d["accounts"].get("documents", []), accs, d["filings"].get("filed") or {},
                                     d["statements"], d["decisions"]["decisions"], datetime.date.fromisoformat(today))

    # --- the net-worth family, read off the register's axes (schema 4, FINANCE.md §8a).
    # Every total reads exactly one axis: net worth reads `side`, the by-purpose card reads
    # `role`, the reach table reads `reach` and nets a liability against the asset it names, and
    # dry powder is rules.json's symbols inside `grow`. Until 2026-09-10 net worth was five feed
    # words added up here, so a home had nowhere to go and a mortgage made net worth negative.
    fgn_cur = fj.get("currency")
    rate_f = (d["rates"].rate(fgn_cur, d["clock"]) or 0) if fgn_cur else 0
    fgn_cad = round(fj["total"] * rate_f)
    fgn_fund_rows = [a for a in fj["accounts"] if a["type"] in FUND_TYPES]
    fgn_funds = round(sum(a["value"] for a in fgn_fund_rows) * rate_f)
    # Every balance is signed from the user's side: what they have is positive, what they owe is
    # negative, a card paid past zero is positive (schema 10). Nothing is flipped on the way in.
    bank_bal = {x["account"]: x["balance"] for x in bank["assets"] + bank["debts"] if x.get("balance") is not None}
    fgn_inst = collections.defaultdict(float)
    for x in fj["accounts"]:
        fgn_inst[x["inst"]] += x["value"]

    all_rows = [r for rows in d["ledgers"].values() for r in rows]

    def cad_of(a):
        """One item in CAD, from its source. The register's own balance is a copy D14 verifies;
        only a `stated` item (a home) is read from the register. A loan is what was agreed less
        what the ledgers show coming back since (loans.py) — its balance is a copy D23 verifies."""
        src = a.get("src")
        if loans.is_loan(a): v, cur = loans.outstanding(a, all_rows)["owed"], (a.get("cur") or d["rates"].home)
        elif src == "holdings_latest.csv": v, cur = mv.get(a["id"], 0.0), d["rates"].home   # valued above
        elif src == "banks.json": v, cur = bank_bal.get(a["name"], 0.0), (a.get("cur") or d["rates"].home)
        elif src == "foreign.json": v, cur = fgn_inst.get(a["inst"], 0.0), fgn_cur
        else: v, cur = (a.get("balance") or 0.0), (a.get("cur") or d["rates"].home)
        # any currency at today's rate (money.py); one with no rate yet counts as nothing (D9)
        v = d["rates"].to_home(v, cur or d["rates"].home, d["clock"]) or 0.0
        # Signed from the user's side everywhere, so a liability's amount owed is -v.
        return -v if a.get("side") == "liability" else v

    # A card paid past zero owes nothing: the bank owes the user the difference, so it is counted
    # as spendable cash rather than as a debt below zero.
    def credit_as_cash(a):
        return dict(a, side="asset", role="buffer", reach="today", against=None, credit=True)
    items = []
    for a in accs:
        # closed: in no total. Its last balance stays in the register for the record; the money
        # went wherever the user moved it, and counting it here counted it twice (live.py)
        if live.is_closed(a):
            continue
        if a.get("src") in (None, "none") and a.get("balance") is None:
            continue
        # A bank balance left blank at setup is unknown, not $0: it is in no total until it is
        # typed or a statement brings it, and the Accounts page says Not set (2026-11-29).
        if a.get("src") == "banks.json" and a.get("name") not in bank_bal and not loans.is_loan(a):
            continue
        v = cad_of(a)
        items.append((credit_as_cash(a), -v) if a.get("side") == "liability" and v < 0 else (a, v))
    assets = [(a, v) for a, v in items if a.get("side") != "liability"]
    liabs = [(a, v) for a, v in items if a.get("side") == "liability"]
    by_key = {a["key"]: a for a in accs}

    # DESIGN.md §4: BOTH cuts have to add up to the same net worth. Round once per ROW of each
    # cut (a role total, a reach total), never per item -- twenty items rounded one by one drift
    # several dollars from the true sum -- and settle the one dollar the two cuts can disagree by
    # on the largest reach row. The foreign side is one figure on the page (FOREIGN.inHome = total ×
    # rate, rounded once) and in the history, so the abroad items share that figure between roles.
    ca = [(a, v) for a, v in assets if a.get("reach") != "abroad"]
    ab = [(a, v) for a, v in assets if a.get("reach") == "abroad"]
    def by(rows, axis, order):
        tot = collections.OrderedDict((k, 0.0) for k in order)
        for a, v in rows:
            tot[a.get(axis)] += v
        return tot
    role_ca = {k: round(v) for k, v in by(ca, "role", list(ROLES)).items()}
    reach_ca = {k: round(v) for k, v in by(ca, "reach", [r for r, _, _ in REACH_ROWS]).items()}
    if reach_ca:
        big = max(reach_ca, key=lambda k: reach_ca[k])
        reach_ca[big] += sum(role_ca.values()) - sum(reach_ca.values())
    role_ab = {k: round(v) for k, v in by(ab, "role", list(ROLES)).items() if v}
    if role_ab:
        if "grow" in role_ab:
            role_ab["grow"] = fgn_funds
        rest = [r for r in role_ab if r != "grow"]
        if rest:
            role_ab[rest[-1]] += fgn_cad - sum(role_ab.values())
        else:
            role_ab["grow"] = fgn_cad
    by_role = collections.OrderedDict((r, role_ca[r] + role_ab.get(r, 0)) for r in ROLES)
    by_reach = collections.OrderedDict((r, reach_ca[r]) for r, _, _ in REACH_ROWS)
    by_reach["abroad"] = sum(role_ab.values())
    reach_present = {a.get("reach") for a, _ in assets}

    # Debts: one rounding of the total, and the secured part rounded per reach row it is netted
    # into, so the reach table's "less what you owe" is exactly what is not already netted.
    R_debt = round(sum(v for _, v in liabs))
    sec_by_reach = collections.defaultdict(float)
    for a, v in liabs:
        on = by_key.get(a.get("against") or "")
        if on is not None and on.get("side") != "liability":
            sec_by_reach[on.get("reach")] += v
    secured = 0
    for r_, v in sec_by_reach.items():
        v = round(v)
        secured += v
        by_reach[r_] -= v                          # equity, not gross, on the reach table

    R_inv, R_earm, R_cash, R_other = role_ca["grow"], by_role["set-aside"], role_ca["buffer"], role_ca["none"]
    # Net worth is the exact sum rounded once (1.0.7: Accounts and net worth differed by a dollar,
    # each side rounding its own parts). The Canadian side is what is left of it after the
    # foreign figure; the dollar the rounded rows disagree by goes on the largest role and the
    # largest reach row, so both cuts still add to it.
    exact = sum(v for _, v in ca) - sum(v for _, v in liabs) + (fj["total"] * rate_f if fgn_cad else 0)
    net_worth = round(exact) - fgn_cad                # the home side; the page adds FOREIGN.inHome
    off = net_worth - (sum(role_ca.values()) - R_debt)
    if off:
        big = max(role_ca, key=lambda k: role_ca[k])
        role_ca[big] += off
        by_role[big] += off
        bigr = max((r for r in by_reach if r != "abroad"), key=lambda k: by_reach[k])
        by_reach[bigr] += off
        R_inv, R_earm, R_cash, R_other = role_ca["grow"], by_role["set-aside"], role_ca["buffer"], role_ca["none"]
    # The accounts a gain can be told for, and the rest of the portfolio at home: a typed balance,
    # a savings account (tracked.py). The dry-powder share is measured on the first alone, as the
    # Portfolio page measures it from the positions.
    measured = tracked.values(accs, mv)
    untracked = [(a, v) for a, v in ca if a.get("role") == "grow" and not tracked.is_tracked(a) and v]
    held_here = sum(measured.values())
    dry_syms = set()
    for b in d["rules"].get("buckets", []):
        if b.get("target"):
            dry_syms |= set(b.get("symbols", []))
    dry_cad = round(sum(v for k in dry for s_, v in sym[k].items() if s_ in dry_syms))
    tickers = {r["Symbol"] for r in d["hold"]
               if r.get("Symbol") and r.get("Security Type") != "CURRENCY"
               and r.get("Account Number") in port}

    out["NW_DEBT"] = R_debt
    # The line under "Less what you owe": the user's words if plan.json carries them, else the
    # debts by name. It used to read "MasterCard and Visa, both inside the grace period" for
    # everyone, mortgage holders included (2026-09-10, found by a test user with a mortgage).
    debts = [naming.account(a) for a, _ in liabs]
    # Without the user's words it is a key and the names, so the page says it in its language.
    out["DEBT_NOTE"] = plan.get("descriptions", {}).get("debt") or ({"t": "nw.debt_note", "debts": debts} if debts else {"t": "nw.debt_none"})
    if isinstance(out["DEBT_NOTE"], str) and tr_as(plan.get("descriptions"), {"debt": "s"}):
        out["DEBT_NOTE"] = {"s": out["DEBT_NOTE"], **tr_as(plan.get("descriptions"), {"debt": "s"})}
    fgn_label = fj.get("label") or "Foreign"

    # One line under each row. The user's own words if plan.json carries them (keyed by the
    # label), otherwise the accounts the row counts, built from the register.
    desc = plan.get("descriptions", {})
    generic_reach = {
        "Spendable today": "Investment and cash accounts with no age gate and no penalty",
        "Taxed to take out": "Registered retirement savings: withdrawable, but taxed as income that year",
        "Promised to a goal": "Earmarked for a purpose. Reachable, but spending it means giving up what it was for",
        "Lent out": "Money you lent. It comes back only as it is repaid, on the borrower's timetable",
        "In property": "What the property is worth less what is still owed on it. Reachable only by selling",
        "Held abroad": "Held abroad. Reachable, but through conversion and transfer limits, which take time",
    }
    # Money lent, one row per borrower in the loan's own currency (loans.py). `quiet` is how many
    # days nothing has come back, set only once it is past loans.STALE_DAYS and money is still owed.
    out["LOANS"] = []
    for a in accs:
        if not loans.is_loan(a):
            continue
        o = loans.outstanding(a, all_rows)
        ref = o["last"] or o["since"]
        days = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(ref)).days if ref else 0
        out["LOANS"].append({"name": a["name"], "cur": (a.get("cur") or d["rates"].home), "owed": o["owed"],
                             "agreed": (a.get("agreed") or {}).get("amount"), "since": o["since"],
                             "back": o["back"], "out": o["out"], "last": o["last"],
                             "quiet": days if days > loans.STALE_DAYS and o["owed"] > 0 else 0,
                             "note": a.get("note") or ""})
    def accounts_in(role, where):
        """The accounts a row counts, by name: "TFSA, RRSP at Wealthsimple; …", or "Sam $500" for a loan."""
        rows = [(a, v) for a, v in assets if a.get("role") == role
                and (where == "all" or (a.get("reach") == "abroad") == (where == "abroad"))]
        if role == "owed":
            return ", ".join(f"{a['name']} ${v:,.0f}" for a, v in sorted(rows, key=lambda x: -x[1]) if round(v))
        by = collections.OrderedDict()
        for a, _ in rows:
            by.setdefault(a["inst"], []).append(a.get("label") or a["name"])
        return "; ".join(", ".join(v) + " at " + k for k, v in by.items())
    def accounts_by_inst(role, where):
        """The same accounts as [institution, [names]] pairs, which the page words as nw.accounts_at."""
        by = collections.OrderedDict()
        for a, v in assets:
            if a.get("role") == role and (where == "all" or (a.get("reach") == "abroad") == (where == "abroad")):
                by.setdefault(a["inst"], []).append(a.get("label") or a["name"])
        return [[k, v] for k, v in by.items()]
    def part_value(role, where):
        return by_role[role] if where == "all" else (role_ca[role] if where == "home" else role_ab.get(role, 0))
    reach_lab = {r: (lab, c) for r, lab, c in REACH_ROWS}
    def part_by_reach(role, where, total):
        """The row split by reach, for the card that shows both cuts at once: rounded per piece,
        the dollar it can drift settled on the largest piece, so the pieces sum to the row."""
        t = collections.OrderedDict((r, 0.0) for r, _, _ in REACH_ROWS)
        if where != "abroad":
            for a, v in ca:
                if a.get("role") == role:
                    t[a.get("reach")] += v
        if where != "home":
            t["abroad"] += role_ab.get(role, 0)
        t = {r: round(v) for r, v in t.items() if round(v)}
        if t:
            big = max(t, key=lambda r: t[r])
            t[big] += total - sum(t.values())
        return [[reach_lab[r][0], v, reach_lab[r][1], r] for r, v in t.items() if v]
    def one_account(a, v):
        cur = (a.get("cur") or d["rates"].home)
        # a card paid past zero is listed as money with why (1.0.7: "a credit card counted as money")
        return {"n": naming.account(a), "i": "" if a.get("role") == "owed" else a.get("inst", ""),
                "v": round(v), "asof": a.get("asof") or "", "cur": cur if cur != d["rates"].home else "",
                **({"nt": "nw.credit_note"} if a.get("credit") else {})}
    def part_accounts(role, where, total):
        """The accounts behind a row, largest first. Rounded per account, the dollar that can
        drift settled on the largest, so the list sums to the row it opens under."""
        rows = [one_account(a, v) for a, v in assets if a.get("role") == role and round(v)
                and (where == "all" or (a.get("reach") == "abroad") == (where == "abroad"))]
        rows.sort(key=lambda x: -x["v"])
        if rows:
            rows[0]["v"] += total - sum(x["v"] for x in rows)
        return rows
    out["DEBT_ACCTS"] = sorted((one_account(a, v) for a, v in liabs if round(v)), key=lambda x: -x["v"])
    if out["DEBT_ACCTS"]:
        out["DEBT_ACCTS"][0]["v"] += R_debt - sum(x["v"] for x in out["DEBT_ACCTS"])
    out["NWPARTS"] = []
    for role, where, lab, c, q in PART_ROWS:
        names = accounts_in(role, where)
        if not names:
            continue
        lab = lab.replace("{abroad}", fgn_label)
        own = desc.get("nwparts", {}).get(lab)
        out["NWPARTS"].append({"k": lab, "t": PART_KEY[(role, where)], "qt": PART_KEY[(role, where)] + ".def",
                               "role": role, "v": part_value(role, where), "c": c, "q": q,
                               "d": own or names, **(tr_as(desc.get("nwparts"), {lab: "d"}) if own else {}),
                               **({} if own or role == "owed" else {"dg": accounts_by_inst(role, where)}),
                               "by": part_by_reach(role, where, part_value(role, where)),
                               "accts": part_accounts(role, where, part_value(role, where))})
    out["REACH"] = [{"k": lab, "t": "reach." + r, "r": r, "v": by_reach[r], "c": c,
                     **({"d": desc["reach"][lab], **tr_as(desc["reach"], {lab: "d"})}
                        if lab in desc.get("reach", {}) else {"d": generic_reach[lab], "dt": "reach." + r + ".desc"})}
                    for r, lab, c in REACH_ROWS if r in reach_present]
    # A usual month, as of every month the page can be turned to (usual.py). It was the page's
    # own arithmetic until 1.0.5; computed here, a checker or a second front end reads the same
    # number the page shows.
    out["USUAL"] = usual.measured(out["SPENDING"], out["STMT_END"], out["MONTH_SKIP"], today,
                                  [c["k"] for c in out["CATS"] if c.get("noFire")])
    # The numbers that are the user's to choose, each with its value now (settings.py).
    out["SETTINGS"] = settings.rows({"plan.json": plan, "funds.json": d["funds"], "profile.json": prof})
    # What each card statement charged in interest (1.0.1): a fact the import keeps, one row per
    # statement, from the Interest total the statement prints. Never read off a merchant name.
    names = {a["key"]: naming.account(a) for a in accs}
    out["CARD_INTEREST"] = sorted(({"d": r["date"], "k": r["account"], "n": names.get(r["account"], r["account"]),
                                    "v": round(float(r["interest"]), 2)}
                                   for r in d["card_interest"] if r["account"] in names), key=lambda x: (x["d"], x["k"]))
    got_parts = sum(r["v"] for r in out["NWPARTS"]) - R_debt
    got_reach = sum(r["v"] for r in out["REACH"]) - (R_debt - secured)
    if not (got_parts == got_reach == net_worth + fgn_cad):
        raise SystemExit(f"net worth by purpose sums to {got_parts:,}, by reach to {got_reach:,}, "
                         f"but net worth is {net_worth + fgn_cad:,} — the two cuts must agree (DESIGN.md §4)")
    # incomeYtd was a hand-typed number the old "patch the numbers" mode never touched: the net
    # investment income of the current year, which WSINC already holds month by month.
    out["BOOKV"] = {"mv": R_inv - round(sum(v for _, v in untracked)) + fgn_funds,
                    # the portfolio accounts with no cost on file: the page names them
                    "without": [naming.account(a) for a, _ in untracked],
                    "bv": round(sum(bv[k] for k in port)
                                + sum((a["value"] - a.get("gain", 0)) for a in fgn_fund_rows) * rate_f),
                    "incomeYtd": round(sum(r["div"] + r["int"] + r["lend"] + r["tax"]
                                           for r in out["WSINC"] if r["ym"].startswith(today[:4])))}

    hold_asof = max((a.get("asof") or "" for a in accs if a.get("src") == "holdings_latest.csv"), default=None) or None
    # the account pay lands in, among those still in use: a closed one reports nothing further,
    # and its last date would say the bank side is stale for good (live.py)
    pay = next((a for a in live.open_accounts(accs) if "Income" in (a.get("feeds") or "")), None)
    out["INVEST"] = {
        "netWorth": net_worth,
        # both sides, to the cent: what one account more or less changes is said from it
        "netExact": round(exact, 2),
        "assets": R_inv + R_earm + R_cash,
        "debts": R_debt,
        # Nothing invested yet is 0%, not a crash.
        "dryPct": round(dry_cad / held_here * 1000) / 10 if held_here else 0,
        "dryCad": dry_cad,
        "tracked": measured,
        "investable": R_inv, "earmarked": R_earm, "other": R_other,
        # Liabilities that sit on an asset are netted on the reach table, not listed under it.
        "debtsSecured": secured,
        "holdings": len(tickers) + len(fgn_fund_rows),
        "asof": hold_asof,
        "ratesAsof": money.rates_day(d["rates"], d["held"], d["clock"]),
        "banksAsof": (pay or {}).get("asof"),
        "cashflow": cashflow_rows(d, accs, half, out["WSINC"]),
        "portfolio": R_inv + fgn_funds, "foreignFunds": fgn_funds,
        # Who pays money back (a friend, a family member): the register's document that carries
        # `counterparty` (schema 9), never a name in the page code.
        "counterparty": next(({"name": doc["counterparty"]} for doc in d["accounts"].get("documents", [])
                              if doc.get("counterparty")), None),
    }
    # The FIRE figures at the plan's own values (fire.py): the page shows them, dashboards/figures.md
    # is written from them, and check_render's R8 holds the page's own sums to them.
    out["FIRE"] = fire.figures(out["INVEST"]["portfolio"], plan.get("planBase"), today, out["COAST_R"],
                               prof.get("born"), out["LIFE_TO"])
    # The savings rate and the years it takes at that rate (savings.py): what work delivered
    # against what was spent, on the same months the usual month is made of.
    set_aside = [(f.get("name") or f.get("to"), f.get("amount") or 0) for f in d["funds"]["plan"].get("flows") or []
                 if f.get("kind") == "saving" and not f.get("starts") and (f.get("to") or "broker") != "broker"]
    out["SAVINGS"] = savings.measured(out["INVEST"]["cashflow"], out["SPENDING"], out["STMT_END"], out["MONTH_SKIP"],
                                      today, out["INVEST"]["portfolio"], plan.get("planBase"), out["WSDEP"],
                                      flow_totals(d["funds"]["plan"])["invest"], set_aside, growth)
    out["FOREIGN"] = {"asof": fj["asof"], "currency": fgn_cur,
                      # the total in the home currency, rounded once: what net worth adds (the
                      # header, the history and FINANCE.md all take this one figure)
                      "label": fgn_label, "total": round(fj["total"], 2), "inHome": fgn_cad,
                      # A fund row shows its code beside the name, the way the broker app does.
                      "rows": [dict([("inst", a["inst"]),
                                     ("n", (a.get("label") or a["name"]) + (" · " + a["code"] if a.get("code") else "")),
                                     ("v", round(a["value"], 2))]
                                    + ([("cash", 1)] if a["type"] not in FUND_TYPES else []))
                               for a in fj["accounts"]]}

    # --- what each update left behind: the record, and the queue of things to confirm.
    # Home says what the newest update changed from the record; each open question is drawn beside
    # what it is about, and the header counts them (asks.py).
    out["IMPORTS"] = sorted(
        [{"date": r["date"], "files": r.get("files", []), "changed": r.get("changed", []),
          "noticed": r.get("noticed", []), "judged": r.get("judged", []), "asked": r.get("asked", []),
          # the same sentences as keys and values, by position (records since 2026-11-25); the page
          # says a sentence by its key when it has one, else in the English the record stored
          **{k: r[k] for k in ("judgedT", "filesT") if r.get(k)}}
         for r in d["imports"]["imports"]], key=lambda r: r["date"], reverse=True)
    out["DECISIONS"] = asks.placed(d["decisions"]["decisions"], d["spending"], accs)

    # --- the investment dashboard's own constants
    positions, tick = [], collections.OrderedDict()
    for r in d["hold"]:
        n = r.get("Account Number")
        if not n or not r.get("Symbol"):
            continue
        cur = r.get("Market Value Currency") or d["rates"].home
        p = {"account": label_of(n), "sym": r["Symbol"], "name": r.get("Name"),
             "qty": float(r["Quantity"]),
             "mv": round(d["home"](r["Market Value"], r.get("Market Value Currency")), 2),
             "bv": round(float(r.get("Book Value (CAD)") or 0), 2)}
        if cur != d["rates"].home: p["cur"] = cur
        if r.get("Security Type") == "CURRENCY": p["cash"] = 1
        p["class"] = asset_class(r["Symbol"], r.get("Security Type"), d["rules"].get("assetClass", {}))
        p["kind"] = (by_id.get(n) or {}).get("kind")      # the account's kind: where rules.json placement says it belongs
        p["_id"] = n
        positions.append(p)
        if not p.get("cash"):
            t = tick.setdefault(p["sym"], {"sym": p["sym"], "name": p["name"], "mv": 0.0, "bv": 0.0, "accounts": []})
            t["mv"] = round(t["mv"] + p["mv"], 2); t["bv"] = round(t["bv"] + p["bv"], 2)
            if p["account"] not in t["accounts"]:
                t["accounts"].append(p["account"])
    ticks = sorted(tick.values(), key=lambda t: -t["mv"])
    for t in ticks:
        t["pl"] = round(t["mv"] - t["bv"], 2)
    out["DATA"] = {"asof": hold_asof, "today": today, "broker": broker,
                   "positions": positions, "tickers": ticks}
    out["RET_HIST"] = return_history(d, positions, [dict(a, _rate=rate_f) for a in fgn_fund_rows], by_id)
    # The drawdown at the ages the page starts from (drawdown.py): how long the money lasts, what
    # care would need, how many starting years on record it survives. R8 holds the page to it.
    out["DRAWDOWN"] = drawdown.figures(out["INVEST"]["portfolio"], plan.get("planBase"), flow_totals(d["funds"]["plan"])["invest"],
                                       out["COAST_R"], out["LTC_TIERS"], out["HOME_CARE"], out["PENSIONS"],
                                       (out["RET_HIST"] or {}).get("years"), prof.get("born"), out["LIFE_TO"], today,
                                       (out["SAVINGS"].get("years") or [None, None])[1])
    for p in positions:
        del p["_id"]
    # The home currency and the rates the page converts with (money.py):
    # one point a currency, the rate of the page's day, for every currency it holds. The
    # page's toHome() reads these and nothing else; a currency with no rate is not in the table
    # and counts as nothing there too (D9 says so).
    out["HOME"] = d["rates"].home
    out["RATES"] = {c: [[p[1], p[0], p[2]]] for c in sorted(set(d["held"]) | ({fgn_cur} if fgn_cur else set()))
                    if c != d["rates"].home and (p := d["rates"].at(c, d["clock"]))}
    out["HIST"] = [{"date": h["date"], "measured": h.get("measured"), "same": tracked.comparable(h, measured), "dry": h["dry"], "dryPct": h["dryPct"],
                    "tickers": h["tickers"], "fgn": h.get("foreign")} for h in d["hist"]["snapshots"]]
    out["FGN"] = {"asof": max((a.get("asof") or "" for a in fgn_fund_rows), default=fj["asof"]) or fj["asof"],
                  "currency": fgn_cur, "label": fgn_label,
                  "cash": fj.get("summary", {}).get("cash", 0),
                  "funds": [{"sym": a.get("code") or a["name"], "name": a.get("label") or a["name"],
                             "inst": a.get("inst", ""), "amount": a["value"], "gain": a.get("gain", 0),
                             "class": CLASS_OF_FUND.get(a["type"])}
                            for a in fgn_fund_rows]}
    return out


def page_strings(root):
    """Every sentence the page shows, in every language (templates/dashboards/strings.json, one
    row per key: {"en": ..., "zh": ..., "fr": ...}). Which language the page opens in is not
    built in (DESIGN.md §5b″): the app gives every address its choice as ?lang=, and a page opened
    as a file asks the browser. So the page is what templates/ and findata/ build, whatever the
    language menu says (1.6.0 baked the menu's choice in as LANG_DEFAULT, and switching left the
    page stale under T1, 2026-12-07)."""
    sp = layout.template("dashboards", "strings.json")
    try:
        return json.load(open(sp, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# Which file each constant lives in. Everything not listed is the main dashboard's.
# Since 2026-09-10 the investing pages live in the main dashboard, so every constant is the main
# page's. The "inv" path below is kept for a workspace whose template still has a second file.
INV_ONLY = set()
BOTH = {"PROFILE", "RULES", "IMPORT_DAY"}


def wanted(out, which):
    if which == "inv":
        return {k: v for k, v in out.items() if k in INV_ONLY or k in BOTH}
    return {k: v for k, v in out.items() if k not in INV_ONLY}


# ---------------------------------------------------------------- splicing
# How the page declares a constant this script writes: `let`, so the page can take the same values
# again from the app after a change without being loaded again (GET /api/data, 2026-12-16; `const`
# until then, still read from a page an older version built). Every reader of a built page reads a
# constant through span() or baked(), never with a pattern of its own.
DECL = r'^(?:let|const) '


def span(src, name):
    """Byte range of the literal after `let NAME = `, string- and escape-aware."""
    m = re.search(DECL + name + r'\s*=\s*', src, re.M)
    if not m:
        raise KeyError(name)
    i = m.end()
    if src[i] not in "[{":
        j = src.index(";", i)
        return i, j
    depth, instr, esc, q = 0, False, False, ""
    for j in range(i, len(src)):
        c = src[j]
        if instr:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == q: instr = False
            continue
        if c in "\"'": instr, q = True, c
        elif c in "[{": depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0:
                return i, j + 1
    raise ValueError(name)


def baked(src, name):
    """The value of one constant as a built page carries it; KeyError when the page has none."""
    a, b = span(src, name)
    return json.loads(src[a:b])


def apply_one(src, name, want):
    """Replace the literal after `let NAME =` with `want` as JSON. Returns (src, message|None).
    A current literal that is not JSON (a JavaScript object with bare keys, or comments inside)
    counts as different: the first rebuild after the shape change rewrites it."""
    a, b = span(src, name)
    cur = src[a:b]
    try:
        if same(json.loads(cur), want):
            return src, None
        n_old = len(json.loads(cur)) if isinstance(want, (list, dict)) else 1
    except (ValueError, TypeError):
        n_old = None
    n_new = len(want) if isinstance(want, (list, dict)) else 1
    note = f"{name}: replaced" + (f" ({n_old} → {n_new})" if n_old is not None and n_old != n_new else "")
    return src[:a] + json.dumps(want, ensure_ascii=False) + src[b:], note


def built_for(page):
    """The day a built page was built for, as ISO text: its TODAY, found the way a build finds it
    to write it (`span`), so the reader and the writer cannot drift apart. None when the file
    cannot be read or carries no day (a template, where every constant is emptied). The local app
    asks this before serving a page (server.py `fresh`): it used to look for the day itself, in
    the page's first 200,000 characters, and from 1.2.0 to 1.3.0 never found it (2026-12-04)."""
    try:
        with open(page, encoding="utf-8") as fh:
            src = fh.read()
        a, b = span(src, "TODAY")
        day = json.loads(src[a:b])
        return datetime.date.fromisoformat(day).isoformat()
    except (OSError, KeyError, ValueError, TypeError):
        return None


def finish(which, src, main_fn):
    """The non-constant touches a build makes. Today: the investment page's link back to the main
    dashboard names that file — a user's copy may still be called ly_finance_dashboard.html while
    the template says finance_dashboard.html. check_data's T1 applies this too, so a built page is
    still exactly template + findata + finish()."""
    if which == "inv":
        src = re.sub(r'(<a class="back" href=")[^"]*(" id="back">)', lambda m: m.group(1) + main_fn + m.group(2), src, count=1)
    return src


def empty_like(v):
    if isinstance(v, bool): return False
    if isinstance(v, dict): return {}
    if isinstance(v, list): return []
    if isinstance(v, (int, float)): return 0
    if isinstance(v, str): return ""
    return None


def emptied(src, names):
    """The template form: every owned constant emptied, and any comment on the same line as a
    scalar removed — a comment beside the imputed-rent scalar was one user's reasoning about their rent."""
    for name in names:
        try:
            a, b = span(src, name)
        except KeyError:
            continue
        src = src[:a] + json.dumps(empty_like(names[name])) + src[b:]
        m = re.search(DECL + name + r'\s*=\s*[^;\n]*;([ \t]*//[^\n]*)', src, re.M)
        if m:
            src = src[:m.start(1)] + src[m.end(1):]
    return src


FIGURES = "figures.md"   # dashboards/figures.md: today's figures, beside the page they come from

# key, label, where it comes from. The keys are stable (D15 and the selftest read them); the
# labels and sources are what a person reading the file is told.
FIGURE_ROWS = (
    ("plan_base", "Planning spend", "`plan.json` `planBase`, set by the user in Settings"),
    ("fire_target", "FIRE target", "planning spend × 12 × 25 (FINANCE.md §1)"),
    ("net_worth", "Net worth", "`INVEST.netWorth` + `FOREIGN.inHome`, all currencies"),
    ("portfolio", "Portfolio", "`INVEST.portfolio` — the number FIRE is measured on"),
    ("progress", "Progress", "portfolio ÷ target"),
    ("gap", "Gap", "target − portfolio"),
    ("invest_monthly", "Monthly contribution", "`funds.json` flows: `saving` to the broker"),
    ("everyday", "Everyday", "`funds.json` flows: `everyday`"),
    ("dry_powder", "Dry powder", "`INVEST.dryPct`"),
)
FIGURE_SHARES = {"progress", "dry_powder"}   # the two written as a share; the rest are amounts


def figure_values(out):
    """{key: the value as figures.md writes it}. A number the user never gave is Not set, and so is
    everything that is a share of a missing planning figure (flows.unset)."""
    inv, pb = out["INVEST"], out["PLAN_BASE_DEFAULT"]
    plan, F = out["FUNDS"]["plan"], out["FIRE"]
    tot, miss = flow_totals(plan), flow_unset(plan)
    val = {"net_worth": f"${inv['netWorth'] + out['FOREIGN']['inHome']:,}", "portfolio": f"${inv['portfolio']:,}",
           "invest_monthly": f"${tot['invest']:,}", "everyday": f"${tot['everyday']:,}",
           "dry_powder": f"{inv['dryPct']}%"}
    if pb is None:
        val.update(plan_base=NOT_SET, fire_target=NOT_SET, progress=NOT_SET, gap=NOT_SET)
    else:
        val.update(plan_base=f"${pb:,} /mo", fire_target=f"${F['target']:,}",
                   progress=f"{F['pct']}%", gap=f"${F['gap']:,}")
    if "invest" in miss:
        val["invest_monthly"] = NOT_SET
    if "everyday" in miss:
        val["everyday"] = NOT_SET
    return val


def figures_text(out):
    """dashboards/figures.md, whole. Today's figures in one short file, so a question about one of
    them is answered without reading FINANCE.md, which says how each is worked out and states none
    of them (D15). Derived like the page: overwritten whole, and T1 holds it to findata/
    (2026-12-15; until then the table sat inside FINANCE.md, with a checker and a sync seam of its own)."""
    val = figure_values(out)
    rows = "".join(f"| {k} | {label} | {val[k]} | {src} |\n" for k, label, src in FIGURE_ROWS)
    return ("# Today's figures\n\n"
            "> Built by `rebuild.py` from `findata/`, with the dashboard. Never edit it: the next\n"
            "> rebuild overwrites it, and T1 says when it is not what the data builds. How each figure\n"
            "> is worked out is in `FINANCE.md`.\n\n"
            "| key | Figure | Value | Source |\n|---|---|---|---|\n" + rows)


def run(root, write=False, template=None, say=None):
    """Derive every constant and fill the page (verbs.py). Returns rc, lines, `constants` (how
    many), `changes` (how many constants or page-code differences the build found), `written`
    (the pages written) and `skipped` (the warnings)."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    res = {"constants": 0, "changes": 0, "written": [], "skipped": []}
    out = derive(load(root))
    res["constants"] = len(out)

    files = []
    tdir = layout.template("dashboards")
    for n in MAIN_NAMES:
        if os.path.exists(os.path.join(root, "dashboards", n)):
            files.append(("main", n)); break
    else:
        # No main dashboard yet (a fresh sync, the demo build): it is created from the template.
        if os.path.exists(os.path.join(tdir, "finance_dashboard.html")):
            files.append(("main", "finance_dashboard.html"))
    if os.path.exists(os.path.join(tdir, INV_NAME)):
        files.append(("inv", INV_NAME))
    elif os.path.exists(os.path.join(root, "dashboards", INV_NAME)):
        # A built page whose template is gone (the investment dashboard, merged into the main page
        # on 2026-09-10). dashboards/ is a build product, and this is the one script that writes
        # it, so it is also the one that removes what no longer builds.
        if write:
            os.remove(os.path.join(root, "dashboards", INV_NAME))
            emit(f"  − dashboards/{INV_NAME}: removed, its pages are in the main dashboard now")
        else:
            emit(f"  · dashboards/{INV_NAME} has no template any more; --write removes it")
    if not files:
        raise SystemExit("no dashboard found under dashboards/ and no template under templates/dashboards/")
    os.makedirs(os.path.join(root, "dashboards"), exist_ok=True)

    emit(f"=== rebuild — {len(out)} constants derived from findata/ ===")
    total_changes = 0
    for which, fn in files:
        path = os.path.join(root, "dashboards", fn)
        src = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        want = wanted(out, which)
        # The template is the source when the workspace has one: dashboards/ is then a build
        # product of templates/dashboards/ + findata/, and editing page code means editing the
        # template. The messages below still describe the change against the current page.
        tname = "finance_dashboard.html" if which == "main" else fn
        tpath = layout.template("dashboards", tname)
        tsrc = open(tpath, encoding="utf-8").read() if os.path.exists(tpath) else None
        changes, insync, skipped = [], [], []
        for name, val in want.items():
            # The template is filled on its own: a constant the template carries and the built
            # page does not yet (BROKER, the first time) must still reach the build. The first
            # version skipped the template whenever the page raised, so a new constant rendered
            # as its empty form on every page that used it (2026-09-09).
            if tsrc is not None:
                try:
                    tsrc, _ = apply_one(tsrc, name, val)
                except KeyError:
                    skipped.append(f"{name}: no `let {name} =` in templates/dashboards/{tname}")
            try:
                src2, msg = apply_one(src, name, val)
            except KeyError:
                if tsrc is None:
                    # Not silent: a constant this script believes it maintains, that the page does
                    # not expose under that exact name, is a sync doing nothing at all.
                    skipped.append(f"{name}: no `let {name} =` in {fn}")
                else:
                    changes.append(f"{name}: new on this page")
                continue
            if msg:
                changes.append(msg); src = src2
            else:
                insync.append(name)
        if tsrc is not None:
            # Page code changed in the template, or a constant the page did not carry: the
            # built file follows the template even when every constant already agreed.
            if tsrc != src and not changes:
                changes.append("page code follows templates/dashboards/" + tname)
            src = tsrc
        if src:
            src = finish(which, src, next((n for w, n in files if w == "main"), "finance_dashboard.html"))
        if which == "main" and src:
            # A field nobody reads and nobody maintains is not harmless: INVEST once carried a
            # FIRE target for a month after the target moved, invisible on the page and ready to
            # be believed by the next rebuild.
            ia, ib = span(src, "INVEST")
            orphan = [k for k in json.loads(src[ia:ib]) if k not in want["INVEST"] and f"INVEST.{k}" not in src]
            if orphan:
                skipped.append("INVEST has fields nobody reads and rebuild does not maintain: " + ", ".join(orphan))
        emit(f"\n  {fn}" + ("  (from templates/dashboards/" + tname + ")" if tsrc is not None else ""))
        if insync:
            emit(f"    ✓ in sync ({len(insync)}): " + ", ".join(sorted(insync)))
        for m in changes: emit(f"    → {m}")
        for m in skipped: emit(f"    ⚠ {m}")
        total_changes += len(changes)
        res["skipped"] += skipped
        if template:
            os.makedirs(template, exist_ok=True)
            tname = "finance_dashboard.html" if which == "main" else fn
            open(os.path.join(template, tname), "w", encoding="utf-8").write(emptied(src, want))
            emit(f"    template → {os.path.join(template, tname)}")
        elif write and changes:
            open(path, "w", encoding="utf-8").write(src)
            emit(f"    written. Run the checkers.")
            res["written"].append(os.path.join("dashboards", fn))
    if not template:
        fig_path, fig = os.path.join(root, "dashboards", FIGURES), figures_text(out)
        old = open(fig_path, encoding="utf-8").read() if os.path.exists(fig_path) else None
        emit(f"\n  {FIGURES}")
        if old == fig:
            emit("    ✓ in sync")
        else:
            emit("    → " + ("written" if old is None else "replaced"))
            total_changes += 1
            if write:
                os.makedirs(os.path.dirname(fig_path), exist_ok=True)
                open(fig_path, "w", encoding="utf-8").write(fig)
                res["written"].append(os.path.join("dashboards", FIGURES))
    if not write and not template and total_changes:
        emit(f"\n  {total_changes} change(s) NOT written. Re-run with --write to apply.")
    elif not total_changes and not template:
        emit("\n  nothing to do.")
    res["changes"] = total_changes
    return verbs.result(res, 0, lines)


def main(argv):
    root = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else os.getcwd()
    write = "--write" in argv
    template = argv[argv.index("--template") + 1] if "--template" in argv else None
    return run(root, write=write, template=template, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv))
