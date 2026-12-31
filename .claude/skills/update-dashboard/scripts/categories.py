"""categories.py — the spending categories and their groups, defined once (FINANCE.md §3a).

Spending is money that leaves and buys nothing you still own, whatever paid it: a card, a debit
purchase, or chequing (rent, a bill, cash taken out, a bank fee, money sent to family). Every
category sits in one of two groups, and the group is what decides what it counts for:

- `bills`    — bills and housing. Since 1.0.7 a group no longer decides what is everyday: only
               a declared committed payment is kept out of it (fixed.py). The group stands for
               a committed flow that is one estimate across several bills, and orders and
               colours the categories.
- `everyday` — the rest.

Separately, a category can be spending that ends before FIRE (`NOT_IN_FIRE`, tuition by default):
it is counted like any other today and left out of the FIRE target.

The user may move a category to another group in `plan.json` `categoryGroups`; the page, the
import, the checkers and the setup all read the list from here. A subscription is not a category:
a charge that repeats is marked as such, whatever it bought (`recurring` below).

Every category has its own colour (DESIGN.md §3); Other is grey.
"""
import collections
import datetime, re

GROUPS = ("bills", "everyday")
NOT_IN_FIRE = ("Education",)

# key, label shown on the page, default group, colour token. The order is the stack's, bottom up,
# and it is the colour order: the first eight are the validated slots in their validated order
# (blue, orange, aqua, yellow, magenta, green, violet, red), so no two of them that touch in a
# stack are hard to tell apart; the six after them are further hues, told apart by the name that
# is always beside them; Other is grey and last (2026-10-29).
TABLE = [
    ("Grocery",       "Groceries",        "everyday", "--c-grocery"),
    ("Dining",        "Dining",           "everyday", "--c-dining"),
    ("Housing",       "Housing",          "bills",    "--c-housing"),
    ("Shopping",      "Shopping",         "everyday", "--c-shopping"),
    ("Transport",     "Transport",        "everyday", "--c-transport"),
    ("Software",      "Software & tools", "everyday", "--c-software"),
    ("Bills",         "Bills",            "bills",    "--c-bills"),
    ("Travel",        "Travel",           "everyday", "--c-travel"),
    ("Entertainment", "Entertainment",    "everyday", "--c-entertainment"),
    ("Health",        "Health",           "everyday", "--c-health"),
    ("Family",        "Family & gifts",   "everyday", "--c-family"),
    ("Cash",          "Cash",             "everyday", "--c-cash"),
    ("Fees",          "Fees & interest",  "everyday", "--c-fees"),
    ("Education",     "Education",        "everyday", "--c-education"),
    ("Other",         "Other",            "everyday", "--c-rest"),
]
CATEGORIES = [k for k, *_ in TABLE]

# What each category is called on a screen in each language (languages.py). The key stays English
# in the data (merchants.json, spending.csv, the page's constants); only what is shown changes.
# English is the TABLE's own name.
LABELS = {
    "zh": {"Grocery": "食品杂货", "Dining": "餐饮", "Housing": "住房", "Shopping": "购物", "Transport": "交通",
           "Software": "软件工具", "Bills": "账单", "Travel": "旅行", "Entertainment": "娱乐", "Health": "健康",
           "Family": "家人赠与", "Cash": "现金", "Fees": "手续费与利息", "Education": "教育", "Other": "其他"},
    "fr": {"Grocery": "Épicerie", "Dining": "Restaurants", "Housing": "Logement", "Shopping": "Achats",
           "Transport": "Transport", "Software": "Logiciels et outils", "Bills": "Factures", "Travel": "Voyages",
           "Entertainment": "Divertissement", "Health": "Santé", "Family": "Famille et cadeaux", "Cash": "Espèces",
           "Fees": "Frais et intérêts", "Education": "Éducation", "Other": "Autre"},
}


def label(key, lang="en"):
    """The category's name on screen in `lang`, else its English name."""
    own = (LABELS.get(lang) or {}).get(key)
    return own or next((n for k, n, *_ in TABLE if k == key), key)

