"""add_account.py — an account added after setup, from its own statements; or a statement for an
account the user typed at setup, attached to it.

Setup runs once. The first person to add an account afterwards had to edit accounts.json by
hand, and its first import then left net worth where it was (2026-10-28). This reads
the statements in inbox/ the way setup's draft does (propose.py), keeps every account the
register does not have yet, and drafts its register row and its monthly document with the same
code the scaffold uses — so a row added later is exactly the row setup would have written.

Since 2026-11-29 a workspace can be set up with no statement: the user types the accounts and
today's balances. The first real statement of such an account is not a new account. Each one
the register does not know is offered the typed accounts it could be (`candidates`: no file
covers them, the same side and the same kind of account, the same bank, and the same number
when the typed row has one), and the user chooses — never this script:

  attach KEY   the typed row becomes the statement's: its number, ledger, tags, `src` and
               `value` from the row the scaffold would have written; its key, name, role and
               reach stay. The document is added, covering KEY. Then the import runs, and the
               statement's balance replaces the typed one — even an older one — and the
               difference is said (`before`, `after`, `diff`).
  new          a new account, appended as before.

A broker's export lists every account at the broker, so an account opened there since setup
turns up in it with nothing to attach: the import stops until the user says what it is
(2026-12-14: an emergency fund the import stopped on, with nowhere in the app to answer). An
IBKR statement is one account's, and the first one comes with no document for it at all. Each
such account (`export_unknown`) is answered by its number:

  export:ID:ROLE   a register row like setup's for a broker account — its balance from the
                   holdings export or the statement, its name the user's own at the broker — for
                   what the money is for (grow, set-aside, buffer), covered by that broker's
                   documents; the first one of its kind is written when the register has none.
  export:ID:not-mine  someone else's money there: kept in `notOwned`, in no figure.

    python3 .claude/skills/setup/scripts/add_account.py .                    # the draft and the choices
    python3 .claude/skills/setup/scripts/add_account.py . --attach KEY --write
    python3 .claude/skills/setup/scripts/add_account.py . --new --write      # add it to the register
    python3 .claude/skills/setup/scripts/add_account.py . --export ID --role set-aside --write

run(root, file=None, choice=None, write=False) is the same for the local app (/api/account) and
the chat. With --new and no import after it, the same statements are the account's first import.
A name, a kind or what the account is for that the statement got wrong is said before --write,
with --name, --feeds or --kind (one new account at a time when they are used).
"""
import argparse, collections, csv, datetime, json, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import propose as P  # noqa: E402
import scaffold as S  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard", "scripts"))
import layout  # noqa: E402
import jlock  # noqa: E402  one writer at a time, both doors
import verbs  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard"))
from parsers import csv_bank, ParseError  # noqa: E402

digits = lambda s: re.sub(r"\D", "", s or "")
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
# What an account is, broadly: a statement for a card is never a chequing account's.
FAMILIES = (S.CASH_KINDS, S.DEBT_KINDS, S.INVEST_KINDS)
# The fields a typed row takes from the row the scaffold builds for its statement.
FROM_STATEMENT = ("id", "ofxId", "ledger", "stmtTag", "spendTag", "feeds", "src", "value")


def family(kind):
    return next((i for i, f in enumerate(FAMILIES) if kind in f), kind)


