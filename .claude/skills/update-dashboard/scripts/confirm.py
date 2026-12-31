"""confirm.py — every open question from the imports, in one table, answered at once.

A first import asks about every merchant it has not seen. One question at a time was 104
questions for the first person to set this up, and they gave up and asked why nothing was sorted
(2026-10-28). The starter map now files a common chain under its category by itself;
this puts what is left in one numbered table, so the user can say "all fine" or "3 is Shopping,
the rest are fine" in one breath.

    python3 .claude/skills/update-dashboard/scripts/confirm.py .                  # the table
    python3 .claude/skills/update-dashboard/scripts/confirm.py . --write --ok     # all as filed
    python3 .claude/skills/update-dashboard/scripts/confirm.py . --write --ok --set 3=Shopping   # some changed
    python3 .claude/skills/update-dashboard/scripts/confirm.py . --write --ok --set "AMZN MKTP=Shopping"

`--set` takes a row number or a merchant and a category (its key or its name: Family or "Family &
gifts"); `--ok` confirms every other open item as it was filed, or, where the item carries a
suggestion (the move to fifteen categories left some merchants in a category that fits them
less well), as suggested. A merchant's answer lands in
merchants.json and in every spending.csv row of that merchant, and the item is closed in
decisions.json (`answer`, `resolved`). A transfer sent to someone nobody named can be answered
with a category too -- money to family, rent -- and is then written to spending.csv as well
(FINANCE.md §3a). Money that came in from no named sender is answered with what it was (Pay, Family or gift, Other
income, Own money, Paid back) and its ledger row is retyped; a same-size e-Transfer that came in month after
month is suggested as Pay. A file is confirmed only as it was assumed. Then the page is rebuilt.
"""
import argparse, csv, datetime, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "workspace-checks", "scripts"))
from check_data import merchant_key  # noqa: E402  the one definition
import categories  # noqa: E402
import jlock  # noqa: E402  one writer at a time, both doors
import recall  # noqa: E402  what helps a person remember a charge
import verbs  # noqa: E402
import afterwrite  # noqa: E402  what follows every write
from update import jload, jsave, csv_rows, sender_of, income_flow  # noqa: E402
import pay  # noqa: E402  the plan's pay, after a question about it (pay.py)
import loans  # noqa: E402  money lent, and what is still owed on it

SEEN = re.compile(r"^(.*?), seen for the first time\.")
# what money coming in from no named sender can be: the ledger type, and how it is said
# what a missing statement can be answered with (1.4.0, R6): it will be downloaded — the gap
# stays listed among the statements to fetch until it arrives, and the next import asks again
# (update.plan_gaps) — or it cannot be had, and both stop. Either way its months stay out of comparisons until the statement is filed.
STATEMENT = {"Download": "download", "Unavailable": "unavailable"}
INCOMING = {"Payroll": "Pay", "Gift": "Family or gift", "Other": "Other income", "Transfer": "Own money", "Repayment": "Paid back"}