# The seven categories before 2026-10-29, and where a row of each lands. Subscription has no
# single answer -- it was how a charge was paid, not what it bought -- so its rows are filed by
# merchant (the starter map, then Entertainment) by the migration, and asked.
OLD = {"Grocery": "Grocery", "Dining": "Dining", "Shopping": "Shopping", "Transport": "Transport",
       "Entertainment": "Entertainment", "Other": "Other", "Subscription": None}


def groups(plan):
    """{category: group}, the defaults with the user's own moves applied."""
    own = (plan or {}).get("categoryGroups") or {}
    return {k: (own.get(k) if own.get(k) in GROUPS else g) for k, _, g, _ in TABLE}


def not_in_fire(plan):
    """The categories that end before FIRE: the user's list in `plan.json`, or the default."""
    own = (plan or {}).get("notInFire")
    return list(NOT_IN_FIRE if own is None else own)


def page_table(plan):
    """What the page draws from: one entry per category, in this order; `n` the English name on
    screen and each other language's in `translations` (the page picks by its language, catName)."""
    g, off = groups(plan), not_in_fire(plan)
    tr = lambda k: {l: {"n": t[k]} for l, t in LABELS.items() if t.get(k)}
    return [{"k": k, "n": n, "translations": tr(k), "g": g[k], "c": f"var({c})", **({"noFire": True} if k in off else {})}
            for k, n, _, c in TABLE]


# ---------------------------------------------------------------- a charge that repeats
NOT_A_NAME = {"COM", "CA", "NET", "WWW", "INC", "LTD", "BILL"}
# A place is not part of a name: 'APPLE.COM/BILL TORONTO ON' is Apple.
PLACES = {"ON", "QC", "BC", "AB", "MB", "SK", "NS", "NB", "NL", "PE", "TORONTO", "OTTAWA", "MONTREAL",
          "VANCOUVER", "CALGARY", "EDMONTON", "WINNIPEG", "WATERLOO", "HALIFAX", "QUEBEC"}
# Not a subscription however regularly it comes: what a home costs, cash and a bank's own charges.
NEVER_RECURRING = {"Housing", "Cash", "Fees"}

# A bank's own charge says what it is: a line that names interest, a fee, an overdraft or NSF is
# Fees by this rule, without a merchant row. The import files by it and D6 accepts it, from here
# (2026-12-10: D6 warned on a card's "INTEREST ADJUSTMENT" the import itself had filed by it).
BANK_CHARGE = re.compile(r"\bINTEREST\b|\bFEES?\b|\bOVERDRAFT\b|\bNSF\b")


def bank_charge(key):
    """True when a merchant key is a bank's own charge, filed as Fees by rule (BANK_CHARGE)."""
    return bool(key and BANK_CHARGE.search(key.upper()))


def _brand(note):
    """The merchant of a spending row, without the statement tag, store numbers, web suffixes or
    a repeat of itself: 'NETFLIX.COM NETFLIX.COM' is NETFLIX, 'AMAZON PRIME MEMBER' is AMAZON
    PRIME and stays apart from an AMAZON.CA purchase."""
    s = re.sub(r"\s*\[[^\]]*\]\s*$", "", note or "").upper()
    s = re.sub(r"\((?:DEBIT|CHEQUING)\)", "", s)
    s = re.sub(r"^(SP|SQ|WL|TST|LS)[\s*\-]+", "", s)
    words = []
    for w in re.split(r"[^A-Z0-9]+", s):
        if w and w not in NOT_A_NAME and w not in PLACES and not re.search(r"\d", w) and (not words or words[-1] != w):
            words.append(w)
    return " ".join(words[:2])


