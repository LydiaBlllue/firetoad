#!/usr/bin/env python3
"""Check findata/ for the mistakes that make the numbers wrong.

The UI linter protects how things look. This one protects whether they are true,
which matters more: a miscategorised $111 charge moved the FIRE target by $33,000.
Every check here comes from something that actually went wrong.

Usage:  python3 check_data.py [workspace-root]
Exit:   0 clean or notes only, 1 if any ERROR
"""
import csv, json, os, re, sys, collections, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "update-dashboard", "scripts"))
from flows import totals as flow_totals, KINDS as FLOW_KINDS, unset as flow_unset   # the plan's sums, read once, there
import layout                                                   # where each findata file lives
import loans                                                    # what a borrower still owes, read once, there
import settings                                                 # the numbers that are the user's to choose, one table
import languages                                                # the languages a label may carry beside it
import debts                                                    # when a debt has to be paid: now, or over time
import statements as stmts                                      # one row per statement, and the gaps between them
import live                                                     # whether an account is still in use, one place
import pay                                                      # how often pay comes and what a pay stub says (D34)
import money                                                    # the home currency and the table of exchange rates

from categories import CATEGORIES as _CATS, bank_charge                      # the categories, defined once
CATEGORIES = set(_CATS)
# SOURCES and LEDGERS are read from findata/accounts.json, not written out here. A table
# copied into a script drifts exactly like one copied into a document: accounts.json
# gained spendTag / stmtTag / ledger on 2026-09-08 so there is one place to change.
def _registry(root):
    with open(layout.path(root, "accounts.json"), encoding="utf-8") as fh:
        accs = json.load(fh)["accounts"]
    src = {a["spendTag"] for a in accs if a.get("spendTag")}
    led = [(a["ledger"], " ".join(x for x in (a["inst"], a["name"], a.get("id")) if x and x != "\u2014"))
           for a in accs if a.get("ledger")]
    return src, sorted(led)
NOISE      = {"SP","SQ","WL","TST","PADDLE.NET","LS"}


# ===== categories =====
# The five questions these checks answer. Added 2026-09-08 after the maintainer pointed out that the
# script had stopped being a linter: a broken balance chain and a stale README link were coming
# out through the same channel, with the same mark, at the same severity. The category rides on
# each FINDING rather than on the rule, because one rule legitimately produces more than one kind
# of problem -- D14 reports both "this registry contradicts itself" (rules) and "the page is
# stale" (build), and calling those the same thing is what the split is meant to stop.
CATS = [("reconcile", "does the money add up on its own terms"),
        ("rules",     "is a rule in FINANCE.md being broken"),
        ("build",     "is the artefact current with findata/"),
        ("hygiene",   "is the data itself clean"),
        ("conform",   "does it still follow DESIGN.md")]
CAT_ORDER = [c[0] for c in CATS]


def render(title, F, verbose=False):
    """Group by category, most consequential first. Money that does not add up outranks a
    documentation link that has rotted, and the output has to say so without being read closely."""
    print(f"\n=== {title} ===")
    bad = 0
    if not F:
        print("  \u2713 nothing to check here")
        return 0
    for cat in CAT_ORDER:
        rows = [f for f in F if f[3] == cat]
        if not rows:
            continue
        errs = [r for r in rows if r[0] == "ERROR"]
        warns = [r for r in rows if r[0] == "WARN"]
        bad += len(errs)
        mark = "\u2717" if errs else ("\u26a0" if warns else "\u2713")
        tally = (f"{len(errs)} problem" + ("s" if len(errs) != 1 else "")) if errs \
                else (f"{len(warns)} to look at" if warns else f"{len(rows)} checks")
        print(f"  {cat:<10} {mark} {tally}")
        for sev, rule, msg, _ in errs + warns:
            m2 = "\u2717" if sev == "ERROR" else "\u26a0"
            print(f"     {m2} [{rule}] {msg}")
        if verbose:
            for _, rule, msg, _c in [r for r in rows if r[0] == "NOTE"]:
                print(f"     \u00b7 [{rule}] {msg}")
    return bad

def foreign_counted(root):
    """foreign.json as the totals read it: without what closed accounts held (live.py). The file
    keeps those rows, as the register keeps a closed account's last balance; no total does."""
    fp, ap = layout.path(root, "foreign.json"), layout.path(root, "accounts.json")
    fj = json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else {}
    try:
        accts = json.load(open(ap, encoding="utf-8")).get("accounts", [])
    except (OSError, ValueError, AttributeError):
        accts = []
    return live.foreign_in_use(fj, accts)


def foreign_in_home(root):
    """The money abroad in the home currency, from findata/ itself: foreign.json's total, less
    what closed accounts held, at rates.json's rate of the page's day, rounded once -- what the
    page's FOREIGN.inHome must be and what net worth adds. A currency with no rate adds nothing
    (D9 says so)."""
    fj = foreign_counted(root)
    if not fj.get("total") or not fj.get("currency"):
        return 0
    r = money.load(root).rate(fj["currency"], clock(root)[0].isoformat())
    return round(fj["total"] * r) if r else 0


def const_field(src, const, field):
    """One field out of `const NAME = {...}` on a single line, matched by NAME rather than by the
    order the fields happen to be written in. Positional regexes broke the moment FOREIGN gained
    currency / symbol / label (2026-09-09), which is the sort of edit a checker should survive."""
    blk = re.search(r"const " + const + r" = \{[^\n]*", src)
    if not blk:
        return None
    # The key may be bare (`asof:`) in a hand-written literal or quoted (`"asof":`) once
    # rebuild.py writes the constant as JSON; both are the same field.
    m = re.search(r'"?\b' + field + r'"?\s*:\s*"?([\d.\-]+)"?', blk.group(0))
    return m.group(1) if m else None


def brand(note):
    t = re.sub(r'\s*\[[^\]]+\]\s*$', '', note).replace("*"," ").replace(","," ").upper().split()
    return t[1] if len(t) > 1 and t[0].rstrip("-") in NOISE else (t[0] if t else note.upper())

def merchant_key(note):
    """Finer than brand(): keeps the service apart, drops the order ids and city."""
    n = re.sub(r'\s*\[[^\]]+\]\s*$', '', note)
    n = re.sub(r'\s*\([^)]*\)', '', n)
    n = re.sub(r'\*[A-Z0-9]{5,}', '', n)
    n = re.sub(r'\b\d{3}-\d{3}-\d{4}\b|\*+\d+|#\d+', '', n)
    n = re.sub(r'\s+(ON|QC|BC|CA|NY|WA)\b.*$', '', n)
    return re.sub(r'\s{2,}', ' ', n).strip(' ,-').upper()

# A refund on a card is filed as a negative spending row, and it has to point at what it gives
# back: an earlier purchase at the same merchant on the same card. A fee or interest credit has
# no merchant — it gives back a charge the card made itself, so it points at any of those.
BANK_CHARGE = re.compile(r"\b(FEE|INTEREST)\b")

def card_of(note):
    m = re.search(r'\[([A-Z0-9]+)/\d{8}\]\s*$', note)
    return m.group(1) if m else None

def refund_pool(rows, card, note, when):
    """The rows a refund on `card` dated `when` can give back: the same merchant's (or, for a
    fee or interest credit, every bank charge's) rows on that card up to that date, earlier
    refunds included, so their sum is what is still unrefunded. Empty means it points at nothing."""
    key = merchant_key(note)
    same = (lambda k: bool(BANK_CHARGE.search(k))) if BANK_CHARGE.search(key) else (lambda k: k == key)
    return [r for r in rows if card_of(r["note"]) == card and r["date"] <= when and same(merchant_key(r["note"]))]

def load(root, name):
    p = layout.path(root, name)
    return p if os.path.exists(p) else None

from clock import clock  # noqa: E402  the date age is measured from, shared with rebuild.py

# The ledger types the import also writes to spending.csv (update.py SPENT).
SPENDING_TYPES = ("Debit purchase", "Bill", "Payment", "Rent", "Cash", "Fee", "Interest")


