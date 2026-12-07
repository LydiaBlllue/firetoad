"""money.py — the home currency, the table of exchange rates, and the one way an amount in
another currency becomes the home currency's (schema 22).

Every amount in findata/ carries its currency. The owner declares one home currency
(profile.json `home`), and every total the page adds across currencies is in it. What one unit
of another currency is worth in the home currency, day by day, is one table:

    findata/ledgers/rates.json
    {"per": "CAD",                       the home currency every rate is expressed in
     "asof": "2026-12-06",               the day the table was last brought up to date
     "sources": {"boc": "...", ...},     what each source word means
     "rates": {"USD": [["2026-12-04", 1.4213, "boc"], ...]}}

A rate is a fact about the world, so the table sits with the facts and is only added to:
rates.py fetches the Bank of Canada's daily rate at each import and when the app opens; a
currency the bank does not publish is typed by the owner (`owner`); a rate taken from the
broker's export at setup (`broker`) only stands in until the bank's arrive.

Which day's rate an amount takes is the caller's to say: a balance its as-of day, a flow the day
it moved. The rate for a day is the newest one on or before it (the bank publishes none on a
weekend). Before a currency's first rate there is none, and None is returned, never 1: a
missing rate is said, not guessed (D9).

Until 22 there were three of these: fx.json (one US-dollar rate, the broker's), foreign.json's
`cadPerUnit` (one other currency, typed) and prices.json's `usdcad` (the bank's, for the
Performance page only). tools/migrate_21to22.py folds them into this table.
"""
import csv
import datetime
import json
import os

import layout

RANK = {"boc": 0, "owner": 1, "broker": 2}     # on one day, the bank's rate wins
SOURCES = {
    "boc": "Bank of Canada, daily average rate",
    "owner": "Typed by the owner",
    "broker": "The broker's own rate from its activities export, spread included — "
              "stands in until the Bank of Canada's rate is fetched",
}


def home(profile):
    """The home currency profile.json declares. Since schema 22 every workspace has one."""
    return profile["home"]


def empty(cur):
    return {"note": "One rate a day for each currency the workspace holds, in the home currency. "
                    "Added to by rates.py; never edited by hand except to type a rate the bank "
                    "does not publish (source owner).",
            "per": cur, "asof": None, "sources": dict(SOURCES), "rates": {}}


