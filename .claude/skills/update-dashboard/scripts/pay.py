"""pay.py — how often pay arrives, and what a month of it comes to (FINANCE.md §2).

The setup drafts "income a month" from the pay deposits in the statements a user brings. It used
to take the commonest amount in the newest statement and double it, and said "arrives twice a
month" as a fact: someone paid once a month was offered twice their income, someone paid every
two weeks about 8% too little, and a second job was not seen at all (2026-12-08).

This module measures instead of assuming. Rows in, small dicts out; the words are the screen's.

- **A source** is one payer into one account: the account, and the bank's description with its
  digits taken out. The description is compared, never read for meaning.
- **The usual deposit** is the median of a source's deposits, after the ones well above the rest
  are set aside (a bonus, back pay): those are counted in no month, and are said.
- **How often** is read from the days between deposits: a week, two weeks, twice a month, a
  month. Two weeks is told from twice a month only by three deposits exactly a fortnight apart;
  two deposits fourteen days apart could be either, and are taken as twice a month, not sure.
  One deposit with a month and a half of statements after it and no second one is no rhythm at
  all: it is set aside like a bonus, and said.
- **A month of it** is the usual deposit times how many arrive in a month.

The figure is a draft. What the user types is what is kept (FINANCE.md §8e).
"""
import datetime
import re
import statistics

PAY = re.compile(r"\b(PAY|PAYROLL|PYRL|SALARY|WAGES)\b")

# deposits a month, for each answer to "how often"
EVERY = {"week": 52 / 12, "2weeks": 26 / 12, "twice": 2, "month": 1}
ORDER = ("week", "2weeks", "twice", "month")
EXTRA = 1.5          # a deposit this many times the usual one is not the usual one
APART = 10           # an extra deposit this many days from every usual one stands on a pay day
ONCE = 45            # a lone deposit with this many days of statements after it was a one-off


def day(d):
    return datetime.date.fromisoformat(str(d)[:10])


def is_pay(row):
    """A deposit the bank's description calls pay."""
    return float(row["amount"]) > 0 and bool(PAY.search(str(row.get("description") or "").upper()))


def label(description):
    """The bank's description as the screen shows it: one space, and without a word a bank puts
    before a comma to say what kind of deposit it is ("DirectDeposit,ACME PAYROLL" is
    "ACME PAYROLL"). What is left is never read for meaning."""
    text = " ".join(str(description or "").split())
    head, sep, rest = text.partition(",")
    return rest.strip() if sep and rest.strip() and " " not in head else text


def payer(description):
    """What tells one payer from another in the bank's words: upper case, digits and punctuation
    out, one space. A reference number that changes with every deposit does not make a new
    payer."""
    return " ".join(re.sub(r"[^A-Z ]+", " ", str(description or "").upper()).split())


def usual(amounts):
    """(the usual deposit, the ones set aside). The lower middle amount is the yardstick, so one
    large deposit among two is the one set aside, not half of an average."""
    amounts = sorted(round(float(a), 2) for a in amounts)
    if not amounts:
        return None, []
    base = statistics.median_low(amounts)
    rest = [a for a in amounts if a <= base * EXTRA]
    return round(statistics.median(rest), 2), [a for a in amounts if a > base * EXTRA]


def rhythm(days, span=None):
    """(how often, sure) from the days pay arrived; `span` is the first and the last day the
    statements cover. One deposit in about a month of statements is once a month; one deposit
    that nothing followed for ONCE days is not a rhythm, and the answer is None."""
    days = sorted({day(d) for d in days})
    if not days:
        return None, False
    if len(days) == 1:
        if not span:
            return "month", False
        first, last = day(span[0]), day(span[1])
        if (last - days[0]).days > ONCE:
            return None, False
        # a month of statements and one deposit is the plain case; less than a month has not
        # shown a month yet, and more with only a recent deposit may be a job just begun
        return "month", 27 <= (last - first).days + 1 <= ONCE
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    g = statistics.median(gaps)
    if g <= 9:
        return "week", True
    if g <= 20:
        fortnights = len(gaps) >= 2 and all(13 <= x <= 15 for x in gaps) and abs(sum(gaps) - 14 * len(gaps)) <= 1
        if fortnights:
            return "2weeks", True
        return "twice", not (len(gaps) == 1 and gaps[0] == 14)
    return "month", True


def monthly(per, every):
    """A month of a deposit that arrives `every`: whole dollars, or None with either unknown."""
    if per is None or every not in EVERY:
        return None
    return int(round(float(per) * EVERY[every]))