def lend(root, row, who):
    """Money out lent to `who`: its ledger row is typed Lent and labelled with the name, and the
    borrower's loan is found by that name or made — owed nothing the day before, so what is owed
    is read from the ledgers, this row first (loans.outstanding). Every loan's balance copy is
    then derived again, as the import does (D23). Returns 1 when the row was retyped."""
    fd = lambda n: layout.path(root, n)
    lp, hit = fd(row["ledger"]), 0
    rows = csv_rows(lp)
    for r in rows:
        if (r.get("date") == row["date"] and abs(float(r["amount"]) + float(row["amount"])) < 0.005
                and (not row.get("statement") or r.get("statement") == row["statement"])):
            r["type"], r["label"] = LENT, f"Lent to {who}"
            hit = 1
            break
    if hit:
        with open(lp, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    reg = jload(fd("accounts.json"), {})
    accts = reg.setdefault("accounts", [])
    same = lambda a: who.casefold() in [str(x).casefold() for x in [a.get("name")] + list(a.get("names") or [])]
    if not any(loans.is_loan(a) and same(a) for a in accts):
        day = (datetime.date.fromisoformat(row["date"]) - datetime.timedelta(days=1)).isoformat()
        keys, base = {a.get("key") for a in accts}, "loan-" + (re.sub(r"[^a-z0-9]+", "-", who.lower()).strip("-") or "lent")
        key, n = base, 2
        while key in keys:
            key, n = f"{base}-{n}", n + 1
        accts.append({"key": key, "inst": "Owed to you", "id": "—", "name": who, "kind": "Lent",
                      "cur": row.get("cur") or "CAD", "balance": 0.0, "asof": day, "src": None,
                      "side": "asset", "role": "owed", "reach": "lent", "value": "stated", "ledger": None,
                      "feeds": "", "agreed": {"amount": 0.0, "asof": day}, "names": [who]})
    ledgers = [r for a in accts if a.get("ledger") and os.path.exists(fd(a["ledger"])) for r in csv_rows(fd(a["ledger"]))]
    for a in accts:
        if loans.is_loan(a) and (a.get("agreed") or {}).get("asof"):
            o = loans.outstanding(a, ledgers)
            a["balance"], a["asof"] = o["owed"], max([o["since"]] + [r["date"] for r in o["rows"]])
    jsave(fd("accounts.json"), reg)
    return hit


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


def _file_merchant(k, ans, table, merchants, spend):
    """One merchant into one category: its merchants.json entry and every spending row of it
    (a refund follows what it refunds — "ANNUAL FEE REBATE" is the annual fee's). Returns how
    many rows moved."""
    changed = 0
    if k in table:
        table[k]["category"] = ans
    else:
        e = {"match": k, "category": ans}
        merchants.setdefault("merchants", []).append(e)
        table[k] = e
    for r in spend:
        rk = merchant_key(r["note"])
        mine = rk == k or (k and float(r["amount"]) < 0 and rk.startswith(k + " "))
        if mine and r["category"] != ans:
            r["category"] = ans; changed += 1
    return changed


OWN = "Transfer"     # the answer "my own money, moved" to a transfer out: it stays a transfer
# "I do not know what this was" is an answer (2026-11-15: "I cannot remember where this
# money went"). A merchant is filed Other and marked so in merchants.json, so it is not asked
# again and can be counted; a transfer or money in stays as the import typed it. Either way the
# question is closed.
# Money sent with no name on it is asked before the page says "that is enough" when it is big
# or when it repeats: a rent paid by e-Transfer left as a transfer is spending that is not
# counted, month after month, and that matters more than every small merchant together
# (2026-11-15). Small and seen once, it waits with the small merchants.
ASK_FIRST = 500
UNSURE = "Not sure"
# the answer "I lent it" to a transfer out (2026-12-10: $25,000 lent to someone had no answer:
# own account, spent or not sure all left net worth short). "Lent|<who>": the ledger row is typed
# Lent and the borrower's loan is the register's row for them, made the first time (loans.py)
LENT = "Lent"
LENT_SAID = ("lent", "lent it", "loan", "借给别人", "借出")
UNSURE_SAID = ("not sure", "unsure", "i don't know", "i do not know", "不确定", "不知道")


def _recall(d, k, spend, ledgers):
    """What the rows say about one open item, for the user's memory (recall.py): a merchant's
    charges with their weekdays, its rhythm and what else was paid those days; for money moved,
    what else moved in that account that day and whether another account shows the other end."""
    if d.get("kind") == "merchant" and k:
        mine = lambda r: merchant_key(r["note"]) == k
        ch = recall.charges(spend, mine)
        return {"rows": ch[-12:], "n": len(ch), "rhythm": recall.rhythm(ch),
                "sameDays": recall.same_days(spend, ch, mine, lambda r: merchant_key(r["note"]))}
    row = d.get("row") or d.get("credit")
    if d.get("kind") == "transfer" and row and row.get("ledger"):
        amt = float(row["amount"])
        out = bool(d.get("row"))                       # money out is stored without its sign
        return {"rows": [{"d": row["date"], "a": round(abs(amt), 2), "w": recall.weekday(row["date"])}], "n": 1,
                "sameDay": recall.ledger_day(ledgers.get(row["ledger"], []), row["date"], skip=amt),
                "match": recall.counterpart(ledgers, row["date"], -abs(amt) if out else abs(amt), row["ledger"]),
                "ledger": row["ledger"]}
    return None


def _same_question(d):
    """Money moved with no name on it, the same amount through the same account, is one
    question however many times it happened."""
    row = d.get("row") or d.get("credit")
    f = d.get("facts") or {}
    if d.get("kind") != "transfer" or not row or not row.get("ledger") or f.get("other") or f.get("to") or f.get("sender") or d.get("sender"):
        return None
    return ("out" if d.get("row") else "in", row["ledger"], round(abs(float(row["amount"])), 2))


def remember_own_account(root, other, today):
    """An account elsewhere the user said is their own, kept by the number the statement prints
    for it (register/senders.json `ownAccounts`): the next transfer to or from it is typed and
    not asked. Said once, for every month after."""
    other = str(other or "").strip()
    if not other:
        return False
    p = layout.path(os.path.abspath(root), "senders.json")
    sj = jload(p, {}) or {}
    rows = sj.setdefault("ownAccounts", [])
    if not any(str(x.get("match")) == other for x in rows):
        rows.append({"match": other, "asof": today})
        jsave(p, sj)
    return True


def remember_sender(root, who, t, today):
    """A named sender's answer, kept as their rule in register/senders.json, so the next
    e-Transfer from them is typed and not asked (the rule the user used to keep in prose).
    A statement that prints no name (BMO) leaves nothing to remember."""
    who = (who or "").strip().upper()
    if not who or t not in INCOMING:
        return False
    p = layout.path(os.path.abspath(root), "senders.json")
    sj = jload(p, {}) or {}
    sj.setdefault("note", "Who sends you money and what it is, answered once: `match` is the name as the statement prints it, "
                          "`type` one of Payroll / Gift / Other / Transfer / Repayment. The import types the next "
                          "e-Transfer from them by this and does not ask; change a line to change your mind.")
    rows = sj.setdefault("senders", [])
    for s in rows:
        if s.get("match", "").upper() == who:
            s["type"], s["asof"] = t, today
            break
    else:
        rows.append({"match": who, "type": t, "asof": today})
    jsave(p, sj)
    return True


def refile(root, match, category, write=False, say=None, note=None):
    """A merchant filed again (verbs.py): the user changed their mind, or the first filing was
    wrong. merchants.json and every row of it follow; the page is rebuilt. Without write it is a
    look: what would move, and from which categories — the dashboard's Spending page shows it
    before the user confirms (2026-12-16), as Accounts shows what closing an account would do.

    `note` is one purchase's text as the page has it: the merchant is worked out from it here
    (merchant_key), so no page has to know how. A merchant the starter map filed is not in
    merchants.json yet; filed by the user, it is added. Only a merchant with no purchase is
    refused."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    fd = lambda n: layout.path(root, n)
    if note is not None:
        match = merchant_key(str(note))
    res = {"match": match, "category": None, "changed": 0, "written": False,
           "rows": 0, "total": 0.0, "now": None, "amount": 0.0, "moves": {}}
    cat = next((k for k, n, *_ in categories.TABLE if str(category).lower() in (k.lower(), n.lower())), None)
    if cat is None:
        emit(f"  ✗ the category has to be one of {', '.join(categories.CATEGORIES)}")
        return verbs.result(res, 1, lines)
    res["category"] = cat
    merchants_ = jload(fd("merchants.json"), {"merchants": []})
    table = {e["match"]: e for e in merchants_.get("merchants", [])}
    spend = csv_rows(fd("spending.csv"))
    mine = [r for r in spend if merchant_key(r["note"]) == match]
    if not mine and match not in table:
        emit(f"  ✗ {match!r} is no merchant anything was bought from")
        return verbs.result(res, 1, lines)
    res["rows"] = len(mine)
    res["total"] = round(sum(float(r["amount"]) for r in mine), 2)
    res["now"] = (table.get(match) or {}).get("category") or (max({r["category"] for r in mine}, key=[r["category"] for r in mine].count) if mine else None)
    for r in spend:                                     # what moves: the rows _file_merchant changes, before it does
        rk = merchant_key(r["note"])
        if (rk == match or (match and float(r["amount"]) < 0 and rk.startswith(match + " "))) and r["category"] != cat:
            res["moves"][r["category"]] = round(res["moves"].get(r["category"], 0.0) + float(r["amount"]), 2)
    res["amount"] = round(sum(res["moves"].values()), 2)
    n = _file_merchant(match, cat, table, merchants_, spend)
    res["changed"] = n
    emit(f"=== refile — {match} → {cat}: {n} purchase(s) move, {res['amount']:,.2f} ===")
    if not write:
        emit("  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)
    jsave(fd("merchants.json"), merchants_)
    with open(fd("spending.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"])
        w.writeheader(); w.writerows(spend)
    res["written"] = True
    return verbs.result(res, afterwrite.run(root, res, emit), lines)


def run(root, write=False, ok=False, sets=(), say=None, rebuild=True):
    """The table of open items, the answers checked, and — with write — applied (verbs.py).
    `sets` are the `--set` strings: a row number, a merchant, or `key:<key_of>`, then
    `=answer`. Returns rc, lines, `items` (the table rows, each with its `key`), `bad` (what was
    refused), `closed` and `changed` (how many items and purchases moved). `rebuild` false is the
    import's own call, inside its write: the import rebuilds the page once, at its end."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    fd = lambda n: layout.path(root, n)
    res = {"items": [], "bad": [], "closed": 0, "changed": 0}

    dec = jload(fd("decisions.json"), {"decisions": []})
    items = [d for d in dec.get("decisions", []) if d.get("status") == "open"]
    if not items:
        emit("Nothing is waiting to be confirmed.")
        return verbs.result(res, 0, lines)
    merchants = jload(fd("merchants.json"), {"merchants": []})
    table = {e["match"]: e for e in merchants.get("merchants", [])}
    spend = csv_rows(fd("spending.csv"))
    count, total = {}, {}
    for r in spend:
        if float(r["amount"]) > 0:
            k = merchant_key(r["note"])
            count[k] = count.get(k, 0) + 1
            total[k] = round(total.get(k, 0.0) + float(r["amount"]), 2)
    # what the whole of spending and its Other come to: the panel shows how much each answer moves
    spend_total = round(sum(float(r["amount"]) for r in spend if float(r["amount"]) > 0), 2)
    other_total = round(sum(float(r["amount"]) for r in spend if float(r["amount"]) > 0 and r.get("category") == "Other"), 2)
    res.update(spendTotal=spend_total, otherTotal=other_total)
    # for the panel: how often the user uses each category (the order of its buttons — never the
    # merchant's name), what the open merchants come to (the share still to sort), and what was
    # answered "not sure"
    use = {}
    for r in spend:
        if float(r["amount"]) > 0 and r.get("category") != "Other":
            use[r["category"]] = use.get(r["category"], 0) + 1
    unsure = [e["match"] for e in merchants.get("merchants", []) if e.get("unsure")]
    res.update(catUse=use, unsure={"n": len(unsure), "total": round(sum(total.get(k, 0) for k in unsure), 2)},
               openOther=round(sum(total.get(merchant_of(d), 0) for d in items if d.get("kind") == "merchant"), 2))
    reg = jload(fd("accounts.json"), {"accounts": []})
    ledgers = {a["ledger"]: csv_rows(fd(a["ledger"])) for a in reg.get("accounts", []) if a.get("ledger")}
    # merchants paid from a bank account rather than a card: a bank often prints only "BILL PMT"
    bank_tags = {a.get("spendTag") for a in reg.get("accounts", []) if a.get("ledger") and a.get("spendTag")}
    from_bank = {merchant_key(r["note"]) for r in spend
                 if (m := re.search(r"\[([A-Za-z]+\d+)/\d{8}\]", r["note"])) and m.group(1) in bank_tags}
    ledger_name = {a["ledger"]: (a.get("label") or f"{a.get('inst', '')} {a.get('name', '')}".strip()) for a in reg.get("accounts", []) if a.get("ledger")}
    same = recall.groups(items, _same_question)
    group_of = {id(d): "g%d" % n for n, members in enumerate(same.values()) for d in members}

    # Questions about money first, then merchants by how often they appear: the first rows settle the most.
    items.sort(key=lambda d: count.get(merchant_of(d), 0) * -1 if d.get("kind") == "merchant" else -10 ** 6)
    keys = keys_of(items)

    emit(f"=== to confirm — {len(items)} item(s) ===")
    emit(f"  {'#':>3}  {'what':<38} {'filed as':<14} {'suggested':<14} {'seen':>4}  why")
    for i, d in enumerate(items, 1):
        k = merchant_of(d) if d.get("kind") == "merchant" else None
        what = k or d.get("what", "")
        w = d.get("what") or ""
        why = "starter map" if "starter map" in w else "was Subscription" if "no longer a category" in w \
            else "same amount each month" if d.get("credit") and d.get("suggest") \
            else "fits better" if d.get("suggest") else ("first time" if k else d.get("kind", ""))
        emit(f"  {i:>3}  {what[:38]:<38} {str(d.get('default'))[:14]:<14} {str(d.get('suggest') or '')[:14]:<14} "
             f"{count.get(k, '') if k else '':>4}  {why}")
        # the one category other entries with the same first word carry, if one: the user's own
        # earlier answer for the brand, offered first (update.categorise's "brand" rule, for the panel)
        first = k.split()[0] if k else ""
        kin = {e["category"] for kk, e in table.items() if first and kk.split()[0] == first and kk != k}
        res["items"].append({"n": i, "key": keys[i - 1], "kind": d.get("kind"), "what": what, "default": d.get("default"),
                             "suggest": d.get("suggest"), "seen": count.get(k, 0) if k else None, "why": why,
                             # what the item can be answered with (the panel's pills, local-app/panel.py):
                             # money in from no named sender, or a transfer out that may be spending
                             "credit": bool(d.get("credit")), "spent": bool(d.get("row")),
                             "suggestBy": d.get("suggestBy"), "aiAsked": d.get("aiAsked"),
                             "amount": total.get(k) if k else None, "brand": kin.pop() if len(kin) == 1 else None,
                             "facts": d.get("facts"), "source": d.get("source"),
                             "bank": bool(k and k in from_bank),
                             "recall": _recall(d, k, spend, ledgers), "group": group_of.get(id(d))})
        rc = res["items"][-1]["recall"]
        # money out only: that is where uncounted spending hides. Money in with no name waits.
        res["items"][-1]["first"] = bool(d.get("kind") == "transfer" and d.get("row") and rc and rc.get("rows")
                                         and (group_of.get(id(d)) or rc["rows"][0]["a"] >= ASK_FIRST))
        if rc and rc.get("match"):
            rc["match"]["name"] = ledger_name.get(rc["match"]["ledger"], rc["match"]["ledger"])

    # what the user said
    want, bad, brand_of, typed_pay, lent_to = {}, res["bad"], {}, {}, {}
    for s in sets:
        if "=" not in s:
            bad.append(f"--set {s!r}: write it as N=Category or MERCHANT=Category"); continue
        who, said = (x.strip() for x in s.rsplit("=", 1))
        # "Bills|Fido": a category, and who a bank's bill payment went to (1.0.7:
        # "TELEPHONE PMT" never matched the Fido charges on the card, so no subscription was seen)
        said, _, paid_to = said.partition("|")
        said, paid_to = said.strip(), paid_to.strip()
        cat = next((k for k, n, *_ in categories.TABLE if said.lower() in (k.lower(), n.lower())), None)
        if who.startswith("key:"):
            idx = keys.index(who[4:]) if who[4:] in keys else None
        else:
            idx = int(who) - 1 if who.isdigit() else next((i for i, d in enumerate(items) if merchant_of(d) == who.upper()), None)
        if idx is not None and 0 <= idx < len(items) and items[idx].get("kind") == "pay":
            # pay that changed, a new payer or one that stopped (pay.drift): one of its answers;
            # "Typed|gross:2900;cpp:165" carries the figures typed
            ask = (items[idx].get("facts") or {}).get("ask")
            ch = next((c for c in pay.ANSWERS.get(ask, ()) if c.lower() == said.lower()), None)
            if ch is None:
                bad.append(f"--set {s!r}: #{idx + 1} is a question about pay; say {' or '.join(pay.ANSWERS.get(ask, ()))}")
                continue
            want[idx] = ch
            if ch == "Typed":
                got = {}
                for part in paid_to.split(";"):
                    k, _, v = part.partition(":")
                    try:
                        if k.strip() in pay.PARTS and v.strip():
                            got[k.strip()] = round(float(v.replace(",", "").strip()), 2)
                    except ValueError:
                        bad.append(f"--set {s!r}: {part!r} is not a figure")
                typed_pay[idx] = got
            continue
        if idx is not None and 0 <= idx < len(items) and said.lower() in UNSURE_SAID:
            if items[idx].get("kind") in ("merchant", "transfer"):
                want[idx] = UNSURE
            else:
                bad.append(f"--set {s!r}: #{idx + 1} is answered yes or no")
            continue
        if idx is not None and 0 <= idx < len(items) and items[idx].get("kind") == "statement":
            said0 = said.lower().replace("'", "").replace("’", "")
            st = ("Unavailable" if said0 in ("unavailable", "cant get it", "cannot be had")
                  else "Download" if said0 in ("download", "ill download it") else None)
            if st is None:
                bad.append(f"--set {s!r}: #{idx + 1} is a missing statement; say download or unavailable")
            else:
                want[idx] = st
            continue
        if idx is not None and 0 <= idx < len(items) and items[idx].get("kind") == "fire":
            # the FIRE goal is answered yes or no, and lands in plan.json
            yn = {"yes": "Yes", "y": "Yes", "no": "No", "n": "No"}.get(said.lower())
            if yn is None:
                bad.append(f"--set {s!r}: #{idx + 1} is the FIRE goal; say yes or no")
            else:
                want[idx] = yn
            continue
        if idx is not None and 0 <= idx < len(items) and items[idx].get("credit"):
            # money coming in is answered with what it was, not a category
            t = next((x for x in INCOMING if said.lower() in (x.lower(), INCOMING[x].lower())), None)
            if t is None:
                bad.append(f"--set {s!r}: #{idx + 1} is money coming in; say one of {', '.join(INCOMING)}")
            else:
                want[idx] = t
            continue
        if (idx is not None and 0 <= idx < len(items) and items[idx].get("kind") == "transfer" and items[idx].get("row")
                and said.lower() in LENT_SAID):
            who_ = re.sub(r"[|=]", " ", paid_to).strip()[:60]
            if not who_:
                bad.append(f"--set {s!r}: say who it was lent to, as {LENT}|<name>")
            else:
                want[idx], lent_to[idx] = LENT, who_
            continue
        if (idx is not None and 0 <= idx < len(items) and items[idx].get("kind") == "transfer" and items[idx].get("row")
                and said.lower() in ("transfer", "own money", "my own account", "own")):
            # a transfer out that was the user's own money moving: it stays a transfer
            want[idx] = OWN
            continue
        if cat is None:
            bad.append(f"--set {s!r}: the category has to be one of {', '.join(categories.CATEGORIES)}")
        elif idx is None or not (0 <= idx < len(items)):
            bad.append(f"--set {s!r}: no open item {who}")
        elif items[idx].get("kind") == "transfer" and not items[idx].get("row"):
            bad.append(f"--set {s!r}: #{idx + 1} is money coming in, not spending — change it in its ledger")
        elif items[idx].get("kind") not in ("merchant", "transfer"):
            bad.append(f"--set {s!r}: #{idx + 1} is a {items[idx].get('kind')}, not a merchant — change it in its ledger")
        else:
            want[idx] = cat
            if paid_to and items[idx].get("kind") == "merchant":
                brand_of[idx] = paid_to[:60]
    if bad:
        emit()
        for b in bad:
            emit(f"  ✗ {b}")
        return verbs.result(res, 1, lines)
    if not write:
        emit("\n  nothing written. Say which to change, then run with --write --ok (and --set N=Category).")
        return verbs.result(res, 0, lines)
    other = jlock.held_by_other(root)
    if other:
        emit(jlock.refusal(other)); return verbs.result(res, 1, lines)

    today = datetime.date.today().isoformat()
    changed, closed = 0, 0
    # "my own account", said of one transfer, answers every open one to or from the same
    # account, in or out, and is remembered for the imports to come: asked once (2026-11-12:
    # three transfers to the user's own accounts were three questions)
    own_said = {(d.get("facts") or {}).get("other") for i, d in enumerate(items)
                if want.get(i) == OWN and d.get("kind") == "transfer" and (d.get("facts") or {}).get("other")}
    for other in own_said:
        remember_own_account(root, other, today)
        for j, d in enumerate(items):
            if j not in want and d.get("kind") == "transfer" and (d.get("facts") or {}).get("other") == other:
                want[j] = OWN
    for i, d in enumerate(items):
        if i not in want and not ok:
            continue
        # --ok takes a suggestion the tool made from the rows, never one AI assist made: that one
        # is only ever taken by the user's own answer (CLAUDE.md). Import presses --ok since
        # 2026-12-10, so a card skipped with an AI suggestion on it stays as it is filed
        ans = want.get(i, (d.get("suggest") if d.get("suggestBy") != "model" else None) or d.get("default"))
        if ans == UNSURE:
            if d.get("kind") == "merchant":
                changed += _file_merchant(merchant_of(d), "Other", table, merchants, spend)
                table[merchant_of(d)]["unsure"] = today
            d["answer"], d["resolved"], d["status"] = UNSURE, today, "confirmed"
            closed += 1
            continue
        if d.get("kind") == "transfer" and ans == LENT and d.get("row"):
            changed += lend(root, d["row"], lent_to[i])
            d["answer"], d["resolved"], d["status"] = f"{LENT}|{lent_to[i]}", today, "confirmed"
            closed += 1
            continue
        if d.get("kind") == "transfer" and i in want and d.get("row") and ans != OWN:
            # spent after all: the ledger row stays a transfer out, and the money is spending
            r = d["row"]
            spend.append({"date": r["date"], "amount": f"{float(r['amount']):.2f}", "currency": r.get("cur", "CAD"),
                          "category": ans, "note": r["note"]})
            changed += 1
        if d.get("kind") == "merchant":
            changed += _file_merchant(merchant_of(d), ans, table, merchants, spend)
            if i in brand_of:
                # the name as the card's own charges already carry it, so both are one brand:
                # "Fido" typed beside TELEPHONE PMT becomes FIDO MOBILE when that is on a card
                said = brand_of[i].upper()
                seen = sorted({categories.brand_of(r["note"]) for r in spend} - {""})
                table[merchant_of(d)]["brand"] = next((b for b in seen if b == said), None) \
                    or next((b for b in seen if b.startswith(said + " ") or b.startswith(said)), None) or said
        if d.get("credit"):
            t = "Other" if ans == "Other income" else ans
            if t in INCOMING:
                c = d["credit"]
                lp = fd(c["ledger"])
                rows = csv_rows(lp)
                for r in rows:
                    if r.get("statement") == c["statement"] and r.get("date") == c["date"] \
                            and abs(float(r["amount"]) - c["amount"]) < 0.005 and r.get("type") != t:
                        r["type"] = t
                        r["label"] = {"Payroll": "Pay (e-Transfer)", "Gift": "e-Transfer received (family or gift)", "Other": "e-Transfer received",
                                      "Transfer": "e-Transfer between your own accounts",
                                      "Repayment": "Paid back (e-Transfer)"}[t]
                        changed += 1
                        break
                with open(lp, "w", encoding="utf-8", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
                remember_sender(root, d.get("sender") or sender_of(c.get("description") or ""), t, today)
        if d.get("kind") == "pay" and ans not in ("Once", "NotPay", "Still"):
            funds = jload(fd("funds.json"), {})
            flow = income_flow(funds)
            if flow:
                flow["pay"] = pay.apply(flow["pay"], d.get("facts") or {}, ans, typed_pay.get(i))
                flow["amount"], flow["note"] = pay.month_of(flow["pay"])
                jsave(fd("funds.json"), funds)
                changed += 1
        if d.get("kind") == "fire":
            pj = jload(fd("plan.json"), {})
            pj["fire"] = {"goal": ans == "Yes", "asked": today}
            jsave(fd("plan.json"), pj)
            changed += 1
        d["answer"], d["resolved"], d["status"] = ans, today, "confirmed"
        closed += 1
    jsave(fd("merchants.json"), merchants)
    jsave(fd("decisions.json"), dec)
    with open(fd("spending.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"])
        w.writeheader()
        w.writerows(spend)
    emit(f"\n  {closed} confirmed, {changed} purchase(s) moved to the category given.")
    res.update(closed=closed, changed=changed)
    # inside the import the import rebuilds and checks once, after everything it wrote
    return verbs.result(res, afterwrite.run(root, res, emit) if rebuild else 0, lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--ok", action="store_true", help="confirm every item not --set as suggested, or as it was filed")
    ap.add_argument("--set", action="append", default=[], metavar="N=CATEGORY")
    ap.add_argument("--refile", metavar="MERCHANT=CATEGORY", help="file a merchant already decided into another category")
    a = ap.parse_args(argv)
    if a.refile:
        who, _, cat = a.refile.rpartition("=")
        return refile(a.root, who.strip().upper(), cat.strip(), write=a.write, say=print)["rc"]
    return run(a.root, write=a.write, ok=a.ok, sets=a.set, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