def read(root):
    """The table as stored, or an empty one in the workspace's home currency."""
    p = layout.path(root, "rates.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return empty(home(json.load(open(layout.path(root, "profile.json"), encoding="utf-8"))))


def dumps(doc):
    """The table as text: one rate a line, so a year of four currencies stays a file a person
    can read and a diff can show."""
    head = [f" {json.dumps(k)}: {json.dumps(doc[k], ensure_ascii=False)}," for k in doc if k != "rates"]
    curs = sorted(doc.get("rates") or {})
    body = ",".join(f'\n  {json.dumps(c)}: [\n   ' + ",\n   ".join(json.dumps(p) for p in doc["rates"][c]) + "\n  ]"
                    for c in curs)
    return "{\n" + "\n".join(head) + '\n "rates": {' + body + ("\n }" if curs else "}") + "\n}\n"


def write(root, doc):
    p = layout.path(root, "rates.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(dumps(doc))
    os.replace(tmp, p)


def add(doc, cur, points):
    """Merge [[day, rate, source]] into the table: one point a day, the better source kept
    (RANK). Returns how many points changed."""
    have = {p[0]: p for p in doc.setdefault("rates", {}).get(cur, [])}
    n = 0
    for day, v, src in points:
        old = have.get(day)
        if old is None or (RANK.get(src, 9) < RANK.get(old[2], 9)) or \
                (old[2] == src and abs(old[1] - v) > 1e-9):
            have[day] = [day, v, src]
            n += 1
    doc["rates"][cur] = [have[d] for d in sorted(have)]
    return n


class Rates:
    """Lookups into one table. `at(cur, day)` → (rate, day of the rate, source), or None."""

    def __init__(self, doc, home_cur):
        self.home = home_cur
        self.doc = doc
        if doc.get("per") not in (None, home_cur):
            raise ValueError(f"rates.json is in {doc.get('per')} but the home currency is {home_cur}")
        self.series = {c: pts for c, pts in (doc.get("rates") or {}).items() if pts}

    def at(self, cur, day=None):
        if not cur or cur == self.home:
            return (1.0, None, "home")
        pts = self.series.get(cur)
        if not pts:
            return None
        if day is None:
            return (pts[-1][1], pts[-1][0], pts[-1][2])
        lo, hi = 0, len(pts)                   # the newest point on or before the day
        while lo < hi:
            mid = (lo + hi) // 2
            if pts[mid][0] <= day:
                lo = mid + 1
            else:
                hi = mid
        if not lo:
            return None
        p = pts[lo - 1]
        return (p[1], p[0], p[2])

    def rate(self, cur, day=None):
        p = self.at(cur, day)
        return p[0] if p else None

    def to_home(self, amount, cur, day=None):
        r = self.rate(cur, day)
        return None if r is None else amount * r

    def currencies(self):
        return sorted(self.series)


def load(root, profile=None):
    prof = profile or json.load(open(layout.path(root, "profile.json"), encoding="utf-8"))
    return Rates(read(root), home(prof))


# ---------------------------------------------------------------- which currencies, since when
def _rows(root, name):
    p = layout.path(root, name)
    return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []


def _json(root, name):
    p = layout.path(root, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def held(root):
    """{currency: earliest day an amount in it moved, or None} for every currency other than the
    home one that the workspace holds or records: a register row, a bank balance, a position, a
    broker activity, a purchase, a reward, a gift into the broker, the money abroad."""
    prof = _json(root, "profile.json")
    hc = prof.get("home")
    out = {}

    def see(cur, day=None):
        if not cur or cur == hc:
            return
        if cur not in out or (day and (out[cur] is None or day < out[cur])):
            out[cur] = day or out.get(cur)
    for a in _json(root, "accounts.json").get("accounts", []):
        see(a.get("cur"))
    banks = _json(root, "banks.json")
    for x in banks.get("assets", []) + banks.get("debts", []):
        see(x.get("currency"))
    for r in _rows(root, "holdings_latest.csv"):
        see(r.get("Market Value Currency"))
    for r in _rows(root, "ws_activities.csv"):
        see(r.get("currency"), r.get("effective_date"))
    for name in ("spending.csv", "rewards.csv"):
        for r in _rows(root, name):
            see(r.get("currency"), r.get("date"))
    for g in _json(root, "plan.json").get("brokerGifts", []):
        see(g.get("currency"), g.get("date"))
    fj = _json(root, "foreign.json")
    if fj.get("currency") and fj.get("accounts"):
        see(fj["currency"])
    return out


def needed(root, today):
    """{currency: the first day a rate is needed} — what rates.py keeps the table filled for.
    A currency held is needed from the first day an amount in it moved (a week before, so a
    weekend has its Friday), or the last week when only a balance is held; the benchmark's
    currency from a week before the first portfolio snapshot, as far back as the Performance
    page reaches."""
    week = datetime.timedelta(days=7)
    out = {}
    for cur, day in held(root).items():
        out[cur] = (datetime.date.fromisoformat(day) - week) if day else (today - week)
    bench = (_json(root, "prices.json").get("benchmark") or {})
    bc = bench.get("currency")
    snaps = _json(root, "investment_history.json").get("snapshots", [])
    hc = _json(root, "profile.json").get("home")
    if bc and bc != hc and snaps and (_json(root, "rules.json").get("benchmark") or {}).get("symbol") == bench.get("symbol"):
        first = datetime.date.fromisoformat(min(h["date"] for h in snaps)) - week
        out[bc] = min(out.get(bc, first), first)
    return out


# ---------------------------------------------------------------- the copies a rate moves
def holdings_balances(root, rt=None, day=None):
    """{account number: value in the home currency} from the holdings export, each position at
    the rate of `day` (default: the newest). A position in a currency with no rate yet is left
    out (D9 names the currency). The register's balance for every account the export values is
    a copy of this (update.py writes it, rates.py re-writes it when a rate moves, D14 holds it)."""
    rt = rt or load(root)
    out = {}
    for r in _rows(root, "holdings_latest.csv"):
        n, mv = r.get("Account Number"), r.get("Market Value")
        if not n or not mv:
            continue
        v = rt.to_home(float(mv), r.get("Market Value Currency") or rt.home, day)
        if v is not None:
            out[n] = out.get(n, 0.0) + v
    return out


def rates_day(rt, currencies, day):
    """The newest day among the rates `day` takes for these currencies — what the page's
    figures were valued at, kept in each investment snapshot so D11 can tell a rate that moved
    since the update from a page that disagrees with it. None when no currency needs a rate."""
    days = [p[1] for p in (rt.at(c, day) for c in currencies) if p and p[1]]
    return max(days) if days else None
