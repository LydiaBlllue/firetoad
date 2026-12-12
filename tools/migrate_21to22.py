#!/usr/bin/env python3
"""migrate_21to22.py — move a workspace from findata schema 21 to 22.

    python3 tools/migrate_21to22.py <workspace>

What changed in 22 (the multi-currency plan): a home currency, and one table of
exchange rates in place of three. Until 21 a US-dollar amount was valued at fx.json's one rate
(the broker's, spread included), the money abroad at foreign.json's `cadPerUnit` (typed at
setup), and the Performance page converted its benchmark at prices.json's `usdcad` (the Bank of
Canada's, by day). Now:

  - profile.json gains `home` — "CAD", the only home currency the tool has a rate source for;
  - findata/ledgers/rates.json holds every rate, by currency and day, with its source
    (money.py): prices.json's `usdcad` as the bank's (`boc`); fx.json's rate and its history as
    the broker's (`broker`), only for a workspace the bank's series does not reach, since the
    bank's rate is the one that values (the maintainer, 2026-12-06); foreign.json's `cadPerUnit` as
    the user's (`owner`), dated by foreign.json's `asof`;
  - fx.json is removed, prices.json loses `usdcad`, foreign.json loses `cadPerUnit`;
  - a broker activities document's `reconcile` no longer says to refresh fx.json;
  - the register's copy of each holdings balance is re-valued at the rate that values now.

The bank's rates for every currency held are fetched at the next import or the next time the app
opens (rates.py), which values net worth at the bank's rate from then on. Safe to run twice: a
workspace already at 22 is left alone.
"""
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402
import money  # noqa: E402
import rates  # noqa: E402
from clock import clock  # noqa: E402

OLD_RECONCILE = "also refresh fx.json from the 'FX Rate:' rows"


def dump(path, obj):
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")


def jload(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = json.load(open(pp, encoding="utf-8"))
    have = int(prof.get("schema", 2))
    if have >= 22:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 21:
        print(f"findata/ is schema {have}; this script only moves 21 → 22 (run tools/migrate.py)"); return 2

    home = prof.get("home") or "CAD"
    blank = prof.get("blank") and not os.path.exists(layout.path(ws, "accounts.json"))
    rp = layout.path(ws, "rates.json")
    doc = jload(rp) or money.empty(home)
    said = []

    # Everything is read and the table made first; rates.json is written before any old file
    # loses its rate, so a step that stops part-way never takes a rate with it.
    prp, fp, gp, ap = (layout.path(ws, n) for n in ("prices.json", "fx.json", "foreign.json", "accounts.json"))
    prices, fx, fgn, reg = jload(prp), jload(fp), jload(gp), jload(ap)
    day0 = clock(ws)[0].isoformat()

    if prices and "usdcad" in prices:
        pts = [[d, float(v), "boc"] for d, v in prices.get("usdcad") or []]
        if pts:
            money.add(doc, "USD", pts)
            doc["asof"] = prices.get("asof") or pts[-1][0]
            said.append(f"USD: {len(pts)} Bank of Canada rate(s) from prices.json, {pts[0][0]} → {pts[-1][0]}")

    if fx:
        if not doc.get("rates", {}).get("USD"):
            pts = [[h["asof"], float(h["usd_cad"]), "broker"] for h in fx.get("history", [])
                   if h.get("asof") and h.get("usd_cad")]
            if fx.get("asof") and fx.get("usd_cad"):
                pts.append([fx["asof"], float(fx["usd_cad"]), "broker"])
            if pts:
                money.add(doc, "USD", pts)
                said.append(f"USD: {len(pts)} broker rate(s) from fx.json, until the bank's are fetched")
        else:
            said.append("USD: fx.json's broker rate set aside — the bank's rates value from now on")

    if fgn and "cadPerUnit" in fgn:
        cur, per = fgn.get("currency"), fgn.get("cadPerUnit")
        if cur and per and cur != home:
            on = fgn.get("asof") or (prices or {}).get("asof") or day0   # a rate needs a day
            money.add(doc, cur, [[on, float(per), "owner"]])
            said.append(f"{cur}: the typed rate {per} from foreign.json, dated {on}")

    prof["home"] = home               # first: the re-valuation below reads it
    dump(pp, prof)
    if not blank:                     # a folder nobody has set up has no ledgers to put it in
        money.write(ws, doc)

    # only now do the old places lose their rates
    if prices and "usdcad" in prices:
        prices.pop("usdcad")
        (prices.get("source") or {}).pop("usdcad", None)
        json.dump(prices, open(prp, "w", encoding="utf-8"), indent=1)
        open(prp, "a", encoding="utf-8").write("\n")
    if fgn and "cadPerUnit" in fgn:
        fgn.pop("cadPerUnit")
        dump(gp, fgn)
    if reg:
        n = 0
        for d in reg.get("documents", []):
            if d.get("reconcile") == OLD_RECONCILE:
                d["reconcile"], n = "new rows are added", n + 1
        if n:
            dump(ap, reg)
            said.append(f"accounts.json: {n} document(s) no longer told to refresh fx.json")
    if fx is not None:
        os.remove(fp)

    if not blank:
        # the register's copy of a balance held in another currency, at the rate that values now
        if rates.copy_holdings(ws, day0):
            said.append("accounts.json: holdings balances in another currency re-valued at the new rate")
    print(f"→ rates.json: {sum(len(v) for v in doc.get('rates', {}).values())} rate(s)"
          + ("" if not blank else " (not written: the folder is not set up)"))
    for s in said:
        print(f"    {s}")
    prof["schema"] = 22
    dump(pp, prof)
    print(f"→ profile.json: home {home}, schema 22")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