def _monthly(ms, months):
    """At least `months` months, and hardly one missed between the first and the last."""
    if len(ms) < months:
        return False
    y0, m0 = map(int, ms[0].split("-")); y1, m1 = map(int, ms[-1].split("-"))
    span = (y1 - y0) * 12 + (m1 - m0) + 1
    return span - len(ms) <= max(1, span // 6)


def yearly(rows, brands=None, declared=()):
    """The merchants paid once a year: the ones the user said so of (merchants.json
    `every: "year"`, as `declared` brand names), and the ones whose charges come back eleven to
    thirteen months apart within a tenth of the amount, with nothing in between. A year's
    insurance or a card's annual fee is one large row in one month, which makes that month look
    unusual and the others cheap; months are compared with it spread over twelve (FINANCE.md §3a).
    Housing and cash are never one."""
    brands = brands or {}
    by = collections.defaultdict(list)
    for r in rows:
        a = float(r["amount"])
        if a > 0 and r.get("category") not in ("Housing", "Cash"):
            b = _brand(r["note"])
            by[brands.get(b, b)].append((datetime.date.fromisoformat(r["date"]), a))
    out = {b for b in declared if b in by}
    for b, xs in by.items():
        xs.sort()
        if len(xs) >= 2 and all(330 <= (q[0] - p[0]).days <= 400 and abs(q[1] - p[1]) <= 0.1 * p[1]
                                for p, q in zip(xs, xs[1:])):
            out.add(b)
    return out


def _risen(best, xs, same):
    """A plan's price after it changed (issue 185): `best` is (the months one price came back in, that
    price), `xs` every charge of the merchant as (date, amount). Where the price stops and another
    one is there in every month since, the plan costs that now, and those months are its as well.
    A single month since is enough only for a merchant that charges once a month: at a shop that
    also sells other things, one new amount is a purchase."""
    ms, price = best
    since = collections.defaultdict(list)
    for d, a in xs:
        if d[:7] > ms[-1]:
            since[d[:7]].append(a)
    if not since:
        return best
    each = collections.Counter(d[:7] for d, _ in xs)
    if len(since) < 2 and max(each.values()) > 1:
        return best
    newest = since[max(since)]
    now = [a for a in newest if all(any(same(x, a) for x in v) for v in since.values()) and price / 2 <= a <= price * 2]
    if not now:
        return best
    return ms + sorted(since), min(now, key=lambda a: abs(a - price))


def recurring(rows, brands=None, tolerance=0.03, months=3):
    """The merchants whose charges repeat. A subscription is a charge that repeats -- that is the
    whole definition -- so it is measured, never read off a merchant's name (2026-09-06: a shop
    called PUBLICATION was a notebook). A merchant repeats when one price comes back month after
    month to the cent (a $4.51 plan among other charges from the same store), or when the amount
    holds from one month to the next at least seven times in ten, within `tolerance` or fifty
    cents (a plan whose price went up once). A coffee bought once a month is neither: its amount
    moves.
    `brands` maps a merchant's name (as `brand_of` gives it) to the one the user gave several
    spellings of it, merchants.json `brand`.
    Returns {name: {"amount": the latest, "months": n, "last": date}}."""
    brands = brands or {}
    by = collections.defaultdict(list)
    for r in rows:
        a = float(r["amount"])
        if a > 0 and r.get("category") not in NEVER_RECURRING:
            b = _brand(r["note"])
            by[brands.get(b, b)].append((r["date"], a))
    near = lambda x, y: abs(x - y) <= max(0.5, tolerance * y)
    same = lambda x, y: abs(x - y) <= max(0.05, 0.01 * y)     # a plan's price, to the cent
    out = {}
    for b, xs in by.items():
        if not b:
            continue
        xs.sort()
        active = {d[:7] for d, _ in xs}
        best = None
        for _, a in xs:                                 # one price, month after month
            ms = sorted({d[:7] for d, x in xs if same(x, a)})
            # most of the months this merchant was paid at all: a shop visited often can hit
            # one amount three times by chance; a plan's price is there nearly every month
            if _monthly(ms, months) and len(ms) >= 0.6 * len(active) and (best is None or len(ms) > len(best[0])):
                best = (ms, [x for d, x in xs if same(x, a)][-1])
        if best:
            best = _risen(best, xs, same)
        if best is None:                                # or the amount held month to month
            per = {}
            for d, a in xs:
                per.setdefault(d[:7], a)
            ms = sorted(per)
            held = sum(1 for p, q in zip(ms, ms[1:]) if near(per[q], per[p]))
            if _monthly(ms, months) and held >= 0.7 * (len(ms) - 1):
                best = (ms, per[ms[-1]])
        if best:
            out[b] = {"amount": round(best[1], 2), "months": len(best[0]), "last": xs[-1][0]}
    return out


def brand_of(note):
    return _brand(note)