def jload(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def jsave(p, obj):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def known(x, reg):
    """The register already has this account: the bank's own id (OFX), the full number, or the
    last four digits — only when the statement prints digits. A statement with none ("—") is the
    register's when one of its documents already reads that file the same way; it used to count
    as a new account every time (2026-11-29)."""
    xd = digits(x.get("id"))
    for r in reg.get("accounts", []):
        if x.get("ofxId") and r.get("ofxId") == x["ofxId"]:
            return r
        if x.get("id") not in (None, "", "—") and r.get("id") == x["id"]:
            return r
        rd = digits(r.get("id"))
        if xd and rd and xd[-4:] == rd[-4:]:
            return r
        dd = digits(r.get("downloadId"))           # a broker's account, by its download's number
        if xd and dd and xd[-4:] == dd[-4:]:
            return r
    if not xd:
        doc = x.get("doc") or {}
        for d in reg.get("documents", []):
            if d.get("file") == doc.get("file") and d.get("parser") == doc.get("parser"):
                return next((r for r in reg["accounts"] if r.get("key") in (d.get("covers") or [])), {"key": None})
    return None


def typed_rows(reg):
    """The rows no file reads and that are not money lent: what a statement can be attached to.
    A file reads an account when its document has a reader (a statement, a bank download): a
    broker's activity export lists a cash account's moves but never gives its balance, so a cash
    account it covers is still waiting for its own file (2026-12-14, Wealthsimple's chequing)."""
    covered = {c for d in reg.get("documents", []) if d.get("parser") for c in d.get("covers") or []}
    return [r for r in reg.get("accounts", []) if r.get("key") not in covered
            and (r.get("value") == "stated" or r.get("balance") is None)
            and r.get("src") in ("banks.json", "none", None) and r.get("kind") != "Property"
            and r.get("role") != "owed" and not r.get("agreed")]


def candidates(x, reg):
    """The typed rows this statement could be: the same side, the same kind of account, the same
    bank (an OFX download names no bank, so there the kind alone), and the same number when the
    typed row has one."""
    xd = digits(x.get("id")) or digits(x.get("ofxId"))
    out = []
    for r in typed_rows(reg):
        if (r.get("kind") in S.DEBT_KINDS) != (x.get("kind") in S.DEBT_KINDS) or family(r.get("kind")) != family(x.get("kind")):
            continue
        if x.get("inst") not in (None, "OFX"):
            a, b = norm(r.get("inst")), norm(x.get("inst"))
            if not a or not b or not (a in b or b in a):
                continue
        # A number with letters in it (WK1ABCD23CAD) is the broker's own reference for the account,
        # not the account number its download prints (12345678): the two cannot be compared.
        rd = digits(r.get("id")) if not re.search(r"[A-Za-z]", r.get("id") or "") else ""
        if rd and xd and not xd.endswith(rd[-4:]):
            continue
        out.append(r)
    return out


def also_in_file(root, reg, doc):
    """The other accounts a download for several accounts carries that the register already has
    and no file reads yet: the new document covers them too, so they are filed under it and the
    Statements page shows them with it (2026-12-14: a broker's cash download, a chequing account
    and a US-dollar one in one file)."""
    if doc.get("parser") != "csv" or not doc.get("csv", {}).get("account") or not doc.get("file"):
        return []
    try:
        res = csv_bank.parse(os.path.join(root, "inbox", doc["file"]), doc["csv"])
    except (ParseError, OSError):
        return []
    read = {c for d in reg.get("documents", []) if d.get("parser") for c in d.get("covers") or []} | set(doc["covers"])
    out = []
    for part in res.get("accounts") or []:
        for r in reg.get("accounts", []):
            rd = digits(r.get("id"))
            if (r.get("key") not in read and r.get("inst") == doc.get("ep") and rd
                    and rd[-4:] == part["account"][-4:] and r.get("key") not in out):
                out.append(r["key"])
    return out


EXPORT_ROLES = ("grow", "set-aside", "buffer", "not-mine")
# The document a broker's file is filed under, written the first time an account of that broker is
# answered and the register has none for that kind of file yet (an IBKR statement, the first time).
# Wealthsimple's are the setup's own (propose.py); IBKR's names one statement a file and account.
EXPORT_DOCS = {
    "holdings": {"key": "Holdings", "file": "holdings-report-<date>.csv", "feeds": "Portfolio, net worth",
                 "tags": ["WS_HOLDINGS"]},
    "activities": {"key": "Activities", "file": "activities-export-<date>.csv", "feeds": "Dividends, trades, deposits",
                   "tags": ["WS"]},
    # shown after its broker ("Interactive Brokers Activity statement"), in the user's language
    "ibkr": {"key": "Activity statement", "file": "<account>_<from>_<to>.csv", "export": "ibkr",
             "feeds": "Portfolio, net worth, dividends, trades, deposits", "tags": ["IBKR"],
             "translations": {"zh": {"key": "活动报表"}, "fr": {"key": "Relevé d’activité"}}},
}


def _export_docs(reg, kinds=None):
    """The register's broker documents, of these kinds of file (identify.EXPORTS) when given."""
    import identify  # noqa: E402  update-dashboard/scripts
    return [d for d in reg.get("documents", []) if identify.export_of(d)
            and (kinds is None or identify.export_of(d) in kinds)]


def _family(kind):
    """The kinds of file one broker's accounts are covered by: Wealthsimple's two exports go
    together, an IBKR statement alone."""
    return ("ibkr",) if kind == "ibkr" else ("holdings", "activities")


def export_unknown(root, reg, path=None):
    """The accounts a broker's file in inbox/ lists that the register does not have and that
    nobody has said are not the user's: [{id, name, nick, kind, cur, balance, asof, inst, files,
    exports}], the balance the holdings' market value (in the account's own currency: an IBKR
    statement's net asset value, in its base currency). One file when `path` is given, else every
    broker's file in inbox/. `exports` are the kinds of file it was seen in (identify.EXPORTS)."""
    import identify  # noqa: E402  update-dashboard/scripts
    import broker  # noqa: E402
    known_ids = {a.get("id") for a in reg.get("accounts", [])} | {x.get("id") for x in reg.get("notOwned") or []}
    inbox = os.path.join(root, "inbox")
    paths = [path] if path else [os.path.join(inbox, f) for f in sorted(os.listdir(inbox))
                                 if f.lower().endswith(".csv")] if os.path.isdir(inbox) else []
    out = collections.OrderedDict()
    for p in paths:
        kind = identify.sniff_csv(p)
        if not kind:
            continue
        inst = next((d.get("ep") for d in _export_docs(reg, _family(kind)) if d.get("ep")), None) \
            or identify.EXPORTS[kind]["inst"]
        try:
            got = broker.read(p, kind)
        except ParseError:
            continue                          # the import says why; nothing to ask about a file it refuses
        st = got.get("statement")
        rows = (got["holdings"] or []) + (got["activities"] or [])
        for n in got["accounts"]:
            if n in known_ids:
                continue
            x = out.setdefault(n, {"id": n, "nick": "", "kind": "", "balance": None, "inst": inst, "files": [], "exports": [],
                                   "cur": st["base"] if st else (n[-3:] if n[-3:].isalpha() else "CAD"),
                                   "asof": st["asof"] if st else P.date_in_name(os.path.basename(p))})
            if kind not in x["exports"]:
                x["exports"].append(kind)
            if os.path.basename(p) not in x["files"]:
                x["files"].append(os.path.basename(p))
            if st:
                x["nick"] = x["nick"] or st["alias"]
                x["kind"] = x["kind"] or st["kind"]
                x["balance"] = st["nav"]
                continue
            for r in rows:
                if (r.get("Account Number") or r.get("account_id")) != n:
                    continue
                x["nick"] = x["nick"] or (r.get("Account Name") or r.get("account_name") or "").strip()
                x["kind"] = x["kind"] or (r.get("Account Type") or r.get("account_type") or "").strip()
                if kind == "holdings":
                    try:
                        mv = float(r.get("Market Value") or 0)
                    except ValueError:
                        mv = 0.0
                    x["balance"] = round((x["balance"] or 0.0) + mv, 2)
    for x in out.values():
        if x["kind"] not in S.INVEST_KINDS:
            x["kind"] = "Investment"
        # the user's own name for it, without the emoji a broker's app lets one put in front
        plain = re.sub(r"[^\w\s\-'&().,/]", "", x["nick"]).strip()
        # an IBKR account with no alias is called after its broker ("IBKR ·0001" on every screen),
        # never after its kind, which is the tool's word and is translated
        x["name"] = plain or ("IBKR" if "ibkr" in x["exports"] else x["kind"])
    return list(out.values())


def _doc_for(reg, kind, inst, asof):
    """The register's document for this kind of broker file, written when there is none."""
    have = _export_docs(reg, (kind,))
    if have:
        return have
    import identify  # noqa: E402
    spec = identify.EXPORTS[kind]
    d = json.loads(json.dumps(EXPORT_DOCS[kind]))
    keys = {x.get("key") for x in reg.get("documents", [])}
    while d["key"] in keys:
        d["key"] += " 2"
    d.update({"ep": inst, "closes": "any time", "covers": [], "into": spec["into"], "reconcile": spec["reconcile"],
              "from": (asof or datetime.date.today().isoformat())[:7]})
    order = ("key", "ep", "file", "closes", "feeds", "covers", "tags", "export", "into", "reconcile", "from", "translations")
    d = {k: d[k] for k in order if k in d}
    reg.setdefault("documents", []).append(d)
    return [d]


def add_export(root, reg_p, reg, acct_id, role, emit, lines, res):
    """One account a broker's file lists, answered: a register row for what the money is for,
    covered by that broker's documents (the first one written when there is none), or `notOwned`."""
    x = next((a for a in export_unknown(root, reg) if a["id"] == acct_id), None)
    if x is None:
        emit(f"  ✗ no broker's file in inbox/ lists an account {acct_id!r} the register does not have", loud_line=True)
        return verbs.result(res, 1, lines)
    if role == "not-mine":
        reg.setdefault("notOwned", []).append({"id": x["id"], "inst": x["inst"], "name": x["nick"] or x["name"]})
        res["done"], res["key"] = "not-mine", x["id"]
    else:
        used = {a.get("name") for a in reg["accounts"] if a.get("inst") == x["inst"]}
        name = x["name"] if x["name"] not in used else f"{x['name']} {digits(x['id'])[-4:]}"
        # The balance of an account read from the holdings is valued in the home currency, each
        # position at its own currency's rate (money.holdings_balances): so is the row. The
        # account's own currency (an IBKR base currency, a Wealthsimple USD account) is its
        # positions' to say, and the question said the balance in it.
        home = (jload(layout.path(root, "profile.json"), None) or {}).get("home") or "CAD"
        row = {"inst": x["inst"], "id": x["id"], "name": name, "kind": x["kind"], "cur": home,
               "balance": None, "asof": None, "src": "holdings_latest.csv", "ledger": None, "feeds": ""}
        row["key"] = S.acc_key(row, {a["key"] for a in reg["accounts"]})
        row.update(S.default_axes(row))
        row["role"], row["reach"] = role, S.reach_for(row, role)
        reg["accounts"].append(row)
        docs = [d for k in x["exports"] for d in _doc_for(reg, k, x["inst"], x["asof"])]
        docs += [d for d in _export_docs(reg, _family(x["exports"][0])) if d not in docs]
        for d in docs:
            if d.get("ep") in (None, x["inst"]) and row["key"] not in d.setdefault("covers", []):
                d["covers"].append(row["key"])
        res["done"], res["key"] = "added", row["key"]
    jsave(reg_p, reg)
    res["written"] = True
    emit(f"\n  → {res['done']}: {res['key']} in {os.path.relpath(reg_p, root)}. The import after it reads its balance.")
    return verbs.result(res, 0, lines)


def file_of(draft, x):
    """The file in inbox/ an account of the draft was read from: the one whose statement printed
    its number (propose.py's `_told`), never a name matched against a pattern."""
    xd = digits(x.get("id")) or digits(x.get("ofxId"))
    for told in draft.get("_told") or []:
        if xd and any(digits(a.get("account")) and xd.endswith(digits(a.get("account"))[-4:])
                      for a in told.get("accounts") or []):
            return told["file"]
    f = (x.get("doc") or {}).get("file")            # a download keeps its own name
    return f if f and any(t.get("file") == f for t in draft.get("_told") or []) else None


def brief(r):
    return {k: r.get(k) for k in ("key", "inst", "name", "kind", "id", "balance", "asof", "cur")}


def draft_of(root, file=None):
    """propose.py's reading of inbox/, or of one file in it."""
    inbox = os.path.join(root, "inbox")
    if not file:
        return P.propose(root, inbox) if os.path.isdir(inbox) else {"accounts": []}
    with tempfile.TemporaryDirectory() as one:
        src = os.path.join(inbox, os.path.basename(file))
        shutil.copy2(src, os.path.join(one, os.path.basename(file)))
        return P.propose(root, one)


def balance_of(root, row):
    """What net worth reads for one register row now: banks.json for a bank row, the register's
    own copy otherwise (the import keeps it in step, D14)."""
    if row.get("src") == "banks.json":
        banks = jload(layout.path(root, "banks.json"), {})
        hit = next((x for side in ("assets", "debts") for x in banks.get(side, []) if x.get("account") == row.get("name")), None)
        return (hit or {}).get("balance"), (hit or {}).get("asof")
    return row.get("balance"), row.get("asof")


def run(root, file=None, choice=None, write=False, name=None, kind=None, feeds=None, say=None):
    """The statements in inbox/ the register does not know (verbs.py). Returns `found` — one entry
    a new account: the account as the statement reads it, its file, and the typed rows it could be
    (`candidates`) or any other typed row (`others`). With `choice` ("attach:KEY" or "new") and
    write, that one is done: `done` is "attached" or "added", with `key`, and for an attach
    `before` / `after` ({balance, asof}) and `diff`."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    reg_p = layout.path(root, "accounts.json")
    reg = jload(reg_p, None)
    res = {"found": [], "done": None, "key": None, "before": None, "after": None, "diff": None, "written": False}
    if reg is None:
        emit("  ✗ no accounts.json: this folder is not set up yet", loud_line=True)
        return verbs.result(res, 1, lines)
    exported = export_unknown(root, reg, os.path.join(root, "inbox", os.path.basename(file)) if file else None)
    res["exports"] = exported
    if choice and choice.startswith("export:"):
        _, acct_id, role = (choice.split(":", 2) + ["", ""])[:3]
        if role not in EXPORT_ROLES:
            emit(f"  ✗ {role!r}: what the money is for is one of {', '.join(EXPORT_ROLES)}", loud_line=True)
            return verbs.result(res, 1, lines)
        if not write:
            emit(f"\n  nothing written. Run with --write to add {acct_id} as {role}.")
            return verbs.result(res, 0, lines)
        mine = jlock.holder(root) is None
        other = jlock.acquire(root, "add an account")
        if other:
            emit(jlock.refusal(other), loud_line=True)
            return verbs.result(res, 1, lines)
        try:
            return add_export(root, reg_p, reg, acct_id, role, emit, lines, res)
        finally:
            if mine:
                jlock.release(root)
    for x in exported:
        emit(f"  {x['inst']:<8} {x['nick'] or x['name']:<28} {x['kind']:<14} {x['id']} in a broker's export: "
             f"--export {x['id']} --role {'|'.join(EXPORT_ROLES)}")
    draft = draft_of(root, file)
    # an account a broker's export lists is answered above, by what the money is for
    new = [x for x in draft.get("accounts") or [] if known(x, reg) is None
           and x.get("id") not in {e["id"] for e in exported}]
    for x in new:
        cands = candidates(x, reg)
        res["found"].append({"file": os.path.basename(file) if file else file_of(draft, x),
                             "account": brief(x), "candidates": [brief(r) for r in cands],
                             # the user's other typed accounts of the same kind, at another bank
                             "others": [brief(r) for r in typed_rows(reg) if r not in cands
                                        and (r.get("kind") in S.DEBT_KINDS) == (x.get("kind") in S.DEBT_KINDS)
                                        and family(r.get("kind")) == family(x.get("kind"))]})
    if not new:
        if not exported:
            emit("Every account in inbox/ is already in the register. Nothing to add.")
        return verbs.result(res, 0, lines)
    emit(f"=== add an account — {len(new)} not in the register ===")
    for f_ in res["found"]:
        a = f_["account"]
        emit(f"  {a['inst']:<8} {a['name']:<28} {a['kind']:<14} {a['id']:<8} from {f_['file']}")
        for c in f_["candidates"]:
            emit(f"      could be the typed {c['inst']} {c['name']} (key {c['key']}, {c['balance']} as of {c['asof']}): --attach {c['key']}")
    if not choice:
        # never decided here: a statement that could be a typed account waits for the user's word
        if any(f_["candidates"] for f_ in res["found"]):
            emit("\n  a statement may belong to an account typed at setup: ask the user, then --attach KEY or --new.",
                 loud_line=write)
            return verbs.result(res, 1 if write else 0, lines)
        if not write:
            emit("\n  nothing written. Check the row with the user, then --write; the import after it is the account's first.")
            return verbs.result(res, 0, lines)
        choice = "new"
    if len(new) > 1 and (choice != "new" or name or kind or feeds):
        emit(f"  ✗ {len(new)} new accounts in inbox/: name one file (--file) to attach or rename one at a time.", loud_line=True)
        return verbs.result(res, 1, lines)
    for x in new:
        if name: x["name"] = name
        if kind: x["kind"] = kind
        if feeds: x["feeds"] = feeds

    # The scaffold's own builder, on an answers file of just these accounts: one definition of a
    # register row and its document. Keys and tags are kept apart from the ones already in use.
    keys = {x["key"] for x in reg["accounts"]}
    built = S.build({**draft, "user": "—", "accounts": new, "funds": [], "notOwned": []}, datetime.date.today().isoformat())
    rows = json.loads(built[layout.rel("accounts.json")])
    # the scaffold gives every register the pay stub document (schema 26); this one has it already
    rows["documents"] = [d for d in rows["documents"] if d.get("parser") != "paystub"]
    target = None
    if choice.startswith("attach:"):
        key = choice.split(":", 1)[1]
        target = next((r for r in typed_rows(reg) if r.get("key") == key), None)
        if target is None:
            emit(f"  ✗ {key!r} is not an account typed by hand with no statement yet", loud_line=True)
            return verbs.result(res, 1, lines)
    elif choice != "new":
        emit(f"  ✗ {choice!r}: the choice is attach:KEY or new", loud_line=True)
        return verbs.result(res, 1, lines)
    if not write:
        emit("\n  nothing written. Run with --write to " + ("attach it." if target else "add it."))
        return verbs.result(res, 0, lines)

    # One writer at a time, both doors. The app holds the lock for this process already; the
    # chat takes it here, and only what was taken here is let go.
    mine = jlock.holder(root) is None
    other = jlock.acquire(root, "add an account")
    if other:
        emit(jlock.refusal(other), loud_line=True)
        return verbs.result(res, 1, lines)
    try:
        return _write(root, reg_p, reg, rows, built, target, keys, res, emit, lines)
    finally:
        if mine:
            jlock.release(root)


def _write(root, reg_p, reg, rows, built, target, keys, res, emit, lines):
    tags = {t for d in reg.get("documents", []) for t in d.get("tags", [])}
    dkeys = {d.get("key") for d in reg.get("documents", [])}
    for d in rows["documents"]:
        k, n = d["key"], 2
        while d["key"] in dkeys:
            d["key"] = f"{k} {n}"; n += 1
        dkeys.add(d["key"])
        if any(t in tags for t in d.get("tags", [])):
            emit(f"  ✗ the archive tag {d['tags']} is already another document's; the two would be filed as one", loud_line=True)
            return verbs.result(res, 1, lines)
    if target:
        built_row = rows["accounts"][0]
        # the document is named the way the user named the account, not the statement's product
        # name ("Primary Chequing 471"): the panel and the Statements page say it that way
        for d in rows["documents"]:
            dkeys.discard(d["key"])
            k = (target["name"] + " " + digits(built_row.get("id"))[-4:]).strip()
            d["key"], n = k, 2
            while d["key"] in dkeys:
                d["key"] = f"{k} {n}"; n += 1
            dkeys.add(d["key"])
        before = balance_of(root, target)
        res["before"] = {"balance": before[0], "asof": before[1]}
        # A broker's account keeps the broker's reference as its id: its exports list it by that.
        # Given the number its download prints instead, every later export stopped on an account
        # "not registered", offered as a new one (2026-12-14, a Wealthsimple cash account's
        # download). The download's number is kept beside it, as `downloadId`.
        import identify  # noqa: E402  update-dashboard/scripts
        ref = target.get("id") if any(identify.export_of(d) and target["key"] in (d.get("covers") or [])
                                      for d in reg.get("documents", [])) else None
        for f in FROM_STATEMENT:
            if built_row.get(f) is not None:
                target[f] = built_row[f]
            else:
                target.pop(f, None)
        if ref and target.get("id") != ref:
            target["downloadId"], target["id"] = target.get("id"), ref
        # The typed balance is undated from here: the import writes the statement's over it even
        # when the statement is older than the day it was typed (update.py writes a balance only
        # over an older one). The statement wins, and the difference is said (2026-11-29).
        target["asof"] = None
        if target.get("src") != "banks.json":
            target["balance"] = None
        for d in rows["documents"]:
            d["covers"] = [target["key"] if c == built_row["key"] else c for c in d["covers"]]
        banks_p = layout.path(root, "banks.json")
        banks = jload(banks_p, {"assets": [], "debts": []})
        side = "debts" if target.get("side") == "liability" else "assets"
        row = next((x for x in banks.get(side, []) if x.get("account") == target["name"]), None)
        if target.get("src") == "banks.json":
            if row is None:
                banks.setdefault(side, []).append({"inst": target["inst"], "account": target["name"], "balance": None,
                                                   "currency": target.get("cur", "CAD"), "asof": None,
                                                   **({"limit": None} if side == "debts" else {})})
            else:
                row["asof"] = None
            jsave(banks_p, banks)
        res["done"], res["key"] = "attached", target["key"]
    else:
        for r in rows["accounts"]:
            k, n = r["key"], 2
            while r["key"] in keys:
                old = r["key"]; r["key"] = f"{k}-{n}"; n += 1
                for d in rows["documents"]:
                    d["covers"] = [r["key"] if c == old else c for c in d["covers"]]
            keys.add(r["key"])
        reg["accounts"] += rows["accounts"]
        res["done"], res["key"] = "added", rows["accounts"][0]["key"]
    for d in rows["documents"]:
        d["covers"] += also_in_file(root, reg, d)
    reg["documents"] += rows["documents"]
    jsave(reg_p, reg)
    filings_p = layout.path(root, "filings.json")
    fj = jload(filings_p, {"filed": {}})
    for d in rows["documents"]:
        fj.setdefault("filed", {}).setdefault(d["key"], [])
    jsave(filings_p, fj)
    # A new ledger starts as its header, exactly as setup writes one; so does a holdings export.
    for path, text in built.items():
        if (path.endswith(".csv") and not path.endswith("spending.csv")) or path.endswith("rates.json"):
            if not os.path.exists(os.path.join(root, path)):
                os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
                open(os.path.join(root, path), "w", encoding="utf-8").write(text)
    res["written"] = True
    emit(f"\n  → {res['done']}: {res['key']} in {os.path.relpath(reg_p, root)}.")
    if res["done"] == "added":
        emit("  Now run update.py . --write: these statements are its first import.")
        return verbs.result(res, 0, lines)
    # The statement is the attached account's first import, now: its balance replaces the typed one.
    import update  # noqa: E402  update-dashboard/scripts
    r = update.run(root, write=True, say=emit, leave_unnamed=True)
    res["import"] = verbs.public(r)
    reg = jload(reg_p, reg)
    row = next(x for x in reg["accounts"] if x["key"] == res["key"])
    bal, asof = balance_of(root, row)
    res["after"] = {"balance": bal, "asof": asof}
    b0 = (res["before"] or {}).get("balance")
    if isinstance(bal, (int, float)) and isinstance(b0, (int, float)):
        res["diff"] = round(bal - b0, 2)
        d = res["diff"]
        emit(f"  the statement says {bal:,.2f} on {asof}; the typed balance was {b0:,.2f} — "
             + ("no difference." if abs(d) < 0.005 else f"a difference of {d:+,.2f}."))
    return verbs.result(res, r["rc"] if r["rc"] in (0, 2) else r["rc"], lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--file", help="one file in inbox/, when more than one is new")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--attach", metavar="KEY", help="the typed account this statement is (accounts.json key)")
    g.add_argument("--new", action="store_true", help="a new account")
    g.add_argument("--export", metavar="ID", help="an account a broker's export lists (with --role)")
    ap.add_argument("--role", choices=EXPORT_ROLES, help="what the money in --export ID is for")
    ap.add_argument("--name"); ap.add_argument("--kind"); ap.add_argument("--feeds")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    choice = (f"attach:{a.attach}" if a.attach else "new" if a.new else
              f"export:{a.export}:{a.role}" if a.export else None)
    r = run(a.root, file=a.file, choice=choice, write=a.write, name=a.name, kind=a.kind, feeds=a.feeds,
            say=None if a.json else print)
    if a.json:
        print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