def sources(rows, spans=None):
    """The pay in `rows` ({date, amount, description, account}), one dict a source, the largest
    month first: {name, account, per, every, sure, n, extra, monthly}. `name` is the bank's
    description as the newest deposit prints it (`label`); `extra` the deposits set aside, each
    {date, amount}, oldest first; `spans` gives
    the first and the last day of the statements each account brought. A payer whose one
    deposit was a one-off has no `per` and no `every`: the deposit is in its `extra`."""
    by = {}
    for r in rows:
        if is_pay(r):
            by.setdefault((r.get("account"), payer(r["description"])), []).append(r)
    out = []
    for (account, _), mine in by.items():
        mine = sorted(mine, key=lambda r: str(r["date"]))
        per, extra = usual([r["amount"] for r in mine])
        if per is None:
            continue
        plain = [r["date"] for r in mine if round(float(r["amount"]), 2) not in extra]
        # a bonus paid with the pay is one large deposit on a pay day: its day still counts
        stood = [r["date"] for r in mine if round(float(r["amount"]), 2) in extra
                 and all(abs((day(r["date"]) - day(d)).days) >= APART for d in plain)]
        every, sure = rhythm(plain + stood, (spans or {}).get(account))
        if every is None:
            per, extra, sure = None, [round(float(r["amount"]), 2) for r in mine], True
        aside = [{"date": str(r["date"])[:10], "amount": round(float(r["amount"]), 2)}
                 for r in mine if round(float(r["amount"]), 2) in extra]
        out.append({"name": label(mine[-1]["description"]), "account": account, "per": per,
                    "every": every, "sure": sure, "n": len(mine), "extra": aside, "monthly": monthly(per, every),
                    "paid": [{"date": str(r["date"])[:10], "amount": round(float(r["amount"]), 2)} for r in mine]})
    return sorted(out, key=lambda s: (-(s["monthly"] or 0), s["name"]))


def regular(found):
    """The sources that have a rhythm: the ones a month of income is made of."""
    return [s for s in found if s.get("every") in EVERY and s.get("per") is not None]


HOW = {"week": "every week", "2weeks": "every two weeks", "twice": "twice a month", "month": "once a month"}


def dollars(v):
    return f"${float(v):,.2f}".replace(".00", "")


def said(found):
    """What the figure was read from, as the plan's note keeps it: "Pay of $2,900 twice a month
    and $1,200 every two weeks." — the chat's and the page's reason beside the amount."""
    each = [dollars(s["per"]) + " " + HOW[s["every"]] for s in regular(found)]
    return "Pay of " + " and ".join(each) + "." if each else ""


def total(found):
    """A month of every source together, or None when there is none."""
    sums = [s["monthly"] for s in found if s.get("monthly") is not None]
    return sum(sums) if sums else None


# ---------------------------------------------------------------- what a pay stub says
# A pay stub (parsers/paystub.py) or the user's typing says what a deposit is made of: gross, the
# deductions and net (2026-12-10). The figures are per pay, never a month; `from` is the stub's
# file (its archive tag once filed) or "typed". A part the user did not type is None.
PARTS = ("gross", "tax", "cpp", "ei", "pension", "other", "net")


def stub_doc():
    """The register's row for pay stubs. Every workspace has it (schema 26): a stub is named by
    what it says, and a document is what a file is named to, so a register without this row
    called a stub dropped after the setup "not recognised" (2026-12-10, the maintainer's own
    stub, in a folder set up before stubs existed). It covers no account and is never due: it
    is asked for only when the pay changes (drift)."""
    return {"key": "Pay stub", "ep": "Pay stub", "file": "<pay stub PDF>", "closes": "when it changes",
            "optional": True, "feeds": "Income: gross pay and the deductions", "covers": [],
            "tags": ["PAYSTUB"], "parser": "paystub", "into": "funds.json",
            "reconcile": "gross less the deductions is net",
            "translations": {"zh": {"key": "工资单"}, "fr": {"key": "Bulletin de paie"}}}
DEDUCTIONS = ("tax", "cpp", "ei", "pension", "other")
NEAR_DAYS = 3        # a stub's pay date and the deposit it paid may be this many days apart


def closes(stub):
    """Whether gross less the deductions is net, to the cent. None when a part is missing: a
    breakdown typed in part says what it says and is not held to a sum."""
    if not stub or any(stub.get(k) is None for k in PARTS):
        return None
    return abs(float(stub["gross"]) - sum(float(stub[k]) for k in DEDUCTIONS) - float(stub["net"])) <= 0.01


