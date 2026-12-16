#!/usr/bin/env python3
"""wizard.py — the setup as screens: what each one shows, and what the answers become.

The one setup, for both doors (2026-12-14): the app draws it as screens — Your details · Files
and accounts · Monthly income · Monthly spending · Goal · Build, then Categorize on the panel —
and the setup skill asks the same screens in chat, in the same order, from the same `state()`,
and builds through the same `apply()`. Each screen is drawn from the draft propose.py makes of
the first files, and the answers are written back into the draft's own shape, the answers file
the scaffold runs on. Nothing here invents a question: every screen is a field of
`setup-answers.json`, and a question the user skips stays unanswered (the key is left out, the
page says *Not set*).

A few things the app has no place for are the chat's to ask (CHAT_ONLY): what is held abroad,
the holding groups and their target ranges, someone repaying a loan, and an account added with
its own statement or bank-download map. `merge` carries them into the answers file as given;
the app never sends them.

    python3 .claude/skills/setup/scripts/wizard.py . --json        # the screens, from inbox/
    python3 .claude/skills/setup/scripts/wizard.py . --apply answers.json --write

state(root) reads; apply(root, answers, write) writes the answers file, runs the scaffold, the
rebuild and the first import — the skill's step 4 — and returns what each said. state() and
apply() both go through verbs.py like every other verb, so the app and this chat get the same
result. No file is needed: with an empty inbox/ the user types the accounts and today's
balances, and there is no first import.
"""
import argparse
import contextlib
import datetime
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard", "scripts"))
import layout  # noqa: E402
import verbs  # noqa: E402
import scaffold  # noqa: E402
import propose  # noqa: E402
import ready  # noqa: E402
import pay  # noqa: E402
import identify  # noqa: E402  the kinds of file the upload takes (ACCEPTS)

ROLES = [("buffer", "Cash on hand", "cash I spend from or keep on hand"),
         ("grow", "Long-term investments", "invested for the long run — the portfolio"),
         ("set-aside", "Set aside", "already has a purpose: a first home, an emergency fund"),
         ("none", "Non-financial assets", "a home, a car — counted, neither growing nor spent")]
IGNORE = {"README.txt", ".gitkeep", ".DS_Store"}


NOT_MINE = "not-mine"
# what an account added by hand can be: the kinds a file reads, and a home (2026-11-29)
ADD_KINDS = scaffold.CASH_KINDS | scaffold.DEBT_KINDS | scaffold.INVEST_KINDS | {"Property"}

# What only the chat asks (2026-12-14), carried into the answers file as given, in the shape
# scaffold.py reads (the setup skill's "What only the chat sets"): whole sections, and the fields an
# account row or a committed payment may carry beyond what a screen asks.
CHAT_ONLY = ("rules", "foreign", "counterparty")
CHAT_ONLY_ACCOUNT = ("cur", "src", "doc", "ledger", "feeds", "against", "id")


def can_disown(acc):
    """Only an account read off a broker's export, which lists every account the login can see:
    it has a number, and the only file it comes on is that shared export. A bank account with
    its own statement cannot be left out this way — its file would arrive every month with
    nowhere to go."""
    doc = acc.get("doc") or {}
    return bool(acc.get("id")) and acc.get("id") != "—" and acc.get("kind") in scaffold.INVEST_KINDS \
        and (not doc or doc.get("into") in ("holdings_latest.csv", "broker_activities.csv"))


def inbox_files(root):
    d = os.path.join(root, "inbox")
    return sorted(n for n in (os.listdir(d) if os.path.isdir(d) else []) if n not in IGNORE and not n.startswith("."))


def ready_lines(root):
    """ready.py's verdict, captured: it prints and returns an exit code."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            rc = ready.main(["ready.py", root])
        except SystemExit as e:
            rc = e.code or 0
    return rc, [l for l in buf.getvalue().splitlines() if l.strip()]


def is_demo(root):
    """A folder the setup is for: the demo's, a blank one, or one whose build did not finish."""
    return scaffold.is_demo(root) or setup_pending(root)