def check(root):
    # Each rule has a home category; a call may override it, because several rules produce more
    # than one kind of finding. D14 is the clearest case: "this document covers an account that
    # does not exist" is a rules problem, "ACCT no longer matches accounts.json" is a build one.
    HOME = {"D1":"reconcile", "D7":"reconcile", "D8":"reconcile",
            "D3":"rules", "D6":"rules", "D10":"rules", "D13":"rules", "D14":"rules",
            "D11":"build", "D12":"build", "D17":"build", "T1":"build", "T2":"hygiene", "D15":"build", "D16":"conform",
            "D2":"hygiene", "D4":"hygiene", "D9":"hygiene", "D18":"hygiene",
            "D19":"rules", "D20":"hygiene", "D21":"rules", "D22":"hygiene", "D23":"reconcile", "D24":"rules", "D29":"rules", "D30":"reconcile", "D31":"rules", "D32":"reconcile", "D33":"rules", "D34":"reconcile", "D35":"rules", "D25":"hygiene", "D26":"rules", "D27":"hygiene", "D28":"hygiene"}
    F = []          # (severity, rule, message, category)
    def err(r, m, cat=None):  F.append(("ERROR", r, m, cat or HOME.get(r, "rules")))
    def warn(r, m, cat=None): F.append(("WARN",  r, m, cat or HOME.get(r, "rules")))
    def note(r, m, cat=None): F.append(("NOTE",  r, m, cat or HOME.get(r, "rules")))
    today = datetime.date.today()
    now, now_is = clock(root)            # what D9 and D20 count age from
    SOURCES, LEDGERS = _registry(root)

    # -- D1 every ledger's balance column must actually chain -----------------
    # A chain may jump in one place only: between two statements statements.csv records a gap
    # between (FINANCE.md §4a) — the rows of the missing stretch were never had.
    STMTS = stmts.load(root)
    GAP_BREAKS = stmts.breaks(STMTS)
    closing = {}
    for fn, label in LEDGERS:
        p = load(root, fn)
        if not p:
            warn("D1", f"{fn} is missing"); continue
        rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
        prev, breaks, prev_tag, jumps = None, 0, None, 0
        for r in rows:
            bal, amt = float(r["balance"]), float(r["amount"])
            if prev is not None and abs(prev + amt - bal) > 0.005:
                if (prev_tag, r.get("statement")) in GAP_BREAKS:
                    jumps += 1
                else:
                    err("D1", f"{fn} {r['date']} {r['description'][:34]}: "
                              f"{prev:,.2f} + {amt:,.2f} != {bal:,.2f}")
                    breaks += 1
            prev, prev_tag = bal, r.get("statement")
        if jumps:
            note("D1", f"{fn}: the chain jumps {jumps} time(s), each across a gap statements.csv records")
        closing[label] = prev
        if not rows:
            # A ledger with only its header is a workspace that has been set up but not yet
            # imported into. That is a state, not a fault — the first statement fills it.
            note("D1", f"{fn}: no rows yet — nothing imported into this ledger")
        elif not breaks:
            note("D1", f"{fn}: {len(rows)} rows, balance chain closes at {prev:,.2f}")

    # -- D32 statements.csv: one row per statement, and they meet (FINANCE.md §4a) ----
    # The import files a statement only if it meets its neighbours, or leaves a gap of more than
    # stmts.HOLE days; a row that does neither was edited in, and the gaps — and with them the
    # months left out of comparisons — would be wrong.
    try:
        _accs = json.load(open(layout.path(root, "accounts.json"), encoding="utf-8"))["accounts"]
    except (OSError, ValueError, KeyError):
        _accs = []
    by_key = {a["key"]: a for a in _accs}
    for r in STMTS:
        if r["account"] not in by_key:
            err("D32", f"statements.csv {r['statement']}: account {r['account']!r} is not in the register")
        if r["from"] > r["to"]:
            err("D32", f"statements.csv {r['statement']}: the period runs backwards ({r['from']} to {r['to']})")
    seen = collections.Counter((r["account"], r["statement"]) for r in STMTS)
    for (a, s), n in seen.items():
        if n > 1:
            err("D32", f"statements.csv carries {s} of {a} {n} times")
    for a, b in stmts.mismatches(STMTS):
        if stmts.overlaps(a, b):
            err("D32", f"statements.csv: {a['statement']} ({a['from']}..{a['to']}) and {b['statement']} "
                       f"({b['from']}..{b['to']}) cover the same days")
        elif stmts.unproven(a, b):
            err("D32", f"statements.csv: {a['statement']} and {b['statement']} share {a['to']}, and a balance is "
                       f"missing, so nothing says that day's rows are not in both")
        else:
            err("D32", f"statements.csv: {a['statement']} closes at {a['closing']:,.2f} and {b['statement']} opens at "
                       f"{b['opening']:,.2f} {stmts.hole(a, b)} day(s) later — a gap needs more than {stmts.HOLE}")
    rec_by = {(r["account"], r["statement"]): r for r in STMTS}
    for a in _accs:
        if not (a.get("ledger") and a.get("stmtTag")):
            continue
        lp = load(root, a["ledger"])
        if not lp:
            continue
        groups = collections.OrderedDict()
        for r in csv.DictReader(open(lp, encoding="utf-8-sig")):
            if (r.get("statement") or "").startswith(a["stmtTag"] + "/"):
                groups.setdefault(r["statement"], []).append(r)
        for tag, rows in groups.items():
            rec = rec_by.get((a["key"], tag))
            if rec is None:
                if STMTS or not os.path.exists(layout.path(root, stmts.FILE)):
                    warn("D32", f"{a['ledger']}: statement {tag} has rows but no row in statements.csv "
                                "(the next import adds it from these rows)", "hygiene")
                continue
            # A row dated outside the period its statement covers is a misread date: bmo_banking
            # put a January statement's December rows a year late until 1.4.0, so December showed
            # the year before's rows (review of #57). tools/migrate_19to20.py mends what archive/
            # can still say; this finds the rest.
            out_of = [r["date"] for r in rows if not (rec["from"] <= r["date"] <= rec["to"])]
            if out_of:
                err("D32", f"{a['ledger']} {tag}: {len(out_of)} row(s) dated outside the statement's period "
                           f"{rec['from']}..{rec['to']} (first {out_of[0]})")
            first = round(float(rows[0]["balance"]) - float(rows[0]["amount"]), 2)
            last = round(float(rows[-1]["balance"]), 2)
            if rec["opening"] is not None and abs(rec["opening"] - first) > 0.005:
                err("D32", f"{a['ledger']} {tag}: the rows open at {first:,.2f}, the statement at {rec['opening']:,.2f}")
            if rec["closing"] is not None and abs(rec["closing"] - last) > 0.005:
                err("D32", f"{a['ledger']} {tag}: the rows close at {last:,.2f}, the statement at {rec['closing']:,.2f}")
    if STMTS:
        note("D32", f"statements.csv: {len(STMTS)} statement(s), {len(stmts.gaps(STMTS))} gap(s)")

    # -- rewards.csv: a card's cash back, income (FINANCE.md §2) -----------------
    p = load(root, "rewards.csv")
    for r in (list(csv.DictReader(open(p, encoding="utf-8-sig"))) if p else []):
        m = re.search(r'\[([A-Z0-9]+)/(\d{8})\]\s*$', r.get("note") or "")
        if not m or m.group(1) not in SOURCES:
            err("D2", f"rewards.csv {r.get('date')} {(r.get('note') or '')[:40]}: no known [SOURCE/YYYYMMDD] tag")
        elif float(r.get("amount") or 0) <= 0:
            err("D2", f"rewards.csv {r.get('date')}: a reward is money in, but this one is {r.get('amount')}")

    # -- D30 a ledger row typed as spending has to be in spending.csv ----------------------
    # A user's bills and cash went missing with every other check clean (2026-11).
    p = load(root, "accounts.json")
    sp = load(root, "spending.csv")
    if p and sp:
        filed = collections.Counter()
        for r in csv.DictReader(open(sp, encoding="utf-8")):
            m = re.search(r"\[([^/\]]+)/", r.get("note", ""))
            filed[(m.group(1) if m else "", r["date"], f"{float(r['amount']):.2f}")] += 1
        for a in json.load(open(p, encoding="utf-8")).get("accounts", []):
            lp = load(root, a["ledger"]) if a.get("ledger") else None
            if not lp:
                continue
            miss, total = 0, 0.0
            for r in csv.DictReader(open(lp, encoding="utf-8")):
                amt = float(r.get("amount") or 0)
                if r.get("type") in SPENDING_TYPES and amt < 0:
                    k = (a.get("spendTag") or "", r["date"], f"{-amt:.2f}")
                    if filed[k] > 0:
                        filed[k] -= 1
                    else:
                        miss += 1; total += -amt
            if miss:
                err("D30", f"{a['name']}: {miss} row(s) typed as spending, ${total:,.2f}, are not in spending.csv"
                           + ("" if a.get("spendTag") else " (the account has no spendTag; run tools/migrate.py)"))

    # -- D29 a gift declared in the broker: the deposit has to be in the export ----
    p = load(root, "plan.json")
    gifts = (json.load(open(p, encoding="utf-8")).get("brokerGifts") or []) if p else []
    if gifts:
        p = load(root, "broker_activities.csv")
        deposits = {(r["effective_date"], f"{float(r['net_cash_amount'] or 0):.2f}", r["currency"])
                    for r in (csv.DictReader(open(p, encoding="utf-8-sig")) if p else [])
                    if r.get("activity_type") == "MoneyMovement" and float(r.get("net_cash_amount") or 0) > 0}
        for g in gifts:
            if (g.get("date"), f"{float(g.get('amount') or 0):.2f}", g.get("currency", "CAD")) not in deposits:
                err("D29", f"plan.json brokerGifts {g.get('date')} {g.get('amount')} {g.get('currency', 'CAD')}: "
                           f"no deposit like it in broker_activities.csv")
            if not 0 < float(g.get("counted", g.get("amount") or 0)) <= float(g.get("amount") or 0):
                err("D29", f"plan.json brokerGifts {g.get('date')}: counted {g.get('counted')} is not part of the deposit")
            if not g.get("why"):
                err("D29", f"plan.json brokerGifts {g.get('date')}: no reason beside the value")

    # -- D31 a setting the user changed stays inside the range its row allows ----
    # (settings.py, FINANCE.md §8e). setting.py refuses an illegal value; a file edited by hand
    # has no such guard, and a range with its ends swapped would read as "always below".
    sfiles = {}
    for n in ("plan.json", "funds.json", "profile.json"):
        sp = load(root, n)
        sfiles[n] = json.load(open(sp, encoding="utf-8")) if sp else {}
    for row in settings.TABLE:
        if settings.locked(row["key"], sfiles):
            continue
        have = settings.stored(row["key"], sfiles)
        if have is None:
            continue
        _v, why = settings.check(row["key"], have)
        if why:
            err("D31", f"{why} — the files say {have!r}")
    for k in ((sfiles["plan.json"].get("changed") or {})):
        if k not in settings.BY_KEY and k != "skipMonths":     # skip_month.py dates its own write
            warn("D31", f"plan.json changed names {k!r}, which is not a setting", "hygiene")

    # -- D35 a month left out is a month, with a reason -----------------------------------
    # (skip_month.py, FINANCE.md §3a). skip_month.py writes only a closed YYYY-MM; a key typed by
    # hand as "2026-6" or "June" would match no month and leave nothing out, without a word.
    skip = sfiles["plan.json"].get("skipMonths") or {}
    if not isinstance(skip, dict):
        err("D35", "plan.json skipMonths is not a map of month → reason")
        skip = {}
    for k, v in skip.items():
        if k == "translations":
            continue
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", k):
            err("D35", f"plan.json skipMonths has {k!r}, which is not a month (YYYY-MM), so it leaves nothing out")
        elif not (isinstance(v, str) and v.strip()) and not (isinstance(v, dict) and v.get("t")):
            err("D35", f"plan.json skipMonths leaves {k} out with no reason")

    # -- D33 a closed account stays closed, and nothing leans on it ------------------------
    # (live.py, FINANCE.md §8a). close_account.py refuses each of these; a register edited by
    # hand has no such guard. A row after the closing day says the account is in use after all,
    # and a fund, a plan line or a debt that still points at it points at money counted as none.
    ap32, fp32 = load(root, "accounts.json"), load(root, "funds.json")
    reg32 = json.load(open(ap32, encoding="utf-8")) if ap32 else {}
    funds32 = json.load(open(fp32, encoding="utf-8")) if fp32 else {}
    for a in reg32.get("accounts") or []:
        c = live.closed_on(a)
        if not c:
            continue
        who = f"{a.get('inst')} {a.get('name')}"
        if not live.valid_day(c):
            err("D33", f"{who}: closed is {c!r}, which is not a day (YYYY-MM-DD)")
            continue
        # the day has come when it is not after today, nor after the account's own newest date
        # (the demo's broker export is dated a day past its clock; close_account.py reads it so)
        if c > max(now.isoformat(), str(a.get("asof") or "")[:10]):
            err("D33", f"{who} is closed on {c}, a day that has not come")
        lp = load(root, a["ledger"]) if a.get("ledger") else None
        if lp:
            late = [r.get("date") or "" for r in csv.DictReader(open(lp, encoding="utf-8-sig")) if (r.get("date") or "")[:10] > c]
            if late:
                err("D33", f"{who} was closed on {c}, and its ledger has {len(late)} row(s) after that day, to {max(late)[:10]} — "
                           f"reopen it, or close it on the day of its last row")
        for kind, name in live.tied(a.get("key"), reg32.get("accounts") or [], funds32):
            err("D33", f"{who} is closed, and the {kind} {name!r} still points at it")
    # a document's `until` is typed into the register by hand: it is a month, and nothing is
    # filed after it. One that is not a month is read as none, so the document is asked for again.
    fl32 = load(root, "filings.json")
    filed32 = (json.load(open(fl32, encoding="utf-8")).get("filed") or {}) if fl32 else {}
    for doc in reg32.get("documents") or []:
        u = doc.get("until")
        if u is None:
            continue
        if not live.valid_month(u):
            err("D33", f"document {doc.get('key')!r}: until is {u!r}, which is not a month (YYYY-MM), so it is not read")
            continue
        late = sorted(m for m in filed32.get(doc.get("key")) or [] if m > u)
        if late:
            warn("D33", f"document {doc.get('key')!r} says its last statement was {u} (until), and one for {late[-1]} is filed — "
                        f"move `until` to that month, or take it out", "hygiene")

    # -- D34 each payer's pay adds up, and a pay stub it names is in archive/ ----------------
    # (schema 25, pay.py, FINANCE.md §2). Take-home with `pay` under it is their sum; a breakdown
    # whose parts are all there has gross less the deductions as net; one read from a stub names
    # the stub, and the stub is the evidence, filed in archive/ (under its tag, `from` its name
    # as it came in or as filed).
    arc34 = set(os.listdir(os.path.join(root, "archive"))) if os.path.isdir(os.path.join(root, "archive")) else set()
    for fl in ((funds32.get("plan") or {}).get("flows") or []):
        if fl.get("kind") != "income" or not fl.get("pay"):
            continue
        sum34 = sum(pay.monthly(e.get("per"), e.get("every")) or 0 for e in fl["pay"])
        if fl.get("amount") is not None and abs(float(fl["amount"]) - sum34) > len(fl["pay"]):
            err("D34", f"funds.json {fl.get('key')!r}: take-home is {float(fl['amount']):,.0f} but its pay adds up to {sum34:,.0f} a month")
        for e in fl["pay"]:
            who = e.get("payer") or "a pay stub's pay"
            if e.get("every") not in pay.EVERY:
                err("D34", f"funds.json pay {who!r}: how often is {e.get('every')!r}, not one of {', '.join(pay.ORDER)}")
            if pay.closes(e) is False:
                err("D34", f"funds.json pay {who!r}: gross {e['gross']:,.2f} less the deductions is not net {e['net']:,.2f}")
            src = e.get("from")
            if src and src != "typed" and not any(a == src or a.endswith("_" + src) for a in arc34):
                err("D34", f"funds.json pay {who!r} was read from the pay stub {src!r}, which is not in archive/")

    # -- spending.csv ---------------------------------------------------------
    p = load(root, "spending.csv")
    sp = list(csv.DictReader(open(p, encoding="utf-8-sig"))) if p else []
    if sp:
        seen = collections.Counter()
        for r in sp:
            # D2 the statement tag is what the dashboard parses the account column from
            m = re.search(r'\[([A-Z0-9]+)/(\d{8})\]\s*$', r["note"])
            if not m:
                err("D2", f"spending.csv {r['date']} {r['note'][:40]}: no [SOURCE/YYYYMMDD] tag")
            elif m.group(1) not in SOURCES:
                err("D2", f"spending.csv {r['date']}: unknown source tag {m.group(1)}")
            # D3 the categories are the shared vocabulary (categories.py); a new one needs a decision
            if r["category"] not in CATEGORIES:
                err("D3", f"spending.csv {r['date']}: category '{r['category']}' is not one of the categories")
            seen[(r["date"], r["amount"], r["note"])] += 1
        # D4 a purchase is written once. Rows identical down to the statement tag come from one
        # statement, and a statement is imported whole or not at all, so they are that many
        # purchases: two coffees on one card on one day (2026-10-28: an error that
        # ended a clean first import with exit 2). What cannot happen honestly is the same
        # purchase under two statements of one account -- statements of an account do not overlap.
        for k, n in seen.items():
            if n > 1:
                note("D4", f"spending.csv has {n} identical purchases on one statement: "
                           f"{k[0]} {k[1]} {k[2][:40]} — the statement shows each")
        by_purchase = collections.defaultdict(set)
        for (d, a, nt) in seen:
            m = re.search(r'\[([A-Z0-9]+)/(\d{8})\]\s*$', nt)
            if m:
                by_purchase[(d, a, nt[:m.start()].rstrip(), m.group(1))].add(m.group(2))
        for (d, a, what, src), ends in by_purchase.items():
            if len(ends) > 1:
                err("D4", f"spending.csv has {d} {a} {what[:40]} under {len(ends)} statements of "
                          f"{src} ({', '.join(sorted(ends))}) — one purchase written twice")
        # D24 a refund gives back a purchase: same card, same merchant (or a bank charge for a
        # fee or interest credit), on or before its date, in that purchase's category — and never
        # more than was spent there. One that points at nothing is income or a mistake, and it
        # would quietly lower the spending baseline.
        n_bad = sum(1 for f in F if f[1] == "D24")
        refunds = [(i, r) for i, r in enumerate(sp) if float(r["amount"]) < 0]
        for i, r in refunds:
            before = [x for j, x in enumerate(sp) if x["date"] < r["date"] or (x["date"] == r["date"] and j < i)]
            pool = refund_pool(before, card_of(r["note"]), r["note"], r["date"])
            bought = [x for x in pool if float(x["amount"]) > 0]
            what = f"spending.csv {r['date']} {r['amount']} {r['note'][:40]}"
            if not bought:
                err("D24", f"{what}: a refund with no earlier purchase it could give back on that card")
                continue
            cats = {x["category"] for x in bought}
            if r["category"] not in cats:
                err("D24", f"{what}: filed as {r['category']}, but what it refunds is {sorted(cats)}")
            left = sum(float(x["amount"]) for x in pool) + float(r["amount"])
            if left < -0.005:
                err("D24", f"{what}: refunds {-left:,.2f} more than was ever spent there on that card")
        if refunds and sum(1 for f in F if f[1] == "D24") == n_bad:
            note("D24", f"all {len(refunds)} refunds in spending.csv give back a purchase on the same card")
        # D6 merchants.json is meant to be the one place a merchant is decided
        mp = load(root, "merchants.json")
        if mp:
            mj = json.load(open(mp, encoding="utf-8"))
            table = {e["match"]: e for e in mj.get("merchants", [])}
            by_merch = collections.defaultdict(list)
            for r in sp: by_merch[merchant_key(r["note"])].append(r)
            for mk, rs in sorted(by_merch.items()):
                cats = {r["category"] for r in rs}
                if len(cats) > 1:
                    err("D6", f'"{mk}" is filed under {sorted(cats)} in different rows — '
                              "one merchant, one category")
                # a bank's own charge is Fees by rule, not by a merchant row (categories.bank_charge)
                if mk and mk not in table and len(rs) >= 2 and not bank_charge(mk):
                    warn("D6", f'"{mk}" appears {len(rs)} times but is not in merchants.json — '
                               "every merchant should be decided once, there")
            for e in mj.get("merchants", []):
                if e.get("confirmed_by"):
                    hits = [r for r in sp if e["match"].split()[0] in r["note"].upper()]
                    bad = {r["category"] for r in hits} - {e["category"]}
                    if bad:
                        err("D6", f"{e['match']} is confirmed as {e['category']} by "
                                  f"{e['confirmed_by']} but rows use {sorted(bad)}")

    # -- D7 banks.json should agree with the ledger it has ---------------------
    bp = load(root, "banks.json")
    if bp:
        bj = json.load(open(bp, encoding="utf-8"))
        # banks.json names an account the way the register does; the ledger label is the same
        # inst + name + id the D1 loop used. Was a map of three of one user's accounts.
        with open(layout.path(root, "accounts.json"), encoding="utf-8") as fh:
            _accs = json.load(fh)["accounts"]
        pair = {a["name"]: " ".join(x for x in (a["inst"], a["name"], a.get("id")) if x and x != "\u2014")
                for a in _accs if a.get("ledger")}
        for a in bj.get("assets", []):
            lab = pair.get(a.get("account"))
            # A ledger with no rows yet (a fresh setup) closes at nothing; D7 has nothing to compare.
            if lab and closing.get(lab) is not None and a.get("balance") is not None:
                if abs(a["balance"] - closing[lab]) > 0.005:
                    err("D7", f"banks.json {a['inst']} {a['account']} = {a['balance']:,.2f} but "
                              f"the ledger closes at {closing[lab]:,.2f}")

    # -- D8 the foreign-currency total has to be the sum of its accounts ------------------
    cp = load(root, "foreign.json")
    if cp:
        fj = json.load(open(cp, encoding="utf-8"))
        sym = fj.get("symbol", "")
        tot = sum(a["value"] for a in fj.get("accounts", []))
        if abs(tot - fj.get("total", 0)) > 0.01:
            err("D8", f"foreign.json total {fj.get('total')} != sum of accounts {tot:.2f}")
        # Money abroad with no currency has no rate to be valued at: net worth would count it as
        # nothing while the accounts that hold it counted it at face value.
        if fj.get("accounts") and not fj.get("currency"):
            err("D8", "foreign.json has accounts but no `currency`: say which currency they are in")
        for a in fj.get("accounts", []):
            if a.get("inst") in (None, "待确认"):
                warn("D8", f"foreign.json: {a['name'][:30]} has no confirmed institution "
                           f"({sym}{a['value']:,.0f})")

    # -- D9 every currency held has a rate, and not an old one -----------------
    # rates.json (money.py, schema 22) is one table for every currency. A currency the workspace
    # holds with no rate at all counts as nothing in every total, so that is an error; a rate is
    # only the newest anybody has for a while (a weekend, a day offline), and old past 45 days.
    prof9 = json.load(open(load(root, "profile.json"), encoding="utf-8"))
    if "home" not in prof9:
        err("D9", "profile.json names no home currency (`home`) — run tools/migrate.py")
    else:
        rt9 = money.load(root, prof9)
        for cur in sorted(money.held(root)):
            p9 = rt9.at(cur, now.isoformat())
            if p9 is None:
                err("D9", f"no exchange rate for {cur} in rates.json: everything held in {cur} counts as "
                          f"nothing. Run .claude/skills/update-dashboard/scripts/rates.py . --write, or type "
                          f"its rate (source user) if the Bank of Canada does not publish it", "reconcile")
                continue
            age = (now - datetime.date.fromisoformat(p9[1])).days
            if age > 45:
                warn("D9", f"the newest {cur} rate is {age} days old ({p9[1]}, {p9[2]})")
            else:
                note("D9", f"{cur} {p9[0]} @ {p9[1]} ({p9[2]}), {age}d old"
                           + (f" against {now_is} ({now})" if now_is else ""))

    # -- D10 money back from a counterparty is a repayment, never income ---------
    # The register's document that carries `counterparty` names the person and, through `into`,
    # the ledger of what they owe (a friend, a family member) -- schema 9; it used to sit in
    # cashflow.json. An e-Transfer on a bank ledger that matches a row of that ledger, by month
    # and amount, must be typed Repayment -- typed anything else it would be counted as income.
    with open(layout.path(root, "accounts.json"), encoding="utf-8") as fh:
        _docs = json.load(fh).get("documents", [])
    cp = next(({"name": x["counterparty"], "ledger": x.get("into")} for x in _docs if x.get("counterparty")), None)
    lp = load(root, cp["ledger"]) if cp and cp.get("ledger") else None
    if load(root, "cashflow.json"):
        err("D18", "findata/ledgers/cashflow.json is retired: the rows are derived from the ledgers at build "
                   "and the counterparty is the register's. Run tools/migrate.py on this workspace", "hygiene")
    if cp and lp:
        back = [(r["date"], float(r["amount"])) for r in csv.DictReader(open(lp, encoding="utf-8-sig"))
                if (r.get("currency") or "CAD") == "CAD"]
        for fn, label in LEDGERS:
            lpath = load(root, fn)
            if not lpath:
                continue
            for r in csv.DictReader(open(lpath, encoding="utf-8-sig")):
                for d, amt in back:
                    if abs(float(r["amount"]) - amt) < .01 and r["date"][:7] == d[:7] \
                       and "e-TransferReceived" in r["description"].replace(" ", ""):
                        if r.get("type") == "Repayment":
                            note("D10", f"{fn} {r['date']} ${amt:,.0f} = {cp['name']}'s ledger {d}, typed Repayment ✓")
                        else:
                            err("D10", f"{fn} {r['date']} ${amt:,.0f} matches {cp['name']}'s ledger {d} but is "
                                       f"typed {r.get('type') or 'nothing'!r}, not Repayment — it would count as income")

    # -- D11 the dashboard's baked-in numbers have to match findata ----------
    # The main dashboard: a user's copy may still carry the old `ly_` name; the template and any
    # fresh workspace use `finance_dashboard.html`. A hardcoded name here made every page check
    # silently skip on the demo repository (2026-09-09, caught by the selftest).
    dash = next((os.path.join(root, "dashboards", n) for n in ("ly_finance_dashboard.html", "finance_dashboard.html")
                 if os.path.exists(os.path.join(root, "dashboards", n))),
                os.path.join(root, "dashboards", "finance_dashboard.html"))
    hp = load(root, "investment_history.json")
    if os.path.exists(dash) and hp:
        src = open(dash, encoding="utf-8").read()
        inv = json.loads(re.search(r'^const INVEST = (\{.*\});$', src, re.M).group(1))
        # No snapshots yet means no import has happened; there is nothing to disagree with.
        snaps = json.load(open(hp, encoding="utf-8"))["snapshots"]
        snap = snaps[-1] if snaps else None
        # A rate fetched when the app opens moves the page's figures and not the history, which is
        # one point per update: the two are compared only while the page is valued at the rates
        # the update was (schema 22). No currency to convert is None on both sides.
        if snap and snap.get("ratesAsof") != inv.get("ratesAsof"):
            note("D11", f"the page is valued at the rates of {inv.get('ratesAsof')}, the last update at "
                        f"{snap.get('ratesAsof') or 'older ones'}: its figures are compared at the next update")
            snap = None
        if snap and abs(inv["investable"] - snap["cadInv"]) > 1:
            err("D11", f"dashboard INVEST.investable {inv['investable']:,} != "
                       f"investment_history latest cadInv {snap['cadInv']:,}")
        if snap and abs(inv["dryPct"] - snap["dryPct"]) > 0.05:
            err("D11", f"dashboard dryPct {inv['dryPct']} != history {snap['dryPct']}")
        nw = re.findall(r'\{ym:"(\d{4}-\d{2})",\s*v:(\d+)\}', src)
        if nw and (not snaps or snaps[-1].get("ratesAsof") == inv.get("ratesAsof")):
            ym, v = nw[-1]
            expect = inv["netWorth"] + foreign_in_home(root)
            if abs(int(v) - expect) > 2:
                err("D11", f"NW_HISTORY latest ({ym}) is {int(v):,} but netWorth + foreign is {expect:,}")

    # 2026-09-08: found by selftest.py, which planted a drifted foreign.json and watched every rule
    # stay quiet. D8 checks foreign.json against ITSELF and D14 checks accounts.json against it, but
    # nothing compared the dashboard's own FOREIGN constant to the file -- so foreign's contribution to
    # net worth could go stale silently. rebuild.py would fix it; nothing would report it.
    cp3 = load(root, "foreign.json")
    if os.path.exists(dash) and cp3:
        src = open(dash, encoding="utf-8").read()
        cj3 = json.load(open(cp3, encoding="utf-8"))
        d_asof = const_field(src, "FOREIGN", "asof")
        d_total = const_field(src, "FOREIGN", "total")
        m6 = d_asof and d_total
        if not m6:
            err("D11", "the dashboard has no FOREIGN constant to check")
        else:
            if d_asof != cj3["asof"]:
                err("D11", f"dashboard FOREIGN.asof {d_asof} != foreign.json {cj3['asof']}")
            counted = foreign_counted(root).get("total") or 0     # less what closed accounts held (live.py)
            if abs(float(d_total) - counted) > 0.01:
                err("D11", f"dashboard FOREIGN.total {d_total} != foreign.json "
                           f"{counted} — the foreign share of net worth is stale")
            # and what it adds to net worth, at the rate of the page's day (rates.json, money.py)
            d_home, want = const_field(src, "FOREIGN", "inHome"), foreign_in_home(root)
            if abs(float(d_home or 0) - want) > 1:
                err("D11", f"dashboard FOREIGN.inHome {d_home} != {want:,} (foreign.json's total at "
                           "rates.json's rate) — the foreign share of net worth is stale")

    # -- D17 both dashboards agree with profile.json about whose workspace this is ------
    # 2026-09-09: the brand rename reached the main page and not the investment page, which went on
    # saying the old name in its title and in the link back. rebuild.py had a sync step for it, but
    # that step sat after an early return that fires whenever the main page needs no change -- so it
    # ran only by accident. Nothing compared the two files, so nothing said a word.
    inv_dash = os.path.join(root, "dashboards", "investment_dashboard.html")
    # RULES is the same contract as PROFILE: a file in findata/ that the page copies. Since
    # 2026-09-10 the strategy panel is in the main dashboard; inv_dash is checked only while an
    # older workspace still has the second file on disk.
    for const, srcfile, pages in (("PROFILE", "profile.json", (dash, inv_dash)),
                                  ("RULES", "rules.json", (dash, inv_dash))):
      pp = load(root, srcfile)
      if pp:
        prof = json.load(open(pp, encoding="utf-8"))
        want = {k: v for k, v in prof.items() if not languages.editor_only(k)}
        for f in pages:
            if not os.path.exists(f):
                continue
            fsrc = open(f, encoding="utf-8").read()
            m = re.search(r'^const ' + const + r' = (\{.*?\});', fsrc, re.M)
            if not m:
                err("D17", f"{os.path.basename(f)} has no {const} constant — it is typed in "
                           f"somewhere instead of being read from {srcfile}")
                continue
            got = json.loads(m.group(1))
            if got != want:
                diff = [k for k in set(got) | set(want) if got.get(k) != want.get(k)]
                err("D17", f"{os.path.basename(f)} {const} disagrees with {srcfile} on "
                           + ", ".join(sorted(diff)) + " — run rebuild.py --write")

    # -- T1 the dashboards are a build of templates/dashboards/ + findata/, and nothing else -----
    # 2026-09-09: the page used to carry about twenty constants nobody derived, which is why a
    # public copy had to be scrubbed and a new user inherited the previous one's holdings. Now
    # the template holds no data at all, and the built page is exactly template + findata --
    # both of which this checks, so a constant typed straight into dashboards/ is caught.
    # The template and rebuild.py are the running tool's (layout.tool_dir), the same tool that
    # rebuilds: never a workspace's copy, which only the chat runs (2026-12-12). A tool with no
    # template is said, not skipped: a check that quietly does nothing is worse than none.
    tdir = layout.template("dashboards")
    if not os.path.isfile(os.path.join(tdir, "finance_dashboard.html")):
        err("T1", f"the tool has no templates/dashboards/finance_dashboard.html ({tdir}); the page cannot be checked")
    else:
        import rebuild as rb
        try:
            derived = rb.derive(rb.load(root))
        except SystemExit as e:
            err("T1", f"rebuild.py cannot derive the constants: {e}")
            derived = None
        for which, tname, built in (("main", "finance_dashboard.html", dash),
                                    ("inv", "investment_dashboard.html", inv_dash)):
            tp = os.path.join(tdir, tname)
            if not derived or not os.path.exists(tp) or not os.path.exists(built):
                continue
            tsrc = open(tp, encoding="utf-8").read()
            bsrc = open(built, encoding="utf-8").read()
            want = rb.wanted(derived, which)
            for name, val in want.items():
                try:
                    a, b = rb.span(tsrc, name)
                except KeyError:
                    continue
                try:
                    cur = json.loads(tsrc[a:b])
                except ValueError:
                    err("T1", f"templates/dashboards/{tname}: `{name}` is not JSON"); continue
                if cur not in ({}, [], 0, "", None, False):
                    err("T1", f"templates/dashboards/{tname}: `{name}` is not empty — "
                              f"somebody's data is in the template")
            # The build date is the one thing allowed to differ: take it from the built page.
            try:
                a, b = rb.span(bsrc, "TODAY")
                want["TODAY"] = json.loads(bsrc[a:b])
            except (KeyError, ValueError):
                pass
            try:
                a, b = rb.span(bsrc, "DATA")
                want["DATA"] = dict(want["DATA"], today=json.loads(bsrc[a:b]).get("today"))
            except (KeyError, ValueError):
                pass
            for name, val in want.items():
                try:
                    tsrc, _ = rb.apply_one(tsrc, name, val)
                except KeyError:
                    pass
            tsrc = rb.finish(which, tsrc, os.path.basename(dash))
            if tsrc != bsrc:
                err("T1", f"dashboards/{os.path.basename(built)} is not what templates/ + findata/ "
                          f"build — something was edited in place. Run rebuild.py --write")

    # -- T2 filings.json and archive/ agree on what has ever been filed ---------------------
    # The filing grid was a constant typed into the page; it is a file the import step writes
    # when it archives a document. A month filed with no archived file behind it is a claim
    # without evidence; a tag in archive/ that never got a month is evidence nobody recorded.
    fil_p, acc_p = load(root, "filings.json"), load(root, "accounts.json")
    if fil_p and acc_p:
        filed = json.load(open(fil_p, encoding="utf-8")).get("filed", {})
        docs2 = json.load(open(acc_p, encoding="utf-8")).get("documents", [])
        tags_of = {d2["key"]: set(d2.get("tags", [])) for d2 in docs2}
        in_use = set()
        arc = os.path.join(root, "archive")
        if os.path.isdir(arc):
            known = {t for ts in tags_of.values() for t in ts}
            for f_ in os.listdir(arc):
                m5 = re.match(r"\d{8}_(.+)$", f_)
                if m5:
                    hit = next((t for t in sorted(known, key=len, reverse=True)
                                if m5.group(1).startswith(t + "_")), None)
                    if hit:
                        in_use.add(hit)
        for key, months in filed.items():
            if key not in tags_of:
                err("T2", f"filings.json files '{key}' but accounts.json has no document with that key")
            elif months and tags_of[key] and os.path.isdir(arc) and not (tags_of[key] & in_use):
                err("T2", f"filings.json says '{key}' was filed {len(months)} time(s) but archive/ "
                          f"holds nothing tagged {sorted(tags_of[key])}")
        for key, ts in tags_of.items():
            if ts & in_use and not filed.get(key):
                warn("T2", f"archive/ holds files tagged {sorted(ts & in_use)} but filings.json has "
                           f"no month for '{key}'")

    # -- D12 every row of spending.csv has to reach the dashboard ------------
    # 2026-09-07: the 2025-12-24 OpenAI charge sat in spending.csv but not in the dashboard --
    # 190 rows against 189 -- and nobody had decided that; it fell out of a rebuild. The right
    # way to drop a month from a statistic is MONTH_SKIP, which is named and shown on the page.
    # Silently losing the row is not the same thing: it also loses it from totals and from the
    # statement reconciliation.
    if os.path.exists(dash):
        src = open(dash, encoding="utf-8").read()
        m = re.search(r'const SPENDING = (\[.*?\]);', src, re.S)
        sp = load(root, "spending.csv")
        if m and sp:
            def key(d, a_, n):
                return (d, round(float(a_), 2), re.sub(r"\s*\[[^\]]+\]\s*$", "", n).strip())
            with open(sp, encoding="utf-8") as fh:
                csv_rows = collections.Counter(key(r["date"], r["amount"], r["note"])
                                               for r in csv.DictReader(fh))
            dash_rows = collections.Counter(key(e["date"], e["amount"], e["note"])
                                            for e in json.loads(m.group(1)))
            for k in csv_rows - dash_rows:
                err("D12", f"spending.csv has {k[0]} ${k[1]:,.2f} {k[2][:38]} but the dashboard does not")
            for k in dash_rows - csv_rows:
                err("D12", f"dashboard has {k[0]} ${k[1]:,.2f} {k[2][:38]} but spending.csv does not")
            if not (csv_rows - dash_rows) and not (dash_rows - csv_rows):
                note("D12", f"spending.csv and the dashboard agree on all {sum(csv_rows.values())} rows")

    # -- D13 funds.json is the plan; the dashboard only carries a copy ------
    # Added 2026-09-07 with the guilt-free rebuild. Three separate things can drift here, and
    # each one silently makes the page lie: the baked-in copy falling behind the file, a Chinese
    # string reaching an English-only page (DESIGN.md §1 -- the first cut of this page rendered
    # the Chinese `why` fields straight onto the cards), and the two fund claims growing past the
    # bank cash they are claimed against, which is the only hard constraint the design has.
    fp = load(root, "funds.json")
    if fp and os.path.exists(dash):
        src = open(dash, encoding="utf-8").read()
        fj = json.load(open(fp, encoding="utf-8"))
        m = re.search(r'^const FUNDS = (\{.*?\});$', src, re.M)
        if not m:
            err("D13", "funds.json exists but the dashboard has no FUNDS constant", "build")
        elif json.loads(m.group(1)) != fj:
            err("D13", "dashboard FUNDS differs from findata/funds.json -- rebuild the page", "build")
        else:
            note("D13", "funds.json and the dashboard FUNDS constant agree")
        han = re.compile(r"[\u4e00-\u9fff]")
        def walk(node, path):
            if isinstance(node, dict):
                for k, v in node.items():
                    # `translations` is a user label's words in other languages ({"name": …,
                    # "translations": {"zh": {"name": …}}}), shown only in that language (DESIGN.md §5b″)
                    if languages.editor_only(k) or k in ("asof_note", "translations"):
                        continue
                    walk(v, path + "." + k)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, path + f"[{i}]")
            elif isinstance(node, str) and han.search(node):
                err("D13", f"funds.json{path} is rendered on an English-only page but contains "
                           f"Chinese -- put the Chinese in a zh object beside it", "conform")
        walk(fj, "")
        plan = fj["plan"]
        # Schema 5: the plan is flows. Each row needs a kind the tool knows and an amount; the
        # split (everything but income) has to fit inside income, the funds' monthly included.
        for f_ in plan.get("flows") or []:
            if f_.get("kind") not in FLOW_KINDS:
                err("D13", f"funds.json flow {f_.get('name') or f_.get('key')!r}: kind must be one of "
                           f"{', '.join(FLOW_KINDS)}, not {f_.get('kind')!r}")
            # null is a number the user has not given yet (flows.unset) -- the page says Not set.
            # Anything else that is not a number, or a negative one, is a broken row.
            if f_.get("amount") is None and f_.get("kind") in ("income", "saving", "everyday"):
                continue
            if not isinstance(f_.get("amount"), (int, float)) or f_["amount"] < 0:
                err("D13", f"funds.json flow {f_.get('name') or f_.get('key')!r} has no amount")
        # A plan larger than pay is not broken in itself: a user between jobs, on leave or
        # retired lives off savings, and the page says the gap comes from savings. With no pay at
        # all that is simply the plan; with some pay it may be a typo, so it is worth a look.
        ft = flow_totals(plan)
        split = ft["committed"] + ft["saving"] + ft["everyday"]
        if "takeHome" not in flow_unset(plan) and split > ft["income"]:
            if ft["income"] == 0:
                note("D13", f"no pay in the plan: ${split:,} a month comes from savings")
            else:
                warn("D13", f"the monthly split asks for ${split:,} against income of "
                            f"${ft['income']:,}; the ${split - ft['income']:,} gap comes from savings")

        # Funds (2026-11-03): the user's own, each a label on money already in one account. A
        # fund that names no account, or a set-aside figure larger than the account holds, would
        # show money that is not there; a saving flow sent to a name nothing knows is money that
        # leaves the plan for nowhere.
        aj_ = json.load(open(load(root, "accounts.json"), encoding="utf-8")) if load(root, "accounts.json") else {}
        accts = {a.get("key"): a for a in aj_.get("accounts") or []}
        funds = fj.get("funds") or []
        keys = [f_.get("key") for f_ in funds]
        for k in {k for k in keys if keys.count(k) > 1}:
            err("D13", f"funds.json: two funds share the key {k!r}")
        claimed = {}
        for f_ in funds:
            nm = f_.get("name") or f_.get("key")
            if not f_.get("key") or not f_.get("name"):
                err("D13", f"funds.json fund {nm!r}: a fund needs a key and a name")
            a = accts.get(f_.get("account"))
            if not a:
                err("D13", f"funds.json fund {nm!r}: account {f_.get('account')!r} is not in accounts.json")
            elif a.get("side") != "asset":
                err("D13", f"funds.json fund {nm!r}: {f_.get('account')!r} is a liability; a fund sits on money you hold")
            for fld in ("goal",):
                if fld in f_ and (not isinstance(f_[fld], (int, float)) or f_[fld] <= 0):
                    err("D13", f"funds.json fund {nm!r}: {fld} must be a number above 0")
            if f_.get("by") and not re.fullmatch(r"\d{4}-\d{2}", str(f_["by"])):
                err("D13", f"funds.json fund {nm!r}: by must be YYYY-MM, not {f_['by']!r}")
            sv = f_.get("saved") or {}
            if sv:
                if not isinstance(sv.get("amount"), (int, float)) or sv["amount"] < 0 or not sv.get("asof"):
                    err("D13", f"funds.json fund {nm!r}: saved needs an amount of 0 or more and an asof date")
                elif a:
                    claimed[a["key"]] = claimed.get(a["key"], 0) + sv["amount"]
        for k, amt in claimed.items():
            bal = accts[k].get("balance")
            if isinstance(bal, (int, float)) and amt > bal + 0.005:
                warn("D13", f"funds set aside ${amt:,.2f} on {accts[k].get('name') or k}, which holds ${bal:,.2f}")
        for f_ in plan.get("flows") or []:
            to = f_.get("to")
            if f_.get("kind") == "saving" and to and to != "broker" and to not in keys and to not in accts:
                err("D13", f"funds.json flow {f_.get('name') or f_.get('key')!r} saves to {to!r}, "
                           f"which is no fund and no account")
    # -- D14 accounts.json is a registry, not a second set of books ---------
    # Added 2026-09-07 with the Accounts page. The registry repeats balances that live in three
    # other files, and a repeated number is a number that drifts. Re-derive every one from its
    # stated source and fail on a mismatch -- a stale row here would quietly show a balance that
    # no longer exists, on the one page whose whole job is saying where the money is.
    ap = load(root, "accounts.json")
    if ap:
        aj = json.load(open(ap, encoding="utf-8"))
        if os.path.exists(dash):
            m2 = re.search(r'^const ACCT = (\{.*?\});$', open(dash, encoding="utf-8").read(), re.M | re.S)
            if not m2:
                err("D14", "accounts.json exists but the dashboard has no ACCT constant", "build")
            # the page's copy carries each name as shown (`shown`, names.py) and whether a document
            # is a broker's export (`brokerFile`, identify.py), which the register never stores:
            # everything else is the register's, as is
            elif (lambda pa: dict(pa, **{k: [{f: v for f, v in r.items() if f not in ("shown", "brokerFile")} for r in pa.get(k) or []]
                                         for k in ("accounts", "documents") if k in pa}))(json.loads(m2.group(1))) != aj:
                err("D14", "dashboard ACCT differs from findata/accounts.json -- rebuild the page", "build")
        # A Chinese proper noun inside an English sentence is fine and already appears elsewhere
        # (a bank's name, a fund house, fund names). A Chinese *sentence* on an English page is not. Judge by
        # density and by CJK punctuation rather than by the presence of any han character at all.
        han = re.compile(r"[\u4e00-\u9fff]")
        # NB: not the em dash. U+2014 is ordinary English punctuation and is used throughout
        # this workspace; including it here flagged two pure-English sentences as Chinese.
        cjk_punct = re.compile(r"[\uff0c\u3002\u3001\uff1a\uff1b\u300c\u300d\uff08\uff09]")
        def chinese_prose(t):
            t = str(t or "")
            if not t:
                return False
            n = len(han.findall(t))
            return bool(cjk_punct.search(t)) or (n and n / len(t) > 0.30)
        for a in aj["accounts"]:
            for k in ("name", "kind", "feeds", "note"):
                # a borrower's name is a person's, kept as the user typed it (an import's "I
                # lent it", 2026-12-10): a name is not prose, and it has no English
                if k == "name" and a.get("role") == "owed":
                    continue
                if chinese_prose(a.get(k)):
                    err("D14", f"accounts.json {a['inst']} {a['name']}.{k} reads as Chinese prose "
                               f"on an English-only page", "conform")
        for g in aj["gaps"]:
            for k in ("what", "why", "fix"):
                if chinese_prose(g.get(k)):
                    err("D14", f"accounts.json gap '{g['k']}'.{k} reads as Chinese prose", "conform")

        # Resolve each source explicitly. An earlier version matched loosely and every foreign.json
        # row matched the same account, which is worse than not checking at all: it reported
        # confident mismatches for accounts it had never actually looked up.
        bank_bal, hold_bal, fgn_bal = {}, {}, {}
        bp2 = load(root, "banks.json")
        if bp2:
            bj2 = json.load(open(bp2, encoding="utf-8"))
            for x in bj2["assets"]:
                if x.get("balance") is not None:
                    bank_bal[x["account"]] = x["balance"]
            for x in bj2["debts"]:
                bank_bal[x["account"]] = x["balance"]
        if load(root, "holdings_latest.csv"):
            # each position at today's rate, the way update.py and rates.py write the copy
            hold_bal.update(money.holdings_balances(root, day=now.isoformat()))
        cp2 = load(root, "foreign.json")
        if cp2:
            for x in json.load(open(cp2, encoding="utf-8"))["accounts"]:
                fgn_bal[x["inst"]] = fgn_bal.get(x["inst"], 0) + x["value"]
        FGN_ALIAS = {"Unconfirmed bank": "待确认"}

        checked = 0
        for a in aj["accounts"]:
            src = a.get("src")
            if src in (None, "none") or a["balance"] is None:
                continue
            if src == "banks.json":
                hit = bank_bal.get(a["name"])
            elif src == "holdings_latest.csv":
                # a broker's file that left the account with nothing wrote no row for it, and 0
                hit = hold_bal.get(a["id"], 0.0 if a["balance"] == 0 else None)
            elif src == "foreign.json":
                hit = fgn_bal.get(FGN_ALIAS.get(a["inst"], a["inst"]))
            else:
                hit = None
            if hit is None:
                warn("D14", f"accounts.json {a['inst']} {a['name']}: nothing in {src} matches it")
            elif abs(hit - a["balance"]) > max(1, abs(hit) * 0.005):
                err("D14", f"accounts.json {a['inst']} {a['name']} says {a['balance']:,.2f} but "
                           f"{src} has {hit:,.2f}", "reconcile")
            else:
                checked += 1

        # Every gap an account points at has to exist, and every gap has to be either owned by an
        # account or explicitly standalone -- otherwise a gap gets fixed and its banner stays up.
        keys = {g["k"] for g in aj["gaps"]}
        owned = {a["gap"] for a in aj["accounts"] if a.get("gap")}
        for k in owned - keys:
            err("D14", f"an account is flagged with gap '{k}', which is not in the gaps list")
        for g in aj["gaps"]:
            if g["k"] not in owned and not g.get("standalone"):
                err("D14", f"gap '{g['k']}' belongs to no account and is not marked standalone")
        # 2026-09-08: accounts.json also became the registry of the DOCUMENTS the user drops, which
        # until then lived in a second constant (SOURCES) and a third, dead one (IMPORTS) that
        # nothing rendered and that had already drifted. Three checks keep the join honest.
        docs = aj.get("documents", [])
        akeys = {a.get("key") for a in aj["accounts"]}
        if len(akeys) != len(aj["accounts"]) or None in akeys:
            err("D14", "every account needs a unique `key` — documents join on it")
        dkeys = [d["key"] for d in docs]
        if len(set(dkeys)) != len(dkeys):
            err("D14", "two documents share a key; SUBMITTED is keyed on it")
        # A document may name the parser that reads it (parsers/ in the update-dashboard skill).
        # A name no parser has would send every import of that file to a fallback it never
        # meant, silently.
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "update-dashboard"))
            from parsers import NAMES as PARSER_NAMES
        except Exception:
            PARSER_NAMES = None
        for d in docs:
            if d.get("parser") and PARSER_NAMES is not None and d["parser"] not in PARSER_NAMES:
                err("D14", f"document '{d['key']}' names parser {d['parser']!r}; the tool has "
                           f"{', '.join(PARSER_NAMES)}")
            for c in d["covers"]:
                if c not in akeys:
                    err("D14", f"document '{d['key']}' covers '{c}', which is not an account")
            # Step 1 of the update-dashboard skill used to carry a hand-written table of
            # source -> target file -> reconciliation. It never grew a row for the BMO USD
            # account. The skill now reads these two fields instead, so a document without
            # them leaves the parser with no stated check to pass.
            for f in ("into", "reconcile"):
                if not d.get(f):
                    err("D14", f"document '{d['key']}' has no `{f}`; "
                               f"Step 1 reads it there instead of from a table")
        # SUBMITTED is the tracker grid. A key on one side and not the other means either a
        # column of ticks nobody asked for, or a source that can never be marked as filed.
        if os.path.exists(dash):
            src = open(dash, encoding="utf-8").read()
            m3 = re.search(r'^const SUBMITTED = (\{.*?\});$', src, re.M | re.S)
            if m3:
                sub = set(json.loads(m3.group(1)))
                need = {d["key"] for d in docs if not d.get("optional")}
                for k in sub - set(dkeys):
                    err("D14", f"SUBMITTED has '{k}' but no document by that name")
                for k in need - sub:
                    warn("D14", f"document '{k}' has no SUBMITTED row, so it can never be ticked")
            if not re.search(r'^const SOURCES = ACCT\.documents', src, re.M):
                err("D14", "SOURCES must be derived from ACCT.documents, not written out again")
        # Archive tags: the naming convention YYYYMMDD_<tag>_<original>. The list used to be
        # hand-copied into SKILL.md and lost three tags within a day of being written, so it
        # lives on the documents now and is checked against what archive/ actually contains.
        known = {t for dd in docs for t in dd.get("tags", [])}
        if sum(len(dd.get("tags", [])) for dd in docs) != len(known):
            err("D14", "two documents claim the same archive tag")
        arc = os.path.join(root, "archive")
        if os.path.isdir(arc):
            seen, unknown = set(), set()
            for f_ in os.listdir(arc):
                m5 = re.match(r"\d{8}_(.+)$", f_)
                if not m5:
                    continue
                rest = m5.group(1)
                hit = next((t for t in sorted(known, key=len, reverse=True)
                            if rest.startswith(t + "_")), None)
                (seen.add(hit) if hit else unknown.add(rest.split("_")[0]))
            if unknown:
                note("D14", "archive/ has files under no known tag: " + ", ".join(sorted(unknown)), "hygiene")
            if seen:
                note("D14", f"archive tags in use: {len(seen)} of {len(known)} declared", "hygiene")

        loose = sorted(akeys - {c for d in docs for c in d["covers"]})
        # A balance the user typed is waiting for its first statement, not missing one: said
        # apart, so the line reads as the state it is (2026-11-29).
        typed_ = {a.get("key") for a in aj["accounts"] if a.get("value") == "stated"}
        # A statement filed as a new account beside the one the user typed for it counts the
        # same money twice: one bank, one kind, a typed row next to a statement's row is said
        # (2026-11-29; the way in is add_account.py --attach, which the panel offers). Two real
        # accounts of one kind at one bank read the same, so this is a question, not an error.
        cov_ = {c for d in docs for c in d["covers"]}
        nrm = lambda x: re.sub(r"[^a-z0-9]", "", (x or "").lower())
        for a in aj["accounts"]:
            if a.get("key") not in typed_ or a.get("key") in cov_ or a.get("src") not in ("banks.json", "none", None) \
                    or a.get("kind") == "Property" or a.get("role") == "owed":
                continue
            twin = next((b for b in aj["accounts"] if b.get("key") in cov_ and b.get("kind") == a.get("kind")
                         and nrm(b.get("inst")) and nrm(b.get("inst")) == nrm(a.get("inst"))), None)
            if twin:
                warn("D14", f"accounts.json {a['inst']} {a['name']} is typed by hand and {twin['inst']} {twin['name']} "
                            f"has statements, both {a.get('kind')}: if they are one account it is counted twice — "
                            f"remove the typed row ({a['key']}), and the statement's balance stands", "hygiene")
        if [k for k in loose if k in typed_]:
            note("D14", "typed by hand, no statement yet: " + ", ".join(k for k in loose if k in typed_))
        if [k for k in loose if k not in typed_]:
            note("D14", "no document delivers: " + ", ".join(k for k in loose if k not in typed_))
        note("D14", f"accounts.json: {len(aj['accounts'])} accounts, {len(docs)} documents, "
                    f"{checked} balances re-derived and matching, {len(aj['gaps'])} open gaps")

    # -- D19 the register's axes (schema 4): one value per axis, no illegal pairs ------------
    # Five axes give more ways to be wrong than one tag did. A liability with a role, an asset
    # with an `against`, a value that contradicts the source file, an `against` naming nothing:
    # each would make one total read one thing and the page say another (FINANCE.md §8a).
    if ap:
        SIDES, ROLES = ("asset", "liability"), ("grow", "set-aside", "buffer", "owed", "none")
        REACHES, VALUES = ("today", "costs", "spoken", "lent", "locked", "abroad"), ("export", "statement", "stated")
        V_OF_SRC = {"holdings_latest.csv": "export", "banks.json": "statement", "foreign.json": "statement"}
        keys_ = {a.get("key") for a in aj["accounts"]}
        covered_ = {c for d in aj.get("documents", []) for c in d.get("covers") or []}
        side_of = {a.get("key"): a.get("side") for a in aj["accounts"]}
        n_ax = 0
        for a in aj["accounts"]:
            who = f"accounts.json {a['inst']} {a['name']}"
            if a.get("side") not in SIDES:
                err("D19", f"{who}: side must be asset or liability, not {a.get('side')!r}")
                continue
            if a.get("value") not in VALUES:
                err("D19", f"{who}: value must be export, statement or stated, not {a.get('value')!r}")
            want_v = V_OF_SRC.get(a.get("src"), "stated")
            # A banks.json row is a statement's only when a document covers it; one no file
            # covers is a balance the user typed (setup with no statement, 2026-11-29), and
            # calling it a statement would claim a source nothing can re-derive.
            if a.get("src") == "banks.json" and a.get("key") not in covered_:
                want_v = "stated"
            if a.get("value") in VALUES and a.get("value") != want_v:
                err("D19", f"{who}: value is {a['value']} but its balance comes from "
                           f"{a.get('src') or 'nowhere'}"
                           + (" and no document covers it" if a.get("src") == "banks.json" and want_v == "stated" else "")
                           + f", which makes it {want_v}")
            if a["side"] == "liability":
                for k in ("role", "reach"):
                    if a.get(k) is not None:
                        err("D19", f"{who}: a liability has no {k} — it is subtracted, not placed")
                if a.get("due") is not None and a.get("due") not in debts.DUE:
                    err("D19", f"{who}: due must be one of {', '.join(debts.DUE)}, not {a.get('due')!r}")
                ag = a.get("against")
                if ag is not None and (ag not in keys_ or side_of.get(ag) != "asset"):
                    err("D19", f"{who}: against names {ag!r}, which is not an asset in the register")
            else:
                if a.get("role") not in ROLES:
                    err("D19", f"{who}: role must be one of {', '.join(ROLES)}, not {a.get('role')!r}")
                if a.get("reach") not in REACHES:
                    err("D19", f"{who}: reach must be one of {', '.join(REACHES)}, not {a.get('reach')!r}")
                if a.get("against") is not None:
                    err("D19", f"{who}: only a liability sits against something")
                if a.get("due") is not None:
                    err("D19", f"{who}: only a liability is due — now, or later")
                # Money lent is one thing on both axes: owed to you, back only as it is repaid.
                if (a.get("role") == "owed") != (a.get("reach") == "lent"):
                    err("D19", f"{who}: role owed and reach lent go together — money lent is both")
                if a.get("role") == "owed":
                    ag = a.get("agreed") or {}
                    if ag.get("amount") is None or not ag.get("asof"):
                        err("D19", f"{who}: a loan needs agreed.amount and agreed.asof — the amount the "
                                   "borrower owed on a date, which every repayment since comes off")
            n_ax += 1
        # rules.json used to carry an exclude list that said the same thing as role = set-aside.
        # Since schema 7 the Investing pages read the axis, and the list must be gone: a list
        # nothing reads is the copy that goes stale (2026-09-10).
        rp2 = load(root, "rules.json")
        if rp2 and "exclude" in json.load(open(rp2, encoding="utf-8")):
            err("D19", "rules.json still carries exclude.accounts — set-aside is the register's role "
                       "axis and nothing reads the list. Run tools/migrate.py on this workspace")
        if not any(f[0] == "ERROR" and f[1] == "D19" for f in F):
            note("D19", f"accounts.json: {n_ax} rows carry consistent axes")

    # -- D20 a stated value is the user's word, and a word has a date ----------------------
    # A home's value is the one number in the workspace nothing can re-derive (§8c). It gets a
    # date instead of a source, and a date that is a year old is a number that is a year old.
    if ap:
        today_ = now
        for a in aj["accounts"]:
            if a.get("value") != "stated" or a.get("balance") is None:
                continue
            who = f"accounts.json {a['inst']} {a['name']}"
            if not a.get("asof"):
                err("D20", f"{who}: a stated balance needs an asof — nothing else can re-derive it")
                continue
            try:
                age = (today_ - datetime.date.fromisoformat(a["asof"])).days
            except ValueError:
                err("D20", f"{who}: asof {a['asof']!r} is not a date")
                continue
            if age > 365:
                warn("D20", f"{who}: stated {age} days ago and counted in net worth — restate it")

    # -- D21 a committed flow is declared, not observed: the ledger has to show it -----------
    # The plan says rent is $1,250 a month; the only proof is a $1,250 leaving a ledger every
    # month. Judged the way pay-yourself-first is judged (WSDEP): on what actually moved, in the
    # two whole months before the newest ledger date, so a payment due on the 1st of a month the
    # ledger only half covers is not "missing" yet.
    fp3 = load(root, "funds.json")
    if fp3 and ap:
        ft3 = flow_totals(json.load(open(fp3, encoding="utf-8")).get("plan", {}))
        rows_all = []
        for a in aj["accounts"]:
            lp = load(root, a["ledger"]) if a.get("ledger") else None
            if lp:
                with open(lp, encoding="utf-8") as fh:
                    rows_all += [(r["date"], float(r["amount"] or 0), r.get("description") or "")
                                 for r in csv.DictReader(fh) if r.get("date")]
        if ft3["committedNow"] and rows_all:
            newest = max(r[0] for r in rows_all)
            y, m = int(newest[:4]), int(newest[5:7])
            lo = f"{y - (1 if m <= 2 else 0):04d}-{((m - 3) % 12) + 1:02d}-01"
            hi = newest[:7] + "-01"
            unseen = 0
            # A bill can leave in parts: one insurer, two debits on the same day (2026-11).
            # So a payee's debits in one month are added up, and a plan figure is seen when one
            # payment or one payee's month matches it. When nothing does, the nearest payee-month
            # is named, so the user can restate the amount instead of hunting for it.
            payee = lambda d: merchant_key(d.rsplit(", ", 1)[-1])   # "Pre-Authorized Payment, X" is X
            win = [(dt, -v, payee(d)) for dt, v, d in rows_all if lo <= dt < hi and v < 0]
            month_sum, month_n = collections.defaultdict(float), collections.Counter()
            for dt, v, pk in win:
                month_sum[(pk, dt[:7])] += v; month_n[(pk, dt[:7])] += 1
            for f_ in ft3["committedNow"]:
                amt = float(f_["amount"])
                # One figure for several bills (`estimate: true`) can never match one payment, so
                # it is said once and not warned about every run (2026-11: "$500 for
                # utilities and subscriptions").
                if f_.get("estimate"):
                    note("D21", f"{f_.get('name') or f_.get('key')}: ${amt:,.0f} is an estimate across several bills; not matched")
                    continue
                tol = max(1, amt * 0.01)
                if any(abs(v - amt) <= tol for _, v, _ in win) or any(abs(v - amt) <= tol for v in month_sum.values()):
                    continue
                unseen += 1
                near = sorted((abs(v - amt), -int(k[1].replace("-", "")), k, v) for k, v in month_sum.items() if abs(v - amt) <= amt * 0.10)
                nm = f_.get('name') or f_.get('key')
                if near:
                    _, _, (pk, ym), v = near[0]
                    parts = f" in {month_n[(pk, ym)]} payments" if month_n[(pk, ym)] > 1 else ""
                    warn("D21", f"the plan says {nm} costs ${amt:,.0f} a month; the nearest in the ledgers is "
                               f"{pk.title()} at ${v:,.2f}{parts} in {ym} — if that is it, restate the amount")
                else:
                    warn("D21", f"the plan says {nm} costs ${amt:,.0f} a month, but no ledger "
                               f"shows a payment of that size between {lo[:7]} and {hi[:7]} — declared, not observed")
            if not unseen:
                note("D21", f"{len(ft3['committedNow'])} committed flow(s) seen in the ledgers")
        elif ft3["committedNow"]:
            note("D21", "committed flows declared; no ledger yet to observe them in")

    # -- D15 FINANCE.md is a governing document with live numbers in it ------
    # Added 2026-09-08. DESIGN.md and README have had S4 watching them since 2026-09-06;
    # FINANCE.md had nothing, and it drifted exactly the way an unwatched document does: the net
    # worth was restated in four places and two of them were still measured against a target that
    # had been abandoned a day earlier. The fix was to state each figure ONCE, in a marked table,
    # and check that table here.
    fm = os.path.join(root, "FINANCE.md")
    if os.path.exists(fm) and os.path.exists(dash):
        txt = open(fm, encoding="utf-8").read()
        src = open(dash, encoding="utf-8").read()
        if "<!-- LINT:FIGURES" not in txt:
            err("D15", "FINANCE.md has no LINT:FIGURES table — its numbers are unchecked again")
        else:
            # The table is KEYED, not labelled: column 1 is a stable id, column 2 is whatever
            # the document calls it in whatever language, column 3 is the value. Until 2026-09-09
            # this parser matched the Chinese labels, so translating FINANCE.md would have made
            # D15 report "no figures table" -- a checker silenced by the very edit it polices.
            body = txt.split("<!-- LINT:FIGURES", 1)[1]
            head, sep, tail = body.partition("<!-- LINT:FIGURES:END -->")
            if not sep:
                err("D15", "FINANCE.md has no <!-- LINT:FIGURES:END --> marker, so D15 cannot "
                           "tell where the table stops and the prose starts")
            rows = {}
            for line in head.splitlines():
                if not line.startswith("|"):
                    continue
                c = [x.strip() for x in line.strip("|").split("|")]
                if len(c) >= 3 and re.fullmatch(r"[a-z][a-z0-9_]*", c[0]):
                    rows[c[0]] = (c[1], c[2])          # key -> (label shown, value)
            # The sign is kept: a card-only user's net worth is what the card owes, and the
            # table writes it "$-170" (or "−$170") -- read as 170 it disagreed with the page
            # (2026-10-28).
            n = lambda t: (-1 if re.search(r"[-−]", t) else 1) * float(re.sub(r"[^\d.]", "", t) or 0)

            inv = json.loads(re.search(r'^const INVEST = (\{.*?\});$', src, re.M | re.S).group(1))
            nw = inv["netWorth"] + foreign_in_home(root)
            pbm = re.search(r'const PLAN_BASE_DEFAULT = (\d+|null)', src).group(1)
            pb = None if pbm == "null" else int(pbm)
            tgt = (pb or 0) * 300
            fj2 = json.load(open(load(root, "funds.json"), encoding="utf-8"))
            port = inv["portfolio"]
            want = {"plan_base": pb, "fire_target": tgt, "net_worth": nw, "portfolio": port,
                    "progress": round(port / tgt * 100, 1) if tgt else 0, "gap": tgt - port,
                    "invest_monthly": flow_totals(fj2["plan"])["invest"],
                    "everyday": flow_totals(fj2["plan"])["everyday"],
                    "dry_powder": inv["dryPct"]}
            # A number never given is Not set in the table, and only then (flows.unset).
            miss = flow_unset(fj2["plan"])
            gone = ({"plan_base", "fire_target", "progress", "gap"} if pb is None else set()) \
                | ({"invest_monthly"} if "invest" in miss else set()) | ({"everyday"} if "everyday" in miss else set())
            for k in gone:
                if k in rows and rows[k][1].strip().lower() != "not set":
                    err("D15", f"FINANCE.md says {rows[k][0]} ({k}) is {rows[k][1]}, but it was never given")
                want.pop(k, None)
            for k, v in want.items():
                if k not in rows:
                    err("D15", f"FINANCE.md figures table is missing the row '{k}'")
                elif abs(n(rows[k][1]) - v) > 0.05:
                    err("D15", f"FINANCE.md says {rows[k][0]} ({k}) is {rows[k][1]}, "
                               f"but the dashboard says {v:,}")
            # And the disease itself: the same fact restated elsewhere in section 1. The words
            # to look for come from the table's own label column, so this survives translation.
            # The `(?![\d,k])` matters: a care model in the same section talks about "$399k" -- a
            # different quantity written in thousands, and the lookahead has to exclude digits too
            # or the regex just backtracks ("$399k" fails on 399, then happily matches 39).
            sec1 = tail.split("\n## ", 1)[0]
            for k, v in (("net_worth", nw), ("fire_target", tgt), ("gap", tgt - nw),
                         ("progress", round(port / tgt * 100, 1) if tgt else 0)):
                if k not in rows or k in gone:
                    continue
                label, shown = rows[k]
                pat = (re.escape(label) + r"\s*\*{0,2}([\d.]+)%") if "%" in shown \
                      else (re.escape(label) + r"[^\n]{0,8}?\$([\d,]+)(?![\d,k])")
                for m4 in re.finditer(pat, sec1):
                    got = float(m4.group(1).replace(",", ""))
                    if abs(got - v) > 0.05:
                        err("D15", f"FINANCE.md restates {label} as {m4.group(1)} outside the "
                                   f"figures table; it should say {v:,} or be marked historical")
            if not any(f[0] == "ERROR" and f[1] == "D15" for f in F):
                note("D15", f"FINANCE.md figures table agrees with the dashboard "
                            f"({len(want)} rows checked)")
    # -- D22 a cash-flow ledger row with no type is a row the page cannot count -------------
    # The monthly income rows are derived from `type` (schema 9); an untyped Payroll row is
    # payroll the Income page never shows, and nothing said so until now.
    for a in aj["accounts"] if ap else []:
        if not a.get("ledger") or "Cash flow" not in (a.get("feeds") or ""):
            continue
        lp22 = load(root, a["ledger"])
        if not lp22:
            continue
        with open(lp22, encoding="utf-8-sig") as fh:
            rd22 = csv.DictReader(fh)
            if "type" not in (rd22.fieldnames or []):
                # The rows may well be typed: a header that does not name the column hides it.
                err("D22", f"{a['ledger']}: the header has no type column, so no row's type can be read "
                           "(the next import repairs it)", "hygiene")
                continue
            blank = [r for r in rd22 if r.get("date") and not (r.get("type") or "").strip()]
        if blank:
            warn("D22", f"{a['ledger']}: {len(blank)} row(s) with no type ({blank[0]['date']} "
                        f"{blank[0]['description'][:30]!r} …) -- untyped, they are in the balance chain but "
                        "in no income or transfer figure")

    # -- D23 a loan is what was agreed, less what has come back since --------------------------
    # The register's balance on a loan row is a copy, like every other balance there; loans.py
    # re-derives it from `agreed` and the bank ledgers. A borrower who has paid back more than
    # was owed means the agreed amount is wrong, and money typed Lent to nobody the register
    # knows is a loan the net worth leaves out.
    if ap:
        rows23 = []
        for a in aj["accounts"]:
            lp23 = load(root, a["ledger"]) if a.get("ledger") else None
            if lp23:
                with open(lp23, encoding="utf-8-sig") as fh:
                    rows23 += [r for r in csv.DictReader(fh) if r.get("date")]
        lent_ = [a for a in aj["accounts"] if loans.is_loan(a) and (a.get("agreed") or {}).get("asof")]
        for a in lent_:
            o = loans.outstanding(a, rows23)
            who = f"{a['name']}'s loan"
            if o["owed"] < -0.005:
                err("D23", f"{who}: {abs(o['owed']):,.2f} more has come back than was owed — the agreed "
                           f"amount on {o['since']} is wrong; settle it again with the borrower", "rules")
            if a.get("balance") is None or abs(float(a["balance"]) - o["owed"]) > 0.005:
                err("D23", f"accounts.json {who} says {a.get('balance')} but agreed less repaid comes to "
                           f"{o['owed']:,.2f} — run the import, or rebuild after fixing the agreed amount")
            else:
                note("D23", f"{who}: {o['owed']:,.2f} owed = agreed {float(a['agreed']['amount']):,.2f} "
                            f"less {o['back']:,.2f} back plus {o['out']:,.2f} more lent since {o['since']}")
        for r in rows23:
            if (r.get("type") or "") == "Lent" and not any(loans.names_row(a, r) for a in lent_):
                warn("D23", f"{r['date']} {r['description'][:30]!r} is typed Lent but names nobody the register "
                            "has a loan for — add a loan row, or it is in no net-worth figure", "rules")

    # -- D25 every holding says what kind of asset it is -------------------------------------
    # The Investing overview splits the portfolio by kind of asset. The export says it for a stock,
    # cash, crypto and a precious metal; an ETF can hold anything, so its class is rules.json
    # `assetClass`. An ETF bought since lands under "Not classified" until someone says.
    rp25, hp25 = load(root, "rules.json"), load(root, "holdings_latest.csv")
    if rp25 and hp25 and ap:
        from rebuild import asset_class, ASSET_CLASSES
        declared = json.load(open(rp25, encoding="utf-8")).get("assetClass", {})
        for sym_, cls in declared.items():
            if cls not in ASSET_CLASSES:
                err("D25", f"rules.json assetClass says {sym_} is {cls!r}; the kinds are {', '.join(ASSET_CLASSES)}", "rules")
        grow_ = {a.get("id") for a in aj["accounts"] if a.get("role") == "grow"}
        with open(hp25, encoding="utf-8") as fh:
            held = {(r["Symbol"], r.get("Security Type")) for r in csv.DictReader(fh)
                    if r.get("Account Number") in grow_ and r.get("Symbol")}
        missing = sorted({sym_ for sym_, t in held if not asset_class(sym_, t, declared)})
        if missing:
            warn("D25", f"{', '.join(missing)} {'are' if len(missing) > 1 else 'is'} held with no kind of asset: add "
                        f"{'them' if len(missing) > 1 else 'it'} to rules.json assetClass, or the portfolio's split shows Not classified")
        else:
            note("D25", f"every one of {len(held)} holdings says what kind of asset it is")

    # -- D26 a principle names a check the page can run -------------------------------------
    # rules.json `principles` are the user's high-level rules, each naming a check the Investing
    # overview runs on today's data. A name the page has no check for would just vanish from the
    # card, so the names are read from the page code itself (const CHECKS), not from a list here.
    rp26 = load(root, "rules.json")
    tpl26 = layout.template("dashboards", "finance_dashboard.html")
    if rp26 and ap and os.path.exists(tpl26):
        rj26 = json.load(open(rp26, encoding="utf-8"))
        src26 = open(tpl26, encoding="utf-8").read()
        m26 = re.search(r"const CHECKS = \{(.*?)\n  \};", src26, re.S)
        # No page runs the principles while Rules is off the page (2026-10-28): they are kept in
        # rules.json and nothing names a check, so there is nothing to hold them to.
        have = set(re.findall(r"^    (\w+): ", m26.group(1), re.M)) if m26 else None
        if have is None:
            rj26 = dict(rj26, principles=[], notes=[])
        kinds = {a.get("kind") for a in aj["accounts"]}
        bkeys = {b.get("key") for b in rj26.get("buckets", [])}
        for pr in rj26.get("principles", []):
            if pr.get("check") not in have:
                err("D26", f"rules.json principle {pr.get('name') or pr.get('check')!r} names check {pr.get('check')!r}; "
                           f"the page has {', '.join(sorted(have))}")
            if pr.get("check") == "reasons" and pr.get("bucket") not in bkeys:
                err("D26", f"rules.json principle {pr.get('name')!r} reads bucket {pr.get('bucket')!r}, which rules.json does not have")
        pchecks = {pr.get("check") for pr in rj26.get("principles", [])}
        for nt in rj26.get("notes", []):
            if nt.get("under") and nt["under"] not in pchecks:
                err("D26", f"rules.json note {nt.get('name')!r} sits under {nt['under']!r}, which none of the principles checks")
        for sym_, ks in rj26.get("placement", {}).items():
            for k in ks:
                if k not in kinds:
                    err("D26", f"rules.json placement wants {sym_} in a {k!r} account; the register has no account of that kind")
        if rj26.get("principles") and not any(f[1] == "D26" and f[0] == "ERROR" for f in F):
            note("D26", f"{len(rj26['principles'])} principles, each naming a check the page runs")

    # -- D27 the benchmark's prices reach the newest snapshot -----------------------------
    # The Performance page compares the growth accounts with one fund bought on the same days. Its
    # prices are fetched (prices.py), not read off a statement, so a fetch that failed or never ran
    # leaves the comparison ending early with nothing on the page to say so.
    bench27 = (json.load(open(rp26, encoding="utf-8")).get("benchmark") or {}) if rp26 else {}
    if bench27.get("symbol"):
        pp27, hp27 = load(root, "prices.json"), load(root, "investment_history.json")
        snaps27 = json.load(open(hp27, encoding="utf-8")).get("snapshots", []) if hp27 else []
        newest = max((h["date"] for h in snaps27), default=None)
        if not pp27:
            warn("D27", f"rules.json names {bench27['symbol']} as the benchmark but there are no prices yet — "
                        "run .claude/skills/update-dashboard/scripts/prices.py . --write")
        else:
            pj27 = json.load(open(pp27, encoding="utf-8"))
            ser = (pj27.get("benchmark") or {}).get("series") or []
            got = (pj27.get("benchmark") or {}).get("symbol")
            if got != bench27["symbol"]:
                err("D27", f"prices.json holds {got}, but rules.json names {bench27['symbol']} as the benchmark — fetch again")
            elif not ser:
                err("D27", "prices.json has no prices in it — fetch again")
            elif newest and (datetime.date.fromisoformat(newest) - datetime.date.fromisoformat(ser[-1][0])).days > 7:
                warn("D27", f"{got} prices stop at {ser[-1][0]}, more than a week before the newest snapshot ({newest}): "
                            "the comparison ends early — fetch again")
            else:
                note("D27", f"{got} prices to {ser[-1][0]}, {len(ser)} days")

    # -- D28 the history of returns the drawdown is replayed through ----------------------
    # The Drawdown page runs the plan through every stretch of years on record. A year missing in
    # the middle would splice two stretches together and still give a rate, so the years must run
    # without a gap; and a table nobody refreshed quietly stops counting the latest years.
    rr28 = load(root, "returns.json")
    if not rr28:
        warn("D28", "no history of returns yet, so the Drawdown page cannot say how often the plan would have lasted — "
                    "run .claude/skills/update-dashboard/scripts/prices.py . --write")
    else:
        ys28 = json.load(open(rr28, encoding="utf-8")).get("years") or []
        gaps28 = [b[0] for a_, b in zip(ys28, ys28[1:]) if b[0] != a_[0] + 1]
        bad28 = [r[0] for r in ys28 if len(r) != 6 or not all(isinstance(v, (int, float)) for v in r)]
        if not ys28:
            err("D28", "returns.json has no years in it — fetch again")
        elif gaps28 or bad28:
            err("D28", f"returns.json skips or garbles years ({', '.join(map(str, (gaps28 + bad28)[:5]))}): "
                       "the backtest would join stretches that never followed each other — fetch again")
        elif ys28[-1][0] < today.year - 2:
            warn("D28", f"the history of returns stops at {ys28[-1][0]} — fetch again")
        else:
            note("D28", f"returns {ys28[0][0]}–{ys28[-1][0]}, {len(ys28)} years")

    # -- D18 what an update leaves behind: the record and the queue ------------------------
    # alerts.json used to hold the sentences one import wrote, and the Portfolio page showed them
    # as "Rule status" for as long as they sat there. Since schema 3 (2026-09-10) an update
    # appends a record to imports.json and puts everything the user has to confirm in
    # decisions.json; the page computes rule status itself. An item the user is asked to
    # confirm must say what it is, what was assumed meanwhile and when it appeared, or the user
    # cannot answer it from the page.
    if load(root, "alerts.json"):
        err("D18", "findata/alerts.json is retired: its sentences belong in imports.json as the story "
                   "of that update. Run tools/migrate_2to3.py on this workspace", "hygiene")
    dq = load(root, "decisions.json")
    if dq:
        for i, dd in enumerate(json.load(open(dq, encoding="utf-8")).get("decisions", []), 1):
            gone = [k for k in ("added", "kind", "what", "default", "status") if not dd.get(k)]
            if gone:
                err("D18", f"decisions.json item {i}: no {', '.join(gone)} -- an item the user is asked "
                           "to confirm has to say what it is, what was assumed meanwhile and when it "
                           "appeared", "hygiene")
            elif dd["status"] not in ("open", "confirmed"):
                err("D18", f"decisions.json item {i}: status {dd['status']!r} is neither open nor confirmed",
                    "hygiene")
            elif dd["status"] == "confirmed" and not dd.get("answer"):
                err("D18", f"decisions.json item {i}: confirmed, but the answer was not written down",
                    "hygiene")
    ip = load(root, "imports.json")
    if ip:
        recs = json.load(open(ip, encoding="utf-8")).get("imports", [])
        for i, rec in enumerate(recs, 1):
            if not rec.get("date"):
                err("D18", f"imports.json record {i} has no date", "hygiene")
            for n in rec.get("noticed", []):
                if n.get("sev") not in ("ok", "warn", "bad"):
                    err("D18", f"imports.json record {i}: a noticed line with sev {n.get('sev')!r}", "hygiene")
        note("D18", f"imports.json: {len(recs)} update record(s)", "hygiene")

    # -- D16 the Chinese guide narrates; it never restates a figure ----------
    # docs/zh/guide.md exists so a reader arriving in Chinese gets the whole story without
    # having to read three English documents. The moment it quotes an amount there are two
    # copies of that number, and one of them is always the stale one -- the same disease
    # FINANCE.md's figures table was built to end. So the rule is mechanical: no currency
    # amount at all. Anything numeric links back to FINANCE.md.
    zg = os.path.join(root, "docs", "zh", "guide.md")
    if os.path.exists(zg):
        found = re.findall(r"[$¥€£¢]\s?\d[\d,]*(?:\.\d+)?", open(zg, encoding="utf-8").read())
        for b in dict.fromkeys(found):
            err("D16", f"docs/zh/guide.md states the amount {b}. The guide is narrative — every "
                       f"figure lives in FINANCE.md and the guide links to it.", "conform")
        if not found:
            note("D16", "docs/zh/guide.md restates no figure", "conform")
    return F

