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

    python3 .claude/skills/setup/scripts/add_account.py .                    # the draft and the choices
    python3 .claude/skills/setup/scripts/add_account.py . --attach KEY --write
    python3 .claude/skills/setup/scripts/add_account.py . --new --write      # add it to the register

run(root, file=None, choice=None, write=False) is the same for the local app (/api/account) and
the chat. With --new and no import after it, the same statements are the account's first import.
A name, a kind or what the account is for that the statement got wrong is said before --write,
with --name, --feeds or --kind (one new account at a time when they are used).
"""
import argparse, datetime, json, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import propose as P  # noqa: E402
import scaffold as S  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "update-dashboard", "scripts"))
import layout  # noqa: E402
import jlock  # noqa: E402  one writer at a time, both doors
import verbs  # noqa: E402

digits = lambda s: re.sub(r"\D", "", s or "")
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
# What an account is, broadly: a statement for a card is never a chequing account's.
FAMILIES = (S.CASH_KINDS, S.DEBT_KINDS, S.INVEST_KINDS)
# The fields a typed row takes from the row the scaffold builds for its statement.
FROM_STATEMENT = ("id", "ofxId", "ledger", "stmtTag", "stmtLabel", "spendTag", "feeds", "src", "value")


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
    if not xd:
        doc = x.get("doc") or {}
        for d in reg.get("documents", []):
            if d.get("file") == doc.get("file") and d.get("parser") == doc.get("parser"):
                return next((r for r in reg["accounts"] if r.get("key") in (d.get("covers") or [])), {"key": None})
    return None


def typed_rows(reg):
    """The rows no file covers and that are not money lent: what a statement can be attached to."""
    covered = {c for d in reg.get("documents", []) for c in d.get("covers") or []}
    return [r for r in reg.get("accounts", []) if r.get("key") not in covered and r.get("value") == "stated"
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
        rd = digits(r.get("id"))
        if rd and xd and not xd.endswith(rd[-4:]):
            continue
        out.append(r)
    return out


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
    draft = draft_of(root, file)
    new = [x for x in draft.get("accounts") or [] if known(x, reg) is None]
    for x in new:
        cands = candidates(x, reg)
        res["found"].append({"file": os.path.basename(file) if file else file_of(draft, x),
                             "account": brief(x), "candidates": [brief(r) for r in cands],
                             # the user's other typed accounts of the same kind, at another bank
                             "others": [brief(r) for r in typed_rows(reg) if r not in cands
                                        and (r.get("kind") in S.DEBT_KINDS) == (x.get("kind") in S.DEBT_KINDS)
                                        and family(r.get("kind")) == family(x.get("kind"))]})
    if not new:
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
        for f in FROM_STATEMENT:
            if built_row.get(f) is not None:
                target[f] = built_row[f]
            else:
                target.pop(f, None)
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
    ap.add_argument("--name"); ap.add_argument("--kind"); ap.add_argument("--feeds")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    choice = f"attach:{a.attach}" if a.attach else ("new" if a.new else None)
    r = run(a.root, file=a.file, choice=choice, write=a.write, name=a.name, kind=a.kind, feeds=a.feeds,
            say=None if a.json else print)
    if a.json:
        print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