def setup_pending(root):
    """The scaffold wrote the folder and the rest of the build did not finish (profile.json
    `setupPending`). Until 2026-12-16 the scaffold's profile said the folder was set up from the
    moment it was written: a rebuild that failed after it left a half-built folder the setup
    refused to run over ("already somebody's") and the app opened on the monthly panel over it.
    Now the build is the setup's to finish, and run again, until it has."""
    try:
        return bool(json.load(open(layout.path(root, "profile.json"), encoding="utf-8")).get("setupPending"))
    except (OSError, ValueError):
        return False


def mark_pending(root, on):
    p = layout.path(root, "profile.json")
    prof = json.load(open(p, encoding="utf-8"))
    if on:
        prof["setupPending"] = True
    else:
        prof.pop("setupPending", None)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(prof, fh, ensure_ascii=False, indent=2); fh.write("\n")


def blocking(root, rc_ready=None):
    """What stops the setup before the first screen (2026-11-29: statements are optional, so only
    what a statement needs can stop it when there is one): Python too old, always; the PDF reader
    missing, only when a PDF is waiting in inbox/. Each a key the screen says in words."""
    r = ready.check(root)
    out = []
    if not r["python"]["ok"]:
        out.append("python")
    if not r["pdf"]["ok"] and any(f.lower().endswith(".pdf") for f in inbox_files(root)):
        out.append("pdf")
    return out


def draft_of(root):
    """propose.py's draft of inbox/. With nothing there it is still a draft — no account, every
    question open — and the screens ask what the files would have said (2026-11-29)."""
    inbox = os.path.join(root, "inbox")
    if os.path.isdir(inbox):
        return propose.run(root, say=None).get("draft")
    import tempfile
    with tempfile.TemporaryDirectory() as empty:
        return propose.run(root, inbox=empty, say=None).get("draft")


def screens(draft, today):
    """The screens, from the draft: what each shows and what it asks. Values are the draft's
    suggestions; `ask` is the question propose.py wrote, when it wrote one."""
    q = {x["id"]: x for x in (draft.get("_open") or [])}
    accounts = []
    for i, a in enumerate(draft.get("accounts") or []):
        accounts.append({"i": i, "inst": a.get("inst"), "name": a.get("name"), "kind": a.get("kind"),
                         "id": a.get("id"), "cur": a.get("cur"), "balance": a.get("balance"), "asof": a.get("asof"),
                         "role": a.get("role"), "seenAs": a.get("seenAs"),
                         "needsBalance": a.get("balance") is None,
                         # A bank's CSV names no currency (an OFX does): the user says which.
                         "askCur": (a.get("doc") or {}).get("parser") == "csv",
                         "doc": (a.get("doc") or {}).get("file"), "liability": a.get("kind") in scaffold.DEBT_KINDS,
                         # an account that came in on someone's export with no statement of its
                         # own can be said to be somebody else's money (the register's notOwned)
                         "canDisown": can_disown(a)})
    plan = draft.get("plan") or {}
    # an OFX download names its accounts by id, never the bank: the wizard asks the bank once per file
    ofx = []
    for x in (draft.get("_open") or []):
        if x["id"].startswith("ofx:"):
            f = x["id"][4:]
            ids = [i for i, a in enumerate(draft.get("accounts") or []) if a.get("ofxId")]
            ofx.append({"file": f, "accounts": ids, "ask": x.get("q")})
    closes = [int((a.get("doc") or {}).get("closes")) for a in draft.get("accounts") or []
              if isinstance((a.get("doc") or {}).get("closes"), int)]
    day = (max(closes) % 28) + 1 if closes else int(draft.get("importDay") or 1)
    return {
        # the name the statements carry is the user question's `suggest`, not the draft's `user`
        # (which stays None until answered); the first simulation showed an empty name field
        "user": {"suggest": draft.get("user") or (q.get("user") or {}).get("suggest"), "ask": (q.get("user") or {}).get("q")},
        "born": {"ask": (q.get("born") or {}).get("q")},
        "accounts": {"rows": accounts, "roles": [{"key": k, "label": l, "why": w} for k, l, w in ROLES],
                     "ask": (q.get("accounts") or {}).get("q"), "missing": (q.get("missing") or {}).get("q"),
                     "cash": (q.get("cash") or {}).get("q"), "kinds": sorted(ADD_KINDS)},
        "money": {"takeHome": {"suggest": plan.get("takeHome"), "ask": (q.get("pay") or {}).get("q"),
                               # each payer the files show, its deposit and how often it pays,
                               # and the deposits set aside, dated (pay.py): the screen draws a
                               # row a payer, each part of it correctable
                               "pay": [{k: x.get(k) for k in ("name", "per", "every", "sure", "extra", "stub")} for x in plan.get("pay") or []],
                               "often": [[k, pay.EVERY[k]] for k in pay.ORDER]},
                  "invest": {"suggest": plan.get("invest"), "ask": (q.get("invest") or {}).get("q")},
                  "everyday": {"suggest": plan.get("everyday"), "ask": (q.get("everyday") or {}).get("q")},
                  "planBase": {"suggest": plan.get("planBase") or plan.get("everyday"), "ask": (q.get("planBase") or {}).get("q")},
                  "pensions": {"ask": (q.get("pensions") or {}).get("q")}},
        "goal": {"ask": (q.get("fire") or {}).get("q")},
        "day": {"suggest": day, "closes": closes},
        "ofx": ofx,
        "files": draft.get("_told") or [],
        # Only what the app has a place for afterwards: a file nobody could name is given its
        # account on the monthly import. Anything abroad, someone paying back and the holding
        # groups were listed here too, to everyone, under "You can add these later" — and the
        # app has nowhere to add them (2026-12-08, the maintainer: "can they be set later?").
        # They stay in `_open` for the chat, which can.
        "later": [x for x in (draft.get("_open") or []) if x["id"] == "files" or x["id"].startswith("csv:")],
        "today": today,
    }