def match(found, stubs):
    """Each pay stub to the payer whose deposit it is: a deposit of its net, to the cent, within
    NEAR_DAYS of its pay date. A matched payer takes the stub (`stub`) and, when the stub says how
    often, that — it settles what the days between deposits could not (`sure`). A stub that
    matches no deposit is a payer of its own: its net each time, as often as it says. `found` is
    sources(); returns it, the stubs that matched nothing appended."""
    out = [dict(x) for x in found]
    for s in sorted(stubs or [], key=lambda s: s.get("date") or ""):
        part = {k: s.get(k) for k in PARTS}
        part.update({"date": s.get("date"), "from": s.get("from")})
        hit = None
        for x in out:
            for d in x.get("paid") or []:
                if abs(d["amount"] - float(s["net"])) <= 0.01 and abs((day(d["date"]) - day(s["date"])).days) <= NEAR_DAYS:
                    hit = x
                    break
            if hit:
                break
        if hit is None:
            out.append({"name": "", "account": "", "per": s["net"], "every": s.get("every"),
                        "sure": s.get("every") in EVERY, "n": 0, "extra": [], "paid": [],
                        "monthly": monthly(s["net"], s.get("every")), "stub": part})
            continue
        if hit.get("stub") and (hit["stub"].get("date") or "") > (s.get("date") or ""):
            continue                                   # the newest stub of a payer is the one kept
        hit["stub"] = part
        if s.get("every") in EVERY:
            hit["every"], hit["sure"] = s["every"], True
        if hit.get("per") is None:
            hit["per"] = s["net"]
        hit["monthly"] = monthly(hit["per"], hit["every"])
    return out


def kept(found):
    """The income flow's `pay` (funds.json, schema 25): one entry a payer with a rhythm — the
    bank's name for it, how often, the deposit, and the stub's parts when there is a stub or the
    user typed one. A payer with nothing but a deposit is kept too: the deposit and how often
    are what drift() compares the next months against."""
    out = []
    for x in regular(found):
        e = {"payer": x.get("name") or "", "every": x["every"], "per": x["per"]}
        st = x.get("stub") or {}
        if any(st.get(k) is not None for k in PARTS):
            e.update({k: st.get(k) for k in PARTS})
            e["from"] = st.get("from") or "typed"
        out.append(e)
    return out


# ---------------------------------------------------------------- after the setup
# Each month the import holds the pay that arrived against the plan's `pay` (2026-12-10, the
# maintainer's choice: ask only when the deposits changed). Nothing is asked of pay that came in
# as planned, nor of the months a year's CPP or EI has been paid in full and the same pay
# arrives a little larger. Three things are asked, each once:
#   changed — a payer's last two deposits both more than SAME off the plan's;
#   new     — a payer the plan does not have, paid twice, once in this import;
#   stopped — a payer in the plan with nothing for two pay periods.
SAME = 0.03          # a deposit within this share of the plan's is the plan's
MAXED = 0.01         # the rise is the CPP or EI no longer taken, to within this share of it
PERIOD = {"week": 7, "2weeks": 14, "twice": 365 / 24, "month": 365 / 12}


def key_of(name):
    """One payer, in the bank's words or the plan's, as drift() compares them."""
    return payer(label(name))


def maxed(entry, rise):
    """Whether a rise in the deposit is a deduction that stopped for the rest of the year: the
    stub's CPP, its EI, or both, to within MAXED of it."""
    if rise <= 0:
        return False
    parts = [float(entry[k]) for k in ("cpp", "ei") if entry.get(k)]
    sums = parts + ([sum(parts)] if len(parts) == 2 else [])
    return any(abs(rise - s) <= MAXED * s for s in sums)


