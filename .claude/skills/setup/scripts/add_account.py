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
turns up in it with nothing to attach; an IBKR statement is one account's, and the first one
comes with no document for it at all. Such an account (`export_unknown`) is not asked about:
the import adds it as a long-term investment (`export_row`, the row setup would write for a
broker account, covered by that broker's documents — the first one of its kind written when the
register has none) and says so; what the money is for is changed afterwards like any account's
(set_role.py, the Accounts page). Until 2026-12-14 the import stopped and the panel asked, and
the user did not want to be asked (the maintainer: a broker account is nearly always invested).
One thing is asked (2026-12-27): whether it is an investment account the user typed by hand
(`export_candidates`). Typed at 25,000 and then listed at 26,000, it stood in the register twice
and counted twice. Until the user says, the files that list it wait in inbox/; the answer is kept
with the files (identify.py) and the import writes it: the typed row takes the broker's number and
is valued by the broker's files (`take_over`), or a new account is added (`broker_new`).

    python3 .claude/skills/setup/scripts/add_account.py .                    # the draft and the choices
    python3 .claude/skills/setup/scripts/add_account.py . --attach KEY --write
    python3 .claude/skills/setup/scripts/add_account.py . --new --write      # add it to the register
    python3 .claude/skills/setup/scripts/add_account.py . --same ID=KEY      # a broker's account ID is the typed KEY
    python3 .claude/skills/setup/scripts/add_account.py . --same ID=new      # it is none of the typed ones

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
import live  # noqa: E402  a closed account
import money  # noqa: E402  the exchange rates, for what a broker's file says an account is worth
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
    currency and the same number when both say one — the same bank first. The bank is not
    required: a bank typed as "Royal Bank" prints "RBC", and requiring it left the statement no
    candidate, so it was added as a second account and the money counted twice (2026-12-16).
    Nothing else is ever offered or taken: a card's statement attached to a typed chequing
    account kept the chequing account's side (2026-12-16, both doors)."""
    xd = digits(x.get("id")) or digits(x.get("ofxId"))
    out = []
    for r in typed_rows(reg):
        if (r.get("kind") in S.DEBT_KINDS) != (x.get("kind") in S.DEBT_KINDS) or family(r.get("kind")) != family(x.get("kind")):
            continue
        if r.get("cur") and x.get("cur") and r["cur"] != x["cur"]:
            continue
        # A number with letters in it (WK1ABCD23CAD) is the broker's own reference for the account,
        # not the account number its download prints (12345678): the two cannot be compared.
        rd = digits(r.get("id")) if not re.search(r"[A-Za-z]", r.get("id") or "") else ""
        if rd and xd and not xd.endswith(rd[-4:]):
            continue
        out.append(r)
    return bank_first(out, x)


def other_inst(row, x):
    """Whether the bank or broker typed for `row` is not the one `x` names, capitals and spaces
    aside. Not `norm`, which keeps no letter of a name typed in Chinese."""
    word = lambda s: "".join((s or "").split()).casefold()
    return bool(word(row.get("inst"))) and word(row["inst"]) != word(x.get("inst"))


def bank_first(rows, x):
    """The rows at the bank or broker `x` names before the others, each group in its own order."""
    same = lambda r: x.get("inst") not in (None, "OFX") and norm(r.get("inst")) and norm(x.get("inst")) \
        and (norm(r.get("inst")) in norm(x.get("inst")) or norm(x.get("inst")) in norm(r.get("inst")))
    return sorted(rows, key=lambda r: 0 if same(r) else 1)


# A registered plan is one kind and no other; "Investment" and "Brokerage" say no kind at all.
REGISTERED = ("TFSA", "RRSP", "FHSA")
ANY_INVEST = ("Investment", "Brokerage")