def state(root, say=None):
    """What the wizard draws (verbs.py): `demo` (whether this folder still holds the demo and so
    the wizard shows at all), `ready` (rc, lines), `blocking` (what stops the first screen),
    `files` in inbox/, the `draft` and the `screens` built from it — with no file too: then the
    user types the accounts and today's balances (2026-11-29)."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    today = datetime.date.today().isoformat()
    rc, rl = ready_lines(root)
    res = {"demo": is_demo(root), "ready": {"rc": rc, "lines": rl, **ready.check(root)}, "blocking": blocking(root),
           "files": inbox_files(root), "draft": None, "screens": None, "today": today,
           "accepts": list(identify.ACCEPTS)}
    who = "the demo is still here" if res["demo"] else "this folder is already somebody's"
    emit(f"=== setup — {who} · {len(res['files'])} file(s) in inbox/ ===")
    for l in rl:
        emit("  " + l)
    d = draft_of(root)
    if d:
        res["draft"] = d
        res["screens"] = screens(d, today)
        emit(f"  draft: {len(d.get('accounts') or [])} account(s), {len(d.get('_open') or [])} question(s)"
             + ("" if res["files"] else " — no file: the accounts and their balances are typed"))
    return verbs.result(res, 0, lines)


def _num(v):
    if v in (None, ""):
        return None
    try:
        return float(str(v).replace(",", "").replace("$", "").strip())
    except ValueError:
        return None


def merge(draft, answers, today):
    """The wizard's answers into the draft, in the answers file's own shape. A field left blank
    is left out (never 0, never a guess); the open questions are closed because the user has
    been through every screen — skipping is an answer the skill allows."""
    a = json.loads(json.dumps(draft))
    a.pop("_open", None)
    own = (answers.get("user") or "").strip()
    if own:
        a["user"] = own
    born = _num(answers.get("born"))
    if born and 1900 < born < 2100:
        a["born"] = int(born)
    else:
        a.pop("born", None)
    day = _num(answers.get("importDay"))
    if day and 1 <= day <= 28:
        a["importDay"] = int(day)
    # an OFX download's bank, said once per file, lands on every account the file named
    for f, bank in (answers.get("ofx") or {}).items():
        bank = (bank or "").strip()
        if not bank:
            continue
        for acc in a.get("accounts") or []:
            if acc.get("ofxId") and (acc.get("inst") in ("OFX", None) or (acc.get("doc") or {}).get("file") == f):
                acc["inst"] = bank
                if (acc.get("doc") or {}).get("file") == f:
                    acc["doc"]["ep"] = bank
    # accounts: a role per row, a name a user changes, a balance the exports do not carry
    not_mine = []
    for row in answers.get("accounts") or []:
        i = row.get("i")
        if not isinstance(i, int) or i >= len(a.get("accounts") or []):
            continue
        acc = a["accounts"][i]
        if row.get("name", "").strip():
            acc["name"] = row["name"].strip()
        if row.get("role") == NOT_MINE and can_disown(acc):
            not_mine.append(i)
            continue
        if row.get("role") in dict((k, l) for k, l, _ in ROLES) and acc.get("kind") not in scaffold.DEBT_KINDS:
            acc["role"] = row["role"]
            acc["reach"] = scaffold.reach_for(acc, row["role"])
        if row.get("cur") in ("CAD", "USD") and (acc.get("doc") or {}).get("parser") == "csv":
            acc["cur"] = row["cur"]
        if row.get("against"):                   # the chat's: the asset a debt sits on
            acc["against"] = row["against"]
        bal = _num(row.get("balance"))
        if bal is not None and acc.get("balance") is None:
            acc["balance"] = bal
            acc["asof"] = row.get("asof") or acc.get("asof") or today
    # "not mine": named in notOwned, so no figure counts it and the export that carries it is
    # still read (2026-11-12: an account held for someone else was in net worth because
    # the setup had no way to say so). The row stays in the draft — it may be the one that carries
    # the export's document — and scaffold.py leaves it out of the register.
    for i in not_mine:
        acc = a["accounts"][i]
        a.setdefault("notOwned", []).append({"id": acc["id"], "name": acc.get("name"), "inst": acc.get("inst"),
                                             "why": f"{today} setup: not the user's money", "asof": today})
    # accounts the files do not show: the user's word, with the balance they read off the app.
    # No `src` here: the scaffold decides it from what covers the row (a bank account no file
    # covers is a typed banks.json row, a TFSA a typed register row, a home `src` none). A blank
    # balance stays unknown (2026-11-29): the monthly panel asks for it.
    for row in answers.get("added") or []:
        if not (row.get("inst") or "").strip() or not (row.get("name") or "").strip():
            continue
        kind = row.get("kind") if row.get("kind") in ADD_KINDS else "Savings"
        bal = _num(row.get("balance"))
        acc = {"inst": row["inst"].strip(), "name": row["name"].strip(), "kind": kind, "id": "—", "cur": "CAD",
               "balance": (-abs(bal) if kind in scaffold.DEBT_KINDS and bal is not None else bal), "feeds": ""}
        if bal is not None:
            acc["asof"] = today
        # the chat's: an account abroad, one with its own statement or bank-download map, a debt
        # on an asset -- the fields a screen never sends, as given
        acc.update({k: row[k] for k in CHAT_ONLY_ACCOUNT if row.get(k) not in (None, "")})
        if kind not in scaffold.DEBT_KINDS:
            acc.update({k: v for k, v in scaffold.default_axes(acc).items() if k in ("role", "reach")})
            if row.get("role") in scaffold.CHOSEN_ROLES:
                acc["role"] = row["role"]; acc["reach"] = scaffold.reach_for(acc, row["role"])
        a.setdefault("accounts", []).append(acc)
    # the plan: flows
    plan = a.setdefault("plan", {})
    m = answers.get("money") or {}
    for k in ("takeHome", "invest", "everyday", "planBase"):
        v = _num(m.get(k))
        if v is not None:
            plan[k] = int(round(v))
        elif m.get(k, None) == "":
            plan.pop(k, None)
    # Pay as the user left it on the screen: one entry a payer, in the draft's order, each the
    # deposit and how often it comes. Income a month is their sum, worked out here and not taken
    # from the page, and the note beside it says what it is made of (pay.py). With no payer the
    # screen has one box for the month, and answers with no pay (the chat's) keep the amount
    # they give.
    paid = plan.pop("pay", None) or []
    given = m.get("pay") or []
    if given and pay.regular(paid):
        for x, ans in zip(paid, given):
            ans = ans if isinstance(ans, dict) else {"every": ans}
            per = _num(ans.get("per"))
            if x.get("per") is None and per is None:
                continue                         # a one-off: said, never a payer
            if per is not None:
                x["per"] = per
            if ans.get("every") in pay.EVERY:
                x["every"] = ans["every"]
            x["monthly"] = pay.monthly(x["per"], x["every"])
            # what the stub says, or what the user typed of it (2026-12-10): a part left empty
            # is None; a stub's figures changed by hand are the user's, `from` "typed"
            if isinstance(ans.get("stub"), dict):
                was = x.get("stub") or {}
                st = {k: _num(ans["stub"].get(k)) for k in pay.PARTS}
                if st["gross"] is not None and st["net"] is None:
                    # the screen works net out as it is typed; it is kept the same way
                    st["net"] = round(st["gross"] - sum(st[k] or 0 for k in pay.DEDUCTIONS), 2)
                if any(v is not None for v in st.values()):
                    same = was and all(st[k] == was.get(k) for k in pay.PARTS)
                    x["stub"] = dict(st, date=was.get("date"), **{"from": was.get("from") if same else "typed"})
                else:
                    x.pop("stub", None)
        whole = pay.total(paid)
        plan["payKept"] = pay.kept(paid)
        if whole:
            plan["takeHome"] = whole
            plan["takeHomeNote"] = pay.said(paid)
        else:
            plan.pop("takeHome", None)
            plan.pop("takeHomeNote", None)
    elif paid and (plan.get("takeHome") is None or abs(plan["takeHome"] - (pay.total(paid) or 0)) > 1):
        plan.pop("takeHomeNote", None)       # an amount of the user's own: the note was not about it
    committed = []
    for c in m.get("committed") or []:
        amt = _num(c.get("amount"))
        if not (c.get("name") or "").strip() or amt is None:
            continue
        row = {"name": c["name"].strip(), "amount": int(round(amt)), "afterFire": "keep" if c.get("afterFire", True) else "drop"}
        if c.get("until"):
            row["until"] = c["until"]
        if c.get("estimate"):
            row["estimate"] = True
        if c.get("pays"):                        # the chat's: the debt it repays
            row["pays"] = c["pays"]
        committed.append(row)
    if committed:
        plan["committed"] = committed
    rent = _num(m.get("imputedRent"))
    if rent:
        # asked in general words — monthly costs that begin once work stops — not as one
        # user's rent (2026-11-12): the flow keeps its key, and is named for what it is
        plan["imputedRent"] = int(round(rent))
        plan["laterName"] = "Costs that start later"
    goal = (answers.get("goal") or "").lower()
    if goal in ("yes", "no"):
        plan["fire"] = {"goal": goal == "yes", "asked": today}
    else:
        # skipped on the screen is "no for now", as the screen says and PRODUCT.md decides. Left
        # out, the page read "never asked" and showed FIRE to anyone with money invested, and the
        # first import asked the same question again (2026-11-12)
        plan["fire"] = {"goal": False, "asked": today, "skipped": True}
    pens = []
    for p in m.get("pensions") or []:
        mo, fr = _num(p.get("monthly")), _num(p.get("from"))
        if p.get("name") and mo and fr:
            # no source label: the page names where each pension's figure comes from by its
            # name (CPP: My Service Canada; OAS: worked out from years in Canada)
            pens.append({"name": p["name"], "monthly": int(round(mo)), "from": int(fr), "asof": today})
    if pens:
        a["pensions"] = pens
    for k in CHAT_ONLY:
        if answers.get(k):
            a[k] = answers[k]
    return a


def apply(root, answers, write=False, say=None):
    """Write the answers file, then the skill's step 4: scaffold → rebuild → the first import
    (verbs.py). Returns `answers` (the file as written), `written`, and each step's result."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    today = datetime.date.today().isoformat()
    res = {"answers": None, "written": False, "scaffold": None, "rebuild": None, "import": None}
    if not is_demo(root):
        emit("  ✗ this folder is already somebody's (findata/ is not the demo); the setup does not run over it", loud_line=True)
        return verbs.result(res, 1, lines)
    # No file is needed (2026-11-29): an empty inbox/ drafts no account, and the accounts the
    # user types are the workspace until a statement is attached to them (add_account.py).
    files = inbox_files(root)
    draft = draft_of(root)
    if not draft:
        emit("  ✗ no draft could be made from the files in inbox/", loud_line=True)
        return verbs.result(res, 1, lines)
    a = merge(draft, answers or {}, today)
    res["answers"] = a
    # No account, typed or from the files: the scaffold would refuse with a sentence the user
    # never sees (a screenshot alone in inbox/ ended on "the scaffold refused: 1", 2026-11-29).
    # Said here, in the user's words; `refused` lets the panel say it in their language
    # (strings.py w_refused_<key>).
    if not a.get("accounts"):
        res["refused"] = "no_accounts"
        emit("  ✗ no account yet: add one by hand with today's balance, or drop a bank or card statement "
             "(PDF or OFX) or a broker export (CSV), the kind FIRE Toad reads", loud_line=True)
        return verbs.result(res, 1, lines)
    if not a.get("user"):
        emit("  ✗ a name is needed: it is shown under the FIRE Toad wordmark", loud_line=True)
        return verbs.result(res, 1, lines)
    emit(f"=== setup — {a['user']}, {len(a.get('accounts') or [])} account(s), import day {a.get('importDay', 1)} ===")
    if not write:
        emit("  nothing written. Run with --write to build the workspace.")
        return verbs.result(res, 0, lines)
    dst = os.path.join(root, layout.rel("setup-answers.json"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(a, fh, ensure_ascii=False, indent=2); fh.write("\n")
    # a build that did not finish is run again over what it wrote: those ledgers are its own
    again = setup_pending(root)
    try:
        r = scaffold.run(root, answers=dst, write=True, force=again, say=emit)
    except SystemExit as e:  # scaffold's refusals (die) are SystemExit, the skill relies on that
        # die() carries its sentence (scaffold.Refused); the exit code alone said nothing
        why = getattr(e, "why", None) or (e.code if isinstance(e.code, str) else f"exit code {e.code}")
        emit(f"  ✗ the scaffold refused: {why}", loud_line=True)
        return verbs.result(res, 1, lines)
    res["scaffold"] = verbs.public(r)
    if r["rc"]:
        return verbs.result(res, r["rc"], lines)
    # set up only once the page is built: until then the folder stays the setup's
    mark_pending(root, True)
    import rebuild  # noqa: E402  update-dashboard/scripts
    import update  # noqa: E402
    rb = rebuild.run(root, write=True, say=emit)
    res["rebuild"] = verbs.public(rb)
    if rb["rc"]:
        emit("  ✗ the page could not be built; the setup can be run again", loud_line=True)
        return verbs.result(res, rb["rc"], lines)
    mark_pending(root, False)
    emit("")
    if not files:
        # nothing to import: the page runs on the typed balances, and the monthly import asks for
        # them each month until a statement arrives (status.py `balances`)
        emit("  no file in inbox/: no first import. The page shows the balances typed here.")
        res["written"] = True
        res["imported"] = None
        return verbs.result(res, 0, lines)
    # the first import leaves a file it cannot name in the folder and imports the rest (the
    # app's way, update.run); `imported` says whether it wrote, so the screen never calls a
    # page ready that holds none of the files
    r2 = update.run(root, write=True, say=emit, loud=emit, leave_unnamed=True)
    res["import"] = verbs.public(r2)
    res["written"] = True
    res["imported"] = r2["rc"] in (0, 2)
    return verbs.result(res, r2["rc"] if r2["rc"] in (0, 2) else r2["rc"], lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--apply", metavar="ANSWERS.json", help="the wizard's answers; with --write, build the workspace")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.apply:
        ans = json.load(open(a.apply, encoding="utf-8"))
        r = apply(a.root, ans, write=a.write, say=None if a.json else print)
    else:
        r = state(a.root, say=None if a.json else print)
    if a.json:
        print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