def drift(entries, rows, fresh, asked=()):
    """The questions this import raises about pay, oldest payer first: each {ask, payer, key, old,
    new, every, last}. `entries` is the plan's `pay`; `rows` every row of the ledgers pay lands in
    ({date, amount, description}), `fresh` the ones this import adds; `asked` the keys already
    asked (a question's `key`, and "<ask>|<payer>" for one still open or a payer said not to be
    pay). A question is asked only of a payer this import brought something of, or, for stopped,
    of a plan this import brought rows to look at."""
    deps = [r for r in rows if is_pay(r)]
    by = {}
    for r in sorted(deps, key=lambda r: str(r["date"])):
        by.setdefault(key_of(r["description"]), []).append(r)
    now = {key_of(r["description"]) for r in fresh if is_pay(r)}
    newest = max((day(r["date"]) for r in rows), default=None)
    out, known = [], set()

    def ask(kind, name, k, last, **v):
        key = f"{kind}|{k}|{last}"
        if key not in asked and f"{kind}|{k}" not in asked:
            out.append(dict(ask=kind, payer=name, key=key, last=last, **v))

    for e in entries or []:
        k = key_of(e.get("payer"))
        if not k or e.get("per") is None:
            continue                                 # a stub's pay with no bank name: nothing to hold it to
        known.add(k)
        mine, per = by.get(k, []), float(e["per"])
        if mine and fresh and newest and e.get("every") in PERIOD:
            last = day(mine[-1]["date"])
            if (newest - last).days > 2 * PERIOD[e["every"]] + NEAR_DAYS:
                ask("stopped", e["payer"], k, last.isoformat(), old=per, every=e["every"])
                continue
        if k not in now:
            continue
        plain = [r for r in mine if float(r["amount"]) <= EXTRA * per]      # a bonus is not the pay
        if len(plain) < 2:
            continue
        a, b = plain[-2:]
        if all(abs(float(r["amount"]) - per) > SAME * per for r in (a, b)):
            new = round(float(b["amount"]), 2)
            if not maxed(e, new - per):
                ask("changed", e["payer"], k, str(b["date"])[:10], old=per, new=new, every=e["every"])
    for k in sorted(now - known):
        mine = by.get(k, [])
        if len(mine) < 2:
            continue
        per, _ = usual([r["amount"] for r in mine])
        every, _ = rhythm([r["date"] for r in mine])
        ask("new", label(mine[-1]["description"]), k, str(mine[-1]["date"])[:10], new=per, every=every)
    return out


def apply(entries, item, answer, parts=None):
    """The plan's `pay` after an answer to a drift() question (confirm.py): a new list, never the
    one given. `answer` is one of ANSWERS[item ask]; `parts`, for "Typed", the breakdown as typed
    (None where nothing was typed; net worked out from gross when it was not)."""
    out = [dict(e) for e in entries or []]
    k = key_of(item.get("payer"))
    at = next((i for i, e in enumerate(out) if key_of(e.get("payer")) == k), None)
    ask = item.get("ask")
    if answer in ("Once", "NotPay", "Still"):
        return out
    if ask == "stopped" and answer == "Stopped":
        return [e for i, e in enumerate(out) if i != at]
    if answer not in ("Stub", "Typed"):
        raise ValueError(f"{answer!r} does not answer a {ask!r} question about pay")
    e = out[at] if at is not None and ask == "changed" else {"payer": item.get("payer"), "every": item.get("every") or "month"}
    e["per"] = item.get("new")
    for p in PARTS + ("from",):
        e.pop(p, None)                               # the old stub said what the old pay was made of
    if answer == "Typed" and parts and any(parts.get(p) is not None for p in PARTS):
        st = {p: parts.get(p) for p in PARTS}
        if st["gross"] is not None and st["net"] is None:
            st["net"] = round(st["gross"] - sum(st[p] or 0 for p in DEDUCTIONS), 2)
        e.update(st, **{"from": "typed"})
    if at is None or ask != "changed":
        out.append(e)
    return out


ANSWERS = {"changed": ("Stub", "Typed", "Once"), "new": ("Stub", "Typed", "Once", "NotPay"),
           "stopped": ("Stopped", "Still")}
DEFAULT = {"changed": "Once", "new": "Once", "stopped": "Still"}


def stub_is(entry, stub):
    """Whether a stub is this payer's: the deposit is its net, to the cent."""
    return entry.get("per") is not None and abs(float(entry["per"]) - float(stub["net"])) <= 0.01


def stub_for(entries, stub):
    """The plan's `pay` with a stub that arrived in an import written in: on the entry it is the
    stub of (stub_is). The list unchanged when none is."""
    out = [dict(e) for e in entries or []]
    for e in out:
        if stub_is(e, stub):
            for p in PARTS:
                e[p] = stub.get(p)
            e["from"] = stub.get("from")
            e.pop("typed", None)                     # the parts are the stub's now, not the user's typing
            if stub.get("every") in EVERY:
                e["every"] = stub["every"]
            e["monthly"] = monthly(e["per"], e.get("every"))
            break
    return out


def month_of(entries):
    """Take-home a month from the plan's `pay`, and the note that says it."""
    found = [{"name": e.get("payer"), "per": e.get("per"), "every": e.get("every"),
              "monthly": monthly(e.get("per"), e.get("every"))} for e in entries or []]
    return total(found), said(found)