def export_candidates(x, reg):
    """The investment accounts typed by hand that an account a broker's file lists could be (an
    `export_listed` entry), the same broker first. The kinds must not contradict each other: a
    TFSA is never an FHSA, and a kind that says nothing fits any. The currency is not compared:
    an IBKR statement is in the account's own, a typed balance in the home one. An account the
    broker calls cash is none of them, nor is one already matched to a broker's number."""
    if x.get("cash"):
        return []
    matched = {k for d in _export_docs(reg) for k in d.get("covers") or []}
    k = x.get("kind")
    fits = lambda r: r["kind"] == k or r["kind"] in ANY_INVEST or k in ANY_INVEST \
        or not (r["kind"] in REGISTERED or k in REGISTERED)
    return bank_first([r for r in typed_rows(reg) if r.get("kind") in S.INVEST_KINDS and r.get("src") in ("none", None)
                       and r.get("key") not in matched and not live.is_closed(r) and fits(r)], x)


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


# The document a broker's file is filed under, written the first time an account of that broker is
# answered and the register has none for that kind of file yet (an IBKR statement, the first time).
# Wealthsimple's are the setup's own (propose.py); IBKR's names one statement a file and account.
EXPORT_DOCS = {
    "holdings": {"key": "Holdings", "file": "holdings-report-<date>.csv", "feeds": "Portfolio, net worth",
                 "tags": ["WS_HOLDINGS"], "translations": {"zh": {"key": "持仓报告"}, "fr": {"key": "Rapport des positions"}}},
    "activities": {"key": "Activities", "file": "activities-export-<date>.csv", "feeds": "Dividends, trades, deposits",
                   "tags": ["WS"], "translations": {"zh": {"key": "交易记录"}, "fr": {"key": "Activités"}}},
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
    nobody has said are not the user's (`export_listed`)."""
    known_ids = {a.get("id") for a in reg.get("accounts", [])} | {x.get("id") for x in reg.get("notOwned") or []}
    return [x for x in export_listed(root, reg, path) if x["id"] not in known_ids]


def export_listed(root, reg, path=None):
    """Every account a broker's file in inbox/ lists: [{id, name, nick, kind, cash, cur, balance,
    worth, asof, inst, files, exports, seen}], the balance the holdings' market value (in the
    account's own currency: an IBKR statement's net asset value, in its base currency), `worth`
    the newest file's in the home currency (None when no file values it, or no rate is known).
    One file when `path` is given, else every broker's file in inbox/. `exports` are the kinds of
    file it was seen in (identify.EXPORTS), `seen` {file: kind}; `cash`, the broker calls it a
    cash account."""
    import identify  # noqa: E402  update-dashboard/scripts
    import broker  # noqa: E402
    home = _home(root)
    rt = money.load(root, {"home": home}) if os.path.exists(layout.path(root, "rates.json")) else None
    to_home = lambda v, cur: v if (cur or home) == home else rt.to_home(v, cur) if rt else None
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
            x = out.setdefault(n, {"id": n, "nick": "", "kind": "", "balance": None, "inst": inst, "files": [], "exports": [],
                                   "seen": {}, "worth": None, "_day": "",
                                   "cur": st["base"] if st else (n[-3:] if n[-3:].isalpha() else "CAD"),
                                   "asof": st["asof"] if st else P.date_in_name(os.path.basename(p))})
            if kind not in x["exports"]:
                x["exports"].append(kind)
            if os.path.basename(p) not in x["files"]:
                x["files"].append(os.path.basename(p))
            x["seen"][os.path.basename(p)] = kind
            day = (st["asof"] if st else P.date_in_name(os.path.basename(p))) or ""
            if kind != "activities" and day >= x["_day"]:
                parts = [to_home(st["nav"], st["base"])] if st else \
                    [to_home(_amount(r.get("Market Value")), r.get("Market Value Currency")) for r in rows if r.get("Account Number") == n]
                x["_day"], x["worth"] = day, None if None in parts else round(sum(parts), 2)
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
        del x["_day"]
        x["cash"] = bool(re.search(r"chequ|cash|saving", x["kind"], re.I))
        if x["kind"] not in S.INVEST_KINDS:
            x["kind"] = "Investment"
        # the user's own name for it, without the emoji a broker's app lets one put in front
        plain = re.sub(r"[^\w\s\-'&().,/]", "", x["nick"]).strip()
        # an IBKR account with no alias is called after its broker ("IBKR ·0001" on every screen),
        # never after its kind, which is the tool's word and is translated
        x["name"] = plain or ("IBKR" if "ibkr" in x["exports"] else x["kind"])
    return list(out.values())


def _home(root):
    return (jload(layout.path(root, "profile.json"), None) or {}).get("home") or "CAD"


def _amount(v):
    try:
        return float(v or 0)
    except ValueError:
        return 0.0


def broker_new(root, reg):
    """What becomes of every account a broker's file in inbox/ lists that the register does not
    have (`export_unknown`), by the user's answers (identify.account_answers): each entry with
    `as_`, the typed row it is; else `ask`, the typed rows it could be, still to be said; else
    neither, and the import adds it as a new account. A typed row is one account's: once it is
    taken it is offered for no other. `held` are its files that wait, because an account in them
    is still to be said, and `now` the kinds of its files that do not."""
    import identify  # noqa: E402  update-dashboard/scripts
    fresh = export_unknown(root, reg)
    said = identify.account_answers(root) if fresh else {}
    taken = {}
    for x in fresh:
        hit = next((r for r in export_candidates(x, reg) if r["key"] == said.get(x["id"])), None)
        if hit and hit["key"] not in taken:
            taken[hit["key"]] = x["id"]
            x["as_"] = hit
    for x in fresh:
        x.setdefault("as_", None)
        x["said"] = bool(x["as_"]) or said.get(x["id"]) == "new"
        x["ask"] = [] if x["said"] else [r for r in export_candidates(x, reg) if r["key"] not in taken]
    wait = {f for x in fresh if x["ask"] for f in x["files"]}
    for x in fresh:
        x["held"] = [f for f in x["files"] if f in wait]
        x["now"] = list(dict.fromkeys(k for f, k in x["seen"].items() if f not in wait))
    return fresh


def same_choice(root, acct, choice):
    """The user's answer for one account a broker's file lists: the key of the account typed by
    hand that it is, "new", or "ask" (take the answer back). Kept with the files that list it
    until they leave inbox/ (identify.py); the import writes it. ValueError when it cannot be."""
    import identify  # noqa: E402  update-dashboard/scripts
    reg = jload(layout.path(root, "accounts.json"), None) or {}
    x = next((x for x in broker_new(root, reg) if x["id"] == acct), None)
    if x is None:
        raise ValueError(f"no file in inbox/ lists an account {acct!r} the register does not have")
    if choice not in ("new", "ask") and choice not in [r["key"] for r in export_candidates(x, reg)]:
        raise ValueError(f"{choice!r} is not an account typed by hand that {x['name']} could be")
    identify.answer_account(root, x["files"], acct, None if choice == "ask" else choice)
    return x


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


def export_name(reg, x):
    """What an account a broker's file lists will be called in the register: the user's own name
    at the broker, the last digits added when another account there has that name."""
    used = {a.get("name") for a in reg.get("accounts", []) if a.get("inst") == x["inst"]}
    return x["name"] if x["name"] not in used else f"{x['name']} {digits(x['id'])[-4:]}"


def export_row(root, reg, x, role="grow"):
    """One account a broker's file lists (an `export_unknown` entry), added to `reg` in memory:
    the register row setup would write for a broker account, for what the money is for (the
    import's is always grow), covered by that broker's documents (the first one written when
    there is none). Returns the row; the caller writes the register."""
    name = export_name(reg, x)
    # The balance of an account read from the holdings is valued in the home currency, each
    # position at its own currency's rate (money.holdings_balances): so is the row. The
    # account's own currency (an IBKR base currency, a Wealthsimple USD account) is its
    # positions' to say.
    row = {"inst": x["inst"], "id": x["id"], "name": name, "kind": x["kind"], "cur": _home(root),
           "balance": None, "asof": None, "src": "holdings_latest.csv", "ledger": None, "feeds": ""}
    row["key"] = S.acc_key(row, {a["key"] for a in reg["accounts"]})
    row.update(S.default_axes(row))
    row["role"], row["reach"] = role, S.reach_for(row, role)
    reg["accounts"].append(row)
    _cover(reg, x, row)
    return row


def take_over(root, reg, x, row):
    """The account typed by hand `row` is the one a broker's file lists (`x`): it takes the
    broker's number and is covered by that broker's documents, and keeps its key, its name and
    what it is for. Its balance comes from the broker's files as soon as one gives it (`valued`):
    an activities export alone names the account and says no value, and the typed one stays."""
    row["id"], row["inst"] = x["id"], x["inst"]
    _cover(reg, x, row)
    return valued(root, x, row)


def valued(root, x, row):
    """`row` read from its broker's holdings from now on, when a file being imported values it."""
    if not {"holdings", "ibkr"} & set(x["exports"]):
        return False
    # the balance is the import's to write, from the holdings (update.refresh_holdings_copies)
    row.update(src="holdings_latest.csv", value="export", cur=_home(root), balance=None, asof=None)
    if x["kind"] not in ANY_INVEST:
        row["kind"] = x["kind"]
    row["reach"] = S.reach_for(row, row.get("role"))
    return True


def _cover(reg, x, row):
    """`row` covered by its broker's documents, the first of a kind written when there is none."""
    docs = [d for k in x["exports"] for d in _doc_for(reg, k, x["inst"], x["asof"])]
    docs += [d for d in _export_docs(reg, _family(x["exports"][0])) if d not in docs]
    for d in docs:
        if d.get("ep") in (None, x["inst"]) and row["key"] not in d.setdefault("covers", []):
            d["covers"].append(row["key"])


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


_FOR_FILE = {}


def candidates_for_file(root, file, reg):
    """The typed rows one file in inbox/ could be attached to (`candidates`, the same bank first):
    what the panel offers beside the file, so it offers only what attach takes (2026-12-16: it
    offered every typed row, a card's statement among chequing accounts). Kept for the life of
    the process by the file and the register, as the page is drawn again and again."""
    path = os.path.join(root, "inbox", os.path.basename(file))
    try:
        st = os.stat(path)
    except OSError:
        return []
    k = (path, st.st_size, st.st_mtime_ns, json.dumps(reg, sort_keys=True, default=str))
    if k not in _FOR_FILE:
        out = []
        for x in draft_of(root, file).get("accounts") or []:
            if known(x, reg) is None:
                out += [r for r in candidates(x, reg) if r not in out]
        _FOR_FILE[k] = out
    return _FOR_FILE[k]


def balance_of(root, row):
    """What net worth reads for one register row now: banks.json for a bank row, the register's
    own copy otherwise (the import keeps it in step, D14)."""
    if row.get("src") == "banks.json":
        banks = jload(layout.path(root, "banks.json"), {})
        hit = next((x for side in ("assets", "debts") for x in banks.get(side, []) if x.get("account") == row.get("name")), None)
        return (hit or {}).get("balance"), (hit or {}).get("asof")
    return row.get("balance"), row.get("asof")


def run(root, file=None, choice=None, write=False, name=None, kind=None, feeds=None, say=None, then_import=True):
    """The statements in inbox/ the register does not know (verbs.py). Returns `found` — one entry
    a new account: the account as the statement reads it, its file, and the typed rows it could be
    (`candidates`, the same bank first). With `choice` ("attach:KEY" or "new") and
    write, that one is done: `done` is "attached" or "added", with `key`, for an add `name` (the
    new account as every screen names it), and for an attach `before` / `after` ({balance, asof})
    and `diff`. `then_import` False is the app's: an account attached imports nothing — on the import
    page its file is checked with the rest, and Import writes it (2026-12-30); the dashboard is
    rebuilt, as after every write."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    reg_p = layout.path(root, "accounts.json")
    reg = jload(reg_p, None)
    res = {"found": [], "done": None, "key": None, "before": None, "after": None, "diff": None, "written": False}
    if reg is None:
        emit("  ✗ no accounts.json: this folder is not set up yet", loud_line=True)
        return verbs.result(res, 1, lines)
    # an account a broker's file lists is the import's to add (export_row), never offered here
    exported = export_unknown(root, reg, os.path.join(root, "inbox", os.path.basename(file)) if file else None)
    draft = draft_of(root, file)
    new = [x for x in draft.get("accounts") or [] if known(x, reg) is None
           and x.get("id") not in {e["id"] for e in exported}]
    for x in new:
        cands = candidates(x, reg)
        res["found"].append({"file": os.path.basename(file) if file else file_of(draft, x),
                             "account": brief(x), "candidates": [brief(r) for r in cands]})
    if not new:
        emit("Every account in inbox/ is already in the register, or is a broker's the import adds. Nothing to add.")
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
        # only an account this statement could be: the same side, kind, currency and number
        target = next((r for x in new for r in candidates(x, reg) if r.get("key") == key), None)
        if target is None:
            emit(f"  ✗ {key!r} is not a typed account this statement could be (the same side, kind, currency and number)",
                 loud_line=True)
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
        return _write(root, reg_p, reg, rows, built, target, keys, res, emit, lines, then_import)
    finally:
        if mine:
            jlock.release(root)


def _write(root, reg_p, reg, rows, built, target, keys, res, emit, lines, then_import=True):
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
        import names  # noqa: E402  update-dashboard/scripts: the new account as every screen names it
        res["name"] = names.account(rows["accounts"][0])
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
    if not then_import:
        # the import is the user's to press, later or not today: the dashboard shows the account now
        import afterwrite  # noqa: E402  update-dashboard/scripts
        return verbs.result(res, afterwrite.run(root, res, emit), lines)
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


def switch_format(root, file, write=False, say=None):
    """A file of an account the register has, of a kind none of its documents reads (identify
    `new_format`: an OFX download for an account whose statements were PDFs, or the other way):
    on the user's word, this kind of file is the account's from now on (2026-12-16, the
    maintainer; until then such a file could never be imported, and the app's import moved it to
    the Trash). A document for it is added, reading into the account's own ledger; a document of
    the other kind that carried this account alone ends at its last month filed (`until`), so it
    is no longer asked for. The account's history is untouched. Nothing is imported here: the file
    is now the account's like any other, and the check reads it, with its questions on their cards,
    before the import writes (2026-12-16, testing 1.11.3: it imported at once, past every card).
    Returns `done` ("switched"), `key` (the account), `doc` (the new document) and `ended` (the
    documents given an `until`)."""
    import identify  # noqa: E402  update-dashboard/scripts
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    reg_p = layout.path(root, "accounts.json")
    reg = jload(reg_p, None)
    res = {"done": None, "key": None, "doc": None, "ended": [], "written": False}
    path = os.path.join(root, "inbox", os.path.basename(file or ""))
    if reg is None or not file or not os.path.isfile(path):
        emit("  ✗ name one file in inbox/ (--file)", loud_line=True)
        return verbs.result(res, 1, lines)
    r = identify.name_file(path, reg)
    acc = next((a for a in reg.get("accounts", []) if a.get("key") == r.get("acct")), None)
    if r.get("code") != "new_format" or acc is None:
        emit(f"  ✗ {os.path.basename(path)} is not a new kind of file for an account the register has", loud_line=True)
        return verbs.result(res, 1, lines)
    # the file's account as its own reading drafts it, matched to the one identify named by the
    # number it prints (an OFX download drafts its number as `ofxId` and none as `id`)
    a4 = digits(acc.get("id"))[-4:]
    x = next((y for y in draft_of(root, file).get("accounts") or []
              if a4 and (digits(y.get("ofxId")) or digits(y.get("id"))).endswith(a4)), None)
    if x is None:
        emit(f"  ✗ {os.path.basename(path)} could not be read as {acc.get('name')}'s", loud_line=True)
        return verbs.result(res, 1, lines)
    built = S.build({"user": "—", "accounts": [x], "funds": [], "notOwned": []}, datetime.date.today().isoformat())
    rows = json.loads(built[layout.rel("accounts.json")])
    doc = next(d for d in rows["documents"] if d.get("parser") == x["doc"].get("parser"))
    fam = identify._family(doc.get("parser")) or doc.get("parser")
    # this kind again: the account's own document of it, ended when it came another way, goes on
    # (the two kinds may take turns, 2026-12-16); a new one only the first time
    again = next((d for d in reg.get("documents", []) if d.get("covers") == [acc["key"]] and d.get("until")
                  and d.get("parser") == doc.get("parser")), None)
    if again:
        doc = again
    else:
        doc["covers"] = [acc["key"]]
        if acc.get("ledger"):
            doc["into"] = acc["ledger"]
        keys = {d.get("key") for d in reg.get("documents", [])}
        k = f"{acc.get('name')} {digits(acc.get('id'))[-4:]} {fam.upper()}".strip()
        doc["key"], n = k, 2
        while doc["key"] in keys:
            doc["key"] = f"{k} {n}"; n += 1
        tags = {t for d in reg.get("documents", []) for t in d.get("tags", [])}
        doc["tags"] = [t if t not in tags else f"{t}_{fam.upper()}" for t in doc.get("tags") or []]
        if any(t in tags for t in doc["tags"]):
            emit(f"  ✗ the archive tag {doc['tags']} is already another document's", loud_line=True)
            return verbs.result(res, 1, lines)
    # the account's bank, not the reader's: an OFX download names none, and its draft says "OFX"
    # (2026-12-19, testing 1.11.4: the import page grouped the account under a heading "OFX")
    doc["ep"] = acc.get("inst") or doc.get("ep")
    filed = jload(layout.path(root, "filings.json"), {"filed": {}}).get("filed", {})
    ends = []
    for d in reg.get("documents", []):
        if d.get("covers") == [acc["key"]] and (identify._family(d.get("parser")) or d.get("parser")) != fam and not d.get("until"):
            last = max(filed.get(d["key"]) or [""])
            if last:
                ends.append((d, last))
    res.update(key=acc["key"], doc=doc["key"], ended=[{"doc": d["key"], "until": m} for d, m in ends])
    who = f"{acc.get('inst')} {acc.get('name')}"
    emit(f"=== {who}: {fam.upper()} from now on ===")
    emit(f"  {'takes up again' if again else 'adds'} {doc['key']!r}, read into {doc.get('into')}")
    for d, m in ends:
        emit(f"  {d['key']!r} is no longer asked for after {m}, its last month filed")
    if not write:
        emit("\n  nothing written. Run with --write to apply; the check reads the file after it.")
        return verbs.result(res, 0, lines)
    if x.get("ofxId"):
        acc["ofxId"] = x["ofxId"]
    for d, m in ends:
        d["until"] = m
    if again:
        doc.pop("until", None)
    else:
        reg["documents"].append(doc)
    jsave(reg_p, reg)
    fp = layout.path(root, "filings.json")
    fj = jload(fp, {"filed": {}})
    fj.setdefault("filed", {}).setdefault(doc["key"], [])
    jsave(fp, fj)
    res["done"], res["written"] = "switched", True
    emit(f"\n  → {doc['key']!r} reads {os.path.basename(path)} from now on. The check reads it next "
         f"(update.py . without --write, then --write with the answers).")
    import afterwrite  # noqa: E402  update-dashboard/scripts
    return verbs.result(res, afterwrite.run(root, res, emit), lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--file", help="one file in inbox/, when more than one is new")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--attach", metavar="KEY", help="the typed account this statement is (accounts.json key)")
    g.add_argument("--new", action="store_true", help="a new account")
    g.add_argument("--switch", action="store_true", help="this kind of file is the account's from now on (identify new_format)")
    g.add_argument("--same", metavar="ID=KEY", help="the broker's account ID is the typed account KEY, or ID=new for none of them")
    ap.add_argument("--name"); ap.add_argument("--kind"); ap.add_argument("--feeds")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.same:
        acct, _, choice = a.same.partition("=")
        try:
            x = same_choice(os.path.abspath(a.root), acct.strip(), choice.strip())
        except ValueError as e:
            print(f"  ✗ {e}"); return 1
        print(f"  → {x['name']} ({x['inst']}): {choice.strip()}. The import writes it: update.py . , then --write.")
        return 0
    if a.switch:
        r = switch_format(a.root, a.file, write=a.write, say=None if a.json else print)
        if a.json:
            print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
        return r["rc"]
    choice = f"attach:{a.attach}" if a.attach else "new" if a.new else None
    r = run(a.root, file=a.file, choice=choice, write=a.write, name=a.name, kind=a.kind, feeds=a.feeds,
            say=None if a.json else print)
    if a.json:
        print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