MONEY = ("reconcile", "rules")


def not_set_up(root):
    """A folder the app made and nobody has set up (profile.json `blank`, no register): since 1.3.0
    the setup's Skip opens its dashboard (2026-12-02), built from an empty register in memory
    (rebuild.blank). There is no money in it to check, and that is not a fault."""
    if os.path.exists(layout.path(root, "accounts.json")):
        return False
    try:
        with open(layout.path(root, "profile.json"), encoding="utf-8") as fh:
            return bool(json.load(fh).get("blank"))
    except (OSError, ValueError):
        return False


def check_money(root):
    """(rc, findings): the money checks alone, for a caller in this process (afterwrite.py). Each
    finding is the line --money prints for it, "✗ [D1] …" or "⚠ [D20] …", in the order it prints
    them; rc is what main() returns."""
    if not_set_up(root):
        return 0, []
    F = [f for f in check(root) if f[3] in MONEY and f[0] in ("ERROR", "WARN")]
    F.sort(key=lambda f: (CAT_ORDER.index(f[3]), f[0] != "ERROR"))
    return (1 if any(f[0] == "ERROR" for f in F) else 0), \
        [("\u2717" if sev == "ERROR" else "\u26a0") + f" [{rule}] {msg}" for sev, rule, msg, _ in F]


def main(argv):
    """--money: only whether the money is right (reconcile, rules) — what runs by itself after
    every edit to findata/ and at the end of an import. Whether the page is current and whether
    the data is tidy wait for "check the page" (checks.py --level page), 2026-11-05."""
    v = "-v" in argv or "--verbose" in argv
    root = next((a for a in argv if not a.startswith("-")), ".")
    if not_set_up(root):
        print("=== data — is the money true ===\n  not set up yet: no register and no money, so nothing to check")
        return 0
    F = check(root)
    if "--money" in argv:
        F = [f for f in F if f[3] in MONEY]
    return 1 if render("data — is the money true", F, v) else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
