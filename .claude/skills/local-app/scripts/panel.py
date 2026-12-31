"""panel.py — the monthly import as a page, in the user's language.

Server-rendered from what the scripts return (status.run() for the rows, confirm.run() for the
open questions, the newest imports.json record for the result), in the dashboard's own tokens so
it reads as the same product. It invents no row and no question: a row exists because the
register has a document or an account for it; a question because decisions.json holds it, with
the choices the scripts already attach (PRODUCT.md §6.11). Every sentence comes from
strings.py, in English or Chinese; the markup is templates/panel/panel.html.

The month's import is one page (2026-12-30, the maintainer; DESIGN.md 6a): a list, a bank a
block, each with what it still owes and the files added to it (month). The check runs by itself and
says beside each file what it adds or why it cannot be imported; Import is the one button; and when
it has run, the same page says how much was imported and what is left (month_done). It asks nothing
about categories: those questions are on the dashboard, beside what they are about (asks.placed).
Before that it was four cards named after the skill's internals (2026-11-06), five steps at once,
and from 2026-11-12 one step at a time — get the files, check and import, categorize, done.

The setup's last step is the same template with `first`: the questions the first import left, a
card at a time (qdata, drawn by the page).

`to_do` decides what the month has for the user, and with the import day where the app opens
(import_waits; server.py /open, 2026-12-04). The ways to the dashboard are plain links in this tab —
the dashboard's own way back is too — so going back and forth leaves one tab; only a link that
leaves the app (the download, a merchant looked up) opens another.
"""
import datetime
import html
import json
import re
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard", "scripts"))
sys.path.insert(0, os.path.join(SKILLS, "update-dashboard"))
sys.path.insert(0, os.path.join(SKILLS, "setup", "scripts"))
import add_account  # noqa: E402  the accounts typed by hand a first statement can be attached to
import ai  # noqa: E402  whether AI assist is on, for the first-time question and the cards
import categories  # noqa: E402
import asks  # noqa: E402  what a question can be answered with
import identify  # noqa: E402  which document each file in inbox/ is, by what it says
import layout  # noqa: E402  where a register file lives
import names as naming  # noqa: E402  what an account is called on every screen
from strings import t, months, js_strings, wizard_strings, day, day_s, wday, full_stop  # noqa: E402
import strings  # noqa: E402  W, the interview's words for what money is for
import languages  # noqa: E402  the language list and each language's row
import streak  # noqa: E402  months in a row with an import
try:
    from parsers import support  # noqa: E402  each bank's own download path, in each language
except Exception:  # noqa: BLE001  a workspace without the parsers package still gets a panel
    support = None

def e(s):
    return html.escape("" if s is None else str(s), quote=True)


def _support_how(lang, inst, fmt):
    if support is None:
        return None
    for r in getattr(support, "SUPPORT", []):
        if r.get("bank") == inst and r.get("format") == fmt and r.get("how"):
            h = r["how"]
            return languages.text(h, lang) if isinstance(h, dict) else h
    return None


def bank_how(lang, bank, parser):
    """The bank's own download path from parsers/support.py, in the user's language; a generic
    sentence when the table has no row for it. The path and nothing after it: that the file is
    dropped below is said once, under the card's heading (2026-12-30)."""
    fmt = "ofx" if parser == "ofx" else ("csv" if parser == "csv" else "pdf")
    h = _support_how(lang, bank, fmt)
    if h:
        return e(h) + e(full_stop(lang).strip())      # the bank's name is the heading above
    return e(t(lang, "how_bank_generic", bank=bank))


def export_how(lang, inst, kind):
    h = _support_how(lang, inst, kind)
    if h:
        return e(h) + e(full_stop(lang).strip())
    return e(t(lang, "how_bank_generic", bank=inst))


def typed_balance(lang, x, today):
    """One balance typed by hand (status.py `stated`): the account, the day its balance was last
    given, where to read it when the register keeps that (`capture`, which app and page — the
    account's own words, never a default), and the form (2026-12-19, testing 1.11.4: an account
    kept from a phone app had no date, and the page no longer said where to look)."""
    name = x.get("shown") or x.get("name") or ""
    where = (f'<small class="where">{e(t(lang, "capture_where", where=x["capture"]))}</small>'
             if x.get("capture") else "")
    a = (x.get("asof") or "")[:10]
    # the day as the rest of the panel says it, 「9月6日」, with the year when it is not this one's
    # (2026-12-22, testing main: it read 「截至 2026-09-06」)
    when = (day(lang, a) if a[:4] == str(today)[:4] else day_s(lang, a)) if re.match(r"\d{4}-\d{2}-\d{2}$", a) else (a or t(lang, "never"))
    return (f'<div class="bal"><b>{e(name)}</b>'
            f'<small>{e(t(lang, "asof", date=when))}</small>{where}'
            + balance_form(lang, x["account"], today) + '</div>')


def balance_form(lang, key, today):
    """The typed-balance form (balance.py behind it). An account kept from a phone app's screen
    (`capture`) is typed the same way: the app reads no screenshot (2026-12-18, the maintainer:
    「一并去掉」)."""
    return (f'<form class="bf" data-key="{e(key)}">'
            f'<input class="amt" id="amt-{e(key)}" inputmode="decimal" placeholder="{e(t(lang, "amount_ph"))}" aria-label="amount">'
            f'<input class="asof" id="asof-{e(key)}" type="date" value="{e(today)}" aria-label="as of">'
            f'<button type="button" class="btn sm primary sv">{e(t(lang, "save"))}</button></form>')


# ---------------------------------------------------------------- the import, on one page
def need_groups(lang, st, q=None):
    """What the month asks for, a bank at a time: {bank or broker: {"rows": [...], "adds": whether
    files come from it}}. A row is one document or account: `name`, `state` (todo, in, done),
    `lines` — what is still missing, each (sentence, how to download it, the question's key when
    the user can say it cannot be had) — and `key`, the document the files are named to
    (identify.py). The one judgement for the list, for what is left after an import and for
    whether the account can be closed (`acct`)."""
    open_ = {it.get("key") for it in (q or {}).get("items") or [] if it.get("kind") == "statement"}
    groups = {}

    def add(inst, **row):
        g = groups.setdefault(inst or "", {"rows": [], "adds": False})
        g["adds"] = g["adds"] or bool(row.get("key"))
        g["rows"].append({"key": None, "acct": None, "lines": [], "form": None, "files": [], **row})

    for b in st.get("statements") or []:
        for r in b.get("docs") or []:
            how, lines = bank_how(lang, b["bank"], r.get("parser")), []
            # what is still to fetch, the files already in the folder counted (status.still_missing)
            if r.get("missing"):
                lines.append((t(lang, "need_missing", what=months(lang, r["missing"])), how, None))
            for g in r.get("gaps") or []:
                k = "g:" + str(g.get("id") or "")
                lines.append((t(lang, "need_missing", what=gap_said(lang, g)), "" if lines else how, k if k in open_ else None))
            add(b["bank"], key=r["key"], name=r.get("shown") or r["key"], lines=lines, acct=next(iter(r.get("accounts") or []), None),
                state="todo" if lines else "in" if r.get("inbox") else "done")
    for x in st.get("exports") or []:
        # a bank's download of one account is that account, as on every screen (status.py
        # `shown`); a broker's file keeps its own word (2026-12-19, testing 1.11.4: after a switch
        # to OFX the account was "Primary Chequing 4471 OFX" under a heading "OFX")
        todo = x["state"] == "todo"
        add(x["from"], key=x["key"], name=x.get("shown") or t(lang, "list_sep").join(x.get("holds") or []) or doc_word(lang, x, x.get("kind")),
            lines=[(t(lang, "need_newer"), export_how(lang, x["from"], x.get("kind")), None)] if todo else [],
            state="todo" if todo else "in" if x["state"] == "inbox" else "done")
    for kind in ("screenshots", "balances"):
        for x in st.get(kind) or []:
            name = x.get("shown") or x.get("name") or ""          # names.py: one name on every screen
            todo = x["state"] != "ok"
            add(x.get("inst") or name, name=name, acct=x.get("account"), form=x.get("account"),
                lines=[(t(lang, "need_balance"), "", None)] if todo else [], state="todo" if todo else "done")
    return groups


def gap_said(lang, g):
    """A stretch with no statement between two filed ones: "between Sep 5 and Oct 4"."""
    return t(lang, "gap_between", **{"from": day_s(lang, g["from"]), "to": day_s(lang, g["to"])})


def balances(lang, st, groups):
    """The balances typed by hand, under a fold after the list: open while one of them is due."""
    stated = {x["account"]: x for x in st.get("stated") or []}
    due = [r["form"] for g in groups.values() for r in g["rows"] if r["form"] in stated and r["state"] == "todo"]
    if not stated:
        return ""
    forms = "".join(typed_balance(lang, stated[k], st.get("today") or "") for k in due + [k for k in stated if k not in due])
    return (f'<details class="more" id="balances"{" open" if due else ""}><summary>{e(t(lang, "other_balances", n=len(stated)))}</summary>'
            f'{forms}</details>')


def done_said(lang):
    return e(t(lang, "up_to_date"))


# One mark a row, left of its name, all the same size (2026-12-15, the maintainer chose it): a
# dashed ring for a file still to fetch, a ring with a check for one up to date, a page for one
# added and not yet imported — grey, for it is not done until the import reads it.
MARK = {
    "todo": '<svg viewBox="0 0 20 20" width="18" height="18"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="2.6 2.4"/></svg>',
    "done": '<svg viewBox="0 0 20 20" width="18" height="18"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M6.6 10.2l2.4 2.4 4.4-4.8" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "in": '<svg viewBox="0 0 20 20" width="18" height="18"><path d="M5.5 2.8h6l3.5 3.5v10.9H5.5z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="M11.3 2.8v3.7h3.7" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>',
}


def add_btn(lang, word, bank="", cls="lnk", say=""):
    """A button that opens the file picker (panel.html): `bank` is the block the files are added
    under, "" for the two at the foot of the list."""
    return (f'<button type="button" class="{cls}" data-add="{e(bank)}"' + (f' aria-label="{e(say)}"' if say else "")
            + f'>{e(word)}</button>')


def bank_block(lang, inst, g, act=True):
    """One bank or broker: its name with *Add files* beside it, and under it a row for each of its
    accounts and documents — a mark, the name, what is missing with the way to download it, and
    the files added, each with what the check says of it. A bank with nothing missing and nothing
    added is its first line alone, "Up to date" (2026-12-30, the maintainer chose the one list
    from three drawn). The whole block takes files dropped on it. `act` False is the list after an
    import: what is left, with nothing to press.

    The data-check-* attributes are for the selftest, which reads the rows by them and never by
    a class (2026-12-15: the list became li from tr, and a check that looked for tr.todo found
    none and took that for nothing missing). They say what a row is, not how it looks, so they
    stay when the look changes; tests/test_check_markers.py ties them to what the selftest reads."""
    rows, quiet = g["rows"], all(r["state"] == "done" and not r["files"] for r in g["rows"])
    items = "" if quiet else "".join(
        f'<li class="{r["state"]}" data-check-need="{r["state"]}"><span class="mk" aria-hidden="true">{MARK[r["state"]]}</span><div>'
        f'<span class="nm" data-check-name>{e(r["name"])}</span>'
        + "".join(f'<div class="sub">{e(said)}{ask_how(lang, how) if act else ""}{none_btn(lang, r["name"], k) if act and k else ""}</div>'
                  for said, how, k in r["lines"])
        + (f'<div class="sub">{done_said(lang)}</div>' if r["state"] == "done" and not r["files"] else "")
        + "".join(r["files"]) + '</div></li>' for r in rows)
    word = t(lang, "im_add")
    return (f'<section class="bank" data-bank="{e(inst)}"' + (' data-takes=""' if act else "") + '>'
            f'<div class="bh"><b>{e(inst)}</b>'
            + (f'<span class="upt" data-check-need="done">{done_said(lang)}</span>' if quiet else "")
            + (add_btn(lang, word, inst, say=f"{word} {inst}") if act and g["adds"] else "") + '</div>'
            + (f'<ul class="need" data-check-list="need">{items}</ul>' if items else "")
            + '<div class="said"></div>' + (f'<div class="dropsay" aria-hidden="true">{e(t(lang, "im_drop"))}</div>' if act else "") + '</section>')


def none_btn(lang, name, key):
    """"Cannot be obtained", beside a stretch with no statement: the one answer that settles it
    (decisions.json, owed.unavailable); left alone, it is asked about again at the next import."""
    word = t(lang, "im_none")
    return f'<button type="button" class="lnk" data-none="{e(key)}" aria-label="{e(word)} {e(name)}">{e(word)}</button>'


def ask_how(lang, text):
    if not text:
        return ""
    return (f'<span class="hq"><button type="button" class="lnk q" aria-expanded="false">{e(t(lang, "how_short"))}</button>'
            f'<span class="pop" role="tooltip" hidden>{text}</span></span>')


def ask(lang, r, reg, root):
    """The question for one file nothing names: which account it is. A statement of an account
    the register does not have can be attached to an account typed by hand or added as a new one
    (add_account.py, /api/account); anything else is one of the registered documents
    (identify.choose, /api/identify). The answer is kept for that file. A file that should not be
    here has Remove beside it, like every file (remove_btn)."""
    if r["code"] in ("empty", "not_yet"):
        return ""                             # nothing to import, or nothing that reads it yet: only Remove
    opts = []
    def group(label, rows):
        if rows:
            opts.append(f'<optgroup label="{e(label)}">' + "".join(f'<option value="{e(v)}">{e(x)}</option>' for v, x in rows) + '</optgroup>')
    if r["code"] == "new_account":
        # only the typed accounts this statement could be: the same side, kind, currency and
        # number, the same bank first (add_account.candidates) — what attach takes
        group(t(lang, "ask_typed"), [("attach:" + a["key"], naming.account(a))
                                     for a in add_account.candidates_for_file(root, r["name"], reg)])
        opts.append(f'<option value="new">{e(t(lang, "attach_new"))}</option>')
    elif r["kind"] != "image":
        group(t(lang, "ask_docs"), [("doc:" + d["key"], doc_label(lang, d, reg.get("accounts") or [])) for d in reg.get("documents", [])
                                    if identify.fits(d, r["path"])])
    if not opts:
        return ""                             # nothing it could be: no question with no right answer, only Remove
    # the file is named in the row's first cell: the list's first line does not name it again; a
    # screen reader, which reads the list alone, hears the question with the file in it
    q = t(lang, "attach_q", file=r["name"])
    return (f'<div class="ask" data-file="{e(r["name"])}"><select id="ask-{e(r["name"])}" aria-label="{e(q)}">'
            f'<option value="" selected disabled>{e(t(lang, "attach_pick"))}</option>{"".join(opts)}</select>'
            f'<button type="button" class="btn sm primary">{e(t(lang, "attach_go"))}</button><span class="note"></span></div>')


def export_new(lang, r, reg, fresh):
    """What becomes of each broker's account the register does not have, said beside one file that
    lists it — the one that values it, when there is one: added as a long-term investment, and
    nothing asked (update.broker_accounts; 2026-12-14, the maintainer), or, when an account typed
    by hand could be it, the question whether it is (2026-12-27, the maintainer chose it from three
    drawn: beside the file, before the import, and the file waits). Said, the answer stands there
    with a way to change it: nothing is written before the import. Returns (html, whether the
    file waits for an answer)."""
    out, asks = [], False
    for x in fresh:
        if r["name"] not in x["files"]:
            continue
        # called the way every screen will call it (names.py), as the import's sentence does
        name = naming.account({"name": add_account.export_name(reg, x), "id": x["id"]})
        asks = asks or bool(x["ask"])
        if r["name"] != next((f for f in x["files"] if x["seen"][f] != "activities"), x["files"][0]):
            if x["ask"]:
                out.append(f'<small>{e(t(lang, "same_wait", name=name))}</small>')
        elif x["ask"]:
            out.append(same_ask(lang, x, name, export_label(lang, r["path"])))
        else:
            if x["as_"]:
                acct, was = naming.account(x["as_"]), x["as_"].get("balance")
                said = t(lang, "same_set", name=name, acct=acct, before=whole(lang, was), after=whole(lang, x["worth"])) \
                    if None not in (was, x["worth"]) else t(lang, "same_set_na", name=name, acct=acct)
                # the row takes the file's bank or broker too (add_account.take_over)
                if add_account.other_inst(x["as_"], x):
                    said += t(lang, "sentence_gap") + t(lang, "same_inst", before=x["as_"]["inst"], after=x["inst"])
            else:
                said = t(lang, "export_new", name=name)
            change = same_box(x, [("ask", t(lang, "same_change"), "lnk", f'{t(lang, "same_change")} {name}')]) if x["said"] else ""
            out.append(f'<small>{e(said)}</small>{change}')
    return "".join(out), asks


def same_ask(lang, x, name, doc):
    """Whether an account a broker's file lists is one typed by hand: both by name, each with what
    it is worth where that is known, and one button for each account it could be."""
    who = lambda a: naming.account(a) if a.get("balance") is None else \
        t(lang, "same_acct", acct=naming.account(a), amount=whole(lang, a["balance"]))
    typed = t(lang, "list_sep").join(who(a) for a in x["ask"])
    key = ("same_q" if len(x["ask"]) == 1 else "same_q_of") + ("" if x["worth"] is None else "_worth")
    q = t(lang, key, doc=doc, name=name, typed=typed, **({} if x["worth"] is None else {"worth": whole(lang, x["worth"])}))
    btns = [(a["key"], t(lang, "same_yes", acct=naming.account(a)), "btn sm", None) for a in x["ask"]]
    return (f'<small>{e(q)}</small>'
            + same_box(x, btns + [("new", t(lang, "same_no"), "btn sm", None)]))


def whole(lang, v):
    """A balance in whole dollars: enough to tell two accounts apart."""
    return languages.cash(lang, v, 0)


def same_box(x, btns):
    return (f'<div class="same" data-account="{e(x["id"])}">'
            + "".join(f'<button type="button" class="{c}" data-choice="{e(k)}"' + (f' aria-label="{e(aria)}"' if aria else "")
                      + f'>{e(word)}</button>' for k, word, c, aria in btns)
            + '<span class="note"></span></div>')


def doc_word(lang, doc, kind=None):
    """A document's own word in the user's language: its `translations`, else — a broker's file
    the tool itself named (add_account.EXPORT_DOCS) — the tool's, which a register written before
    the tool had them does not carry (2026-12-16, testing 1.11.2: in Chinese, the list said
    "Wealthsimple Activities" and "Holdings"). A word the user typed stays as typed."""
    said = languages.own(doc, "key", lang)
    std = add_account.EXPORT_DOCS.get(kind or identify.export_of(doc or {}) or "")
    if said == (doc or {}).get("key") and std and std["key"] == said:
        said = languages.own(std, "key", lang)
    return said


def doc_label(lang, doc, accounts):
    """What a file was read as: one account's statement is that account (names.py),
    any other '<bank> <document>' in the user's language (identify.label, said in the panel's)."""
    if len(doc.get("covers") or []) == 1 and any(a.get("key") == doc["covers"][0] for a in accounts or ()):
        return identify.label(doc, accounts)
    # a pay stub's document is no bank's: its word alone ("Pay stub Pay stub")
    return doc_word(lang, doc) if doc.get("parser") == "paystub" else f"{doc.get('ep', '')} {doc_word(lang, doc)}".strip()


# the kind of file identify names a `new_format` file as, said as the formats strings.py names
NEW_FMT = {"ofx": "ofx", "statement": "pdf"}


def acct_name(reg, key):
    """An account as every screen names it (names.py), by its key in the register."""
    return naming.account(next((a for a in reg.get("accounts") or [] if a.get("key") == key), {"key": key}))


def kinds_of(lang, reg, keys, but=None):
    """The kinds of file the register has these accounts come as, as strings.py names them
    ("PDF statements", "OFX downloads"), `but` left out: a document not ended first, one ended
    only when every one is. "" when none can be read (a file read by hand), and then no kind is
    said (2026-12-18, the maintainer: read from the data, never a kind assumed)."""
    fam = lambda d: identify._family(d.get("parser")) or ("csv" if (d.get("file") or "").lower().endswith(".csv") else None)
    mine = [d for d in reg.get("documents", []) if set(keys) & set(d.get("covers") or []) and fam(d) not in (None, but)]
    old = sorted({fam(d) for d in ([d for d in mine if not d.get("until")] or mine)})
    return t(lang, "list_sep").join(t(lang, "fmt_" + o) for o in old)


def why_said(lang, r, reg):
    """Why a file is not imported as it is, in the user's language, naming what the file's
    reading found — the account, the bank, the kinds of file — and never "this kind" or "these
    accounts" (2026-12-18, the maintainer). "" for a file with no reason to give."""
    code = r.get("code")
    if code not in identify.WHY:
        return ""
    about, n = r.get("about") or {}, r.get("name") or ""
    if code == "new_format" and r.get("acct"):
        acct = acct_name(reg, r["acct"])
        old = kinds_of(lang, reg, [r["acct"]], but=NEW_FMT.get(r.get("kind")))
        return t(lang, "why_new_format", file=n, acct=acct, old=old) if old else t(lang, "why_new_format_na", file=n, acct=acct)
    if code == "not_yet" and about.get("bank"):
        return t(lang, "why_not_yet", bank=about["bank"])
    if code == "no_ofx_doc" and about.get("accts"):
        accts = t(lang, "list_sep").join(acct_name(reg, k) for k in about["accts"])
        kinds = kinds_of(lang, reg, about["accts"], but="ofx")
        return t(lang, "why_no_ofx_doc" if kinds else "why_no_ofx_doc_na", accts=accts, kinds=kinds, new=t(lang, "fmt_ofx"), file=n)
    if code in identify.ABOUT or code == "new_format":
        return ""                             # nothing named to say it with: the row's own line says enough
    return t(lang, "why_" + code)


def new_format(lang, r, reg):
    """A file of an account the register has, of a kind none of its documents reads (identify
    `new_format`): one button, which adds a document for this kind and ends the other kind
    (add_account.switch_format, /api/account choice "switch"); nothing is imported then, and the
    check reads the file with the rest. The kind last confirmed is the account's: a PDF brought
    again later is confirmed the same way (2026-12-16, the maintainer: confirm, no second question).
    Both kinds are named as the data has them, the one before from the account's own documents and
    the one after from this file; when the one before cannot be read, only the one after is said
    (2026-12-18, the maintainer: no fixed wording, no "this kind"). Returns (what it is, the rest),
    or None when the file's kind is not one strings.py names, and it is asked as any other."""
    new = NEW_FMT.get(r.get("kind"))
    if new is None or not r.get("acct"):
        return None
    acct, now = acct_name(reg, r["acct"]), t(lang, "fmt_" + new)
    old = kinds_of(lang, reg, [r["acct"]], but=new)
    # what it was, when the account's documents say; what it becomes is the button's (2026-12-30)
    was = f'<small>{e(t(lang, "fmt_ask", old=old))}</small>' if old else ""
    return (t(lang, "fmt_is", acct=acct, fmt=now),
            f'{was}<div class="fmt" data-file="{e(r["name"])}">'
            f'<button type="button" class="btn sm primary" data-switch>{e(t(lang, "fmt_yes", new=now))}</button>'
            f'<span class="note"></span></div>')


def export_label(lang, path):
    """What a broker's file with no document yet is: '<broker> <document>' in the user's
    language, the document the import writes for it (add_account.EXPORT_DOCS)."""
    kind = identify.sniff_csv(path)
    if kind not in add_account.EXPORT_DOCS:
        return None
    return f'{identify.EXPORTS[kind]["inst"]} {languages.own(add_account.EXPORT_DOCS[kind], "key", lang)}'


def remove_btn(lang, name):
    """Remove, beside a file the user added: the file leaves the app (POST /api/trash; it goes to
    the computer's Trash, trash.py). One way to take a file away, wherever a file is listed: here,
    beside a file an import held back, and on the setup's screen (2026-12-08)."""
    word = t(lang, "file_remove")             # a screen reader hears which file: every row's button reads the same
    return f'<button type="button" aria-label="{e(word)} {e(name)}" class="lnk rm-file" data-file="{e(name)}">{e(word)}</button>'


def upload_said(lang, f):
    """What became of one uploaded file (server.save_inbox), in the page's language: the list
    shows what POST /api/inbox says and keeps no wording of its own (2026-12-26)."""
    word = t(lang, {"saved": "saved", "already there": "already"}.get(f.get("state"), "refused"))
    more, name = f.get("label") or "", f.get("name") or ""
    if f.get("code") == "format":
        ext = os.path.splitext(name)[1].lstrip(".")
        more = t(lang, "refused_format", type=ext.upper()) if ext else t(lang, "refused_format_na", file=name)
    elif f.get("code") in ("same_name", "name"):
        more = t(lang, "refused_" + f["code"], file=name)
    return word + (t(lang, "label_colon") + more if more else "")


def held_said(lang, o, dflt=""):
    """Why the import keeps a file back or stops (update.py plan.hold, plan.stop), in the user's
    language: its key, with the days and amounts it names written the way the language writes them."""
    if not (o or {}).get("t"):
        return dflt
    def val(v):
        if isinstance(v, list):
            # the versions of one statement, each said by its own key; else names, as a list
            return t(lang, "h_version_sep").join(held_said(lang, x) for x in v) if v and isinstance(v[0], dict) else t(lang, "list_sep").join(map(str, v))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)):
            return day(lang, v)
        m = re.fullmatch(r"([\u2212-]?)\$([\u2212-]?)([\d,]+(\.\d+)?)", str(v))
        if m:
            return languages.cash(lang, float(m[3].replace(",", "")) * (-1 if m[1] or m[2] else 1), 2 if m[4] else 0)
        return v
    return t(lang, o["t"], **{k: val(v) for k, v in o.items() if k not in ("t", "asks", "key")})


def file_line(lang, r, cls, said, more="", act=True):
    """One file, under the account it was read as: its name and what it is waiting for in one
    line, *Remove* beside it, and under it what the user is asked or told."""
    return (f'<div class="file {cls}" data-check-file="{cls}"><div class="fl"><span>{e(r["name"])}'
            + (f'{e(t(lang, "comma"))}<span class="is">{e(said)}</span>' if said else "") + '</span>'
            + (remove_btn(lang, r["name"]) if act else "") + f'</div>{more}</div>')


def balance_ask(lang, o):
    """The balance a download does not carry, asked beside it: one field for each account in it
    (server.do_import keeps what is typed for the import that follows)."""
    asks = o.get("asks") or []
    def field(a):
        i, name = f'bal-{a["key"]}', f'<span>{e(a["acct"])}</span>' if len(asks) > 1 else ""
        return (f'<label for="{e(i)}">{name}<input type="text" inputmode="decimal" id="{e(i)}" data-key="{e(a["key"])}" autocomplete="off" '
                f'placeholder="{e(t(lang, "amount_ph"))}" aria-label="{e(t(lang, "bal_ask", acct=a["acct"]))}"></label>')
    return ('<div class="bal-ask">' + "".join(map(field, asks))
            + f'<button type="button" class="btn sm primary">{e(t(lang, "attach_go"))}</button><span class="note"></span></div>')


def named_file(lang, r, reg, res, listed, waits, act):
    """A file the register can name, as its line says it. `res` is what the look read (update.py:
    `held`, `by_hand`, `per`), None while the look is still to run; after an import (`act` False),
    what the import did with it."""
    n = r["name"]
    if waits:                                # an account in it may be one typed by hand
        return file_line(lang, r, "asks", t(lang, "same_h"), listed if act else "", act)
    if res is None or r.get("pending"):
        return file_line(lang, r, "wait", t(lang, "im_checking"), listed, act)
    i = next((i for i, h in enumerate(res.get("held") or []) if h[0] == n), None)
    if i is not None:
        o = (res.get("held_t") or [])[i] or {}
        why = held_said(lang, o, res["held"][i][1])
        if o.get("t") in ("h_needs_balance", "h_balance_off"):
            return file_line(lang, r, "asks", "", f'<small>{e(why)}</small>' + (balance_ask(lang, o) if act else ""), act)
        # a statement for an account that was closed (2026-12-06): the account opened again is the other way on
        reopen = (f'<button type="button" class="btn sm" data-reopen="{e(o["key"])}">{e(t(lang, "held_reopen", acct=o.get("acct") or o["key"]))}</button>'
                  if act and o.get("t") == "h_closed" and o.get("key") else "")
        return file_line(lang, r, "bad", t(lang, "im_bad", why=why), reopen, act)
    of = next((c[1] for c in res.get("copies") or [] if c[0] == n), None)
    if of:
        return file_line(lang, r, "never", t(lang, "im_copy", file=of), "", act)
    if any(b[0] == n for b in res.get("by_hand") or []):
        return file_line(lang, r, "bad", t(lang, "im_bad", why=t(lang, "im_by_hand")), "", act)
    if not act:
        return file_line(lang, r, "wait", t(lang, "im_late"), "", act)
    per = (res.get("per") or {}).get(n) or {}
    if not per:                              # the look stopped before it: why is said once, under the list
        return file_line(lang, r, "ok", "", listed)
    if per["n"]:
        said = t(lang, "im_new", n=per["n"])
    elif r.get("already"):
        # imported before: that nothing is recorded twice (2026-12-19, the maintainer chose it
        # from three drawn); the import reads it as always
        said = t(lang, "file_already", date=day(lang, r["end"]))
    else:
        said = t(lang, {"holdings": "im_holdings", "balance": "im_balance"}.get(per["kind"], "im_ready"))
    return file_line(lang, r, "ok", said, listed)


def unnamed_file(lang, r, reg, root, act):
    """A file nothing names, above the banks. Three things, said apart (2026-12-15: all were a red
    "Not recognised", a question the user could answer looking like a failure): a file that can
    never be imported as it is (identify.never), grey, and the import moves it to the Trash; a
    PDF this computer cannot read yet, grey, kept; and a file the user can name, a question, in amber."""
    small = lambda x: f'<small>{e(x)}</small>' if x else ""
    fmt = new_format(lang, r, reg) if r["code"] == "new_format" else None
    if fmt:
        return file_line(lang, r, "asks", fmt[0], fmt[1] if act else "", act)
    why = why_said(lang, r, reg)
    if identify.never(r, reg):
        return file_line(lang, r, "never", t(lang, "file_never"), small(t(lang, "sentence_gap").join(x for x in (why, t(lang, "file_never_bin")) if x)), act)
    q = ask(lang, r, reg, root)
    cls, said = ("later", "file_later") if r["code"] == "pypdf" else ("asks", "file_asks") if q else ("never", "file_never")
    return file_line(lang, r, cls, t(lang, said), small(why) + (q if act else ""), act)


def place_files(lang, root, groups, res, via=None, act=True):
    """Every file in the folder put where it belongs: under its account's row in `groups` (a row
    of its own when the month asks nothing of that document: a pay stub, a broker's first file, a
    closed account's statement), or, when nothing names it, in the list above the banks. A file
    is filed by what it says, whichever bank it was added under (`via`: file -> bank); when the two
    differ the line says so. Each file is named from what is kept (identify.py, 1.5.0): the page
    never reads a PDF. Returns {"top": the unnamed files, "ready": how many the import can read,
    "pending": whether one is still to be read}."""
    files, reg = identify.inbox(root, read=False), identify.load_register(root)
    accounts, by_doc = reg.get("accounts") or [], {r["key"]: (g, r) for g, x in groups.items() for r in x["rows"] if r["key"]}
    fresh = add_account.broker_new(root, reg) if any(r["code"] == "new_export" or r["label"] and
                                                         identify.export_of(r["doc"] or {}) for r in files) else []
    top, ready = [], 0
    for r in files:
        first = r["code"] == "new_export" and export_label(lang, r["path"])     # a broker's first file: the import adds its accounts
        if not (r["label"] or first or r["pending"]):
            top.append(unnamed_file(lang, r, reg, root, act)); continue
        listed, waits = export_new(lang, r, reg, fresh)
        ready += not waits
        line = named_file(lang, r, reg, res, listed, waits, act)
        if r["pending"]:                         # the import reads it, whatever the page has seen yet
            top.append(line); continue
        doc = r["doc"] or {}
        if first:
            kind = identify.sniff_csv(r["path"])
            key, bank, name = "new:" + kind, identify.EXPORTS[kind]["inst"], languages.own(add_account.EXPORT_DOCS[kind], "key", lang)
        else:
            one = next((a for a in accounts if a.get("key") == (doc.get("covers") or [None])[0]), {})
            key, name = doc["key"], doc_label(lang, doc, accounts) if one and len(doc["covers"]) == 1 else doc_word(lang, doc)
            bank = one.get("inst") or (name if doc.get("parser") == "paystub" else doc.get("ep") or name)
        if key not in by_doc:
            g = groups.setdefault(bank, {"rows": [], "adds": True})
            g["rows"].append({"key": key, "acct": None, "lines": [], "form": None, "files": [], "name": name, "state": "in"})
            by_doc[key] = (bank, g["rows"][-1])
        bank, row = by_doc[key]
        was = (via or {}).get(r["name"])
        if act and was and was != bank:
            row["files"].append(f'<small class="via">{e(t(lang, "im_via", bank=was, acct=bank))}</small>')
        row["files"].insert(len(row["files"]) - bool(act and was and was != bank), line)
    return {"top": top, "ready": ready, "pending": any(r["pending"] for r in files)}


def month(base, root, st, q, rec, job, lang, look=None, via=None, done=False):
    """The month's import, on one page (2026-12-30, the maintainer; it was two steps, then three
    states of them): the banks, each with what it still owes and the files added to it, what the
    check says of each file beside it, and Import. The page takes it again from the server
    (GET /api/month) after everything that changes it — a file added or taken out, an account said,
    the check ended — and puts it in place of the one it shows, so nothing on the page is worked
    out twice and the page is never loaded again.

    `look` is the check's result while the folder is still what it checked (server.fresh_look);
    without it the files say "checking" and the page runs one. `done` is the end of the import just
    run: how much was imported, and what is left. No question about a category is asked here:
    they are on the dashboard, beside what they are about (asks.placed)."""
    groups = need_groups(lang, st, q)
    if done and (job or {}).get("verb") == "import" and job.get("write") and job.get("result"):
        return month_done(base, root, st, rec, job, lang, groups)
    put = place_files(lang, root, groups, look, via)
    need = any(r["state"] == "todo" for g in groups.values() for r in g["rows"])
    hint = ""
    if need:
        hint = t(lang, "im_hint")
    elif not (put["ready"] or put["top"]) and st.get("importDay"):
        # the date it next comes, 「1月1日」, not the bare day of the month (2026-12-22: 「下次导入日 1」)
        nxt = next_import_day(st["importDay"], datetime.date.fromisoformat(st.get("today") or datetime.date.today().isoformat()))
        hint = t(lang, "v1_day") + t(lang, "label_colon") + day(lang, nxt.isoformat())
    stopped = [held_said(lang, o, s_) for o, s_ in zip((look or {}).get("stopped_t") or [], (look or {}).get("stopped") or [])]
    # the check's own count, once there is one: a file held back is not promised an import
    n = put["ready"] if look is None else 0 if stopped else look.get("filed") or 0
    writing = bool(job and job.get("verb") == "import" and job.get("write") and not job.get("done"))
    go = ""
    if n:
        go = (f'<button type="button" class="btn primary big" id="go" data-busy="{e(t(lang, "v2_run", n=n))}"{"" if look is not None else " disabled"}>'
              f'{e(t(lang, "v2_h", n=n))}</button>')
    acct = any(r["acct"] and r["state"] == "todo" for g in groups.values() for r in g["rows"])
    # the quiet banks last: what is left to do reads first, in the order the register has
    order = sorted(groups.items(), key=lambda x: all(r["state"] == "done" and not r["files"] for r in x[1]["rows"]))
    return (f'<div class="card" id="month" data-check-view="list" data-look="{int(bool(put["ready"]) and look is None)}" '
            f'data-pending="{int(put["pending"])}" data-writing="{int(writing)}">'
            f'<h2>{e(t(lang, "subtitle"))}</h2>' + (f'<p class="q">{e(hint)}</p>' if hint else "")
            + '<div class="said" data-for=""></div>'
            + (f'<div class="top" data-check-list="unnamed">{"".join(put["top"])}</div>' if put["top"] else "")
            + "".join(bank_block(lang, inst, g) for inst, g in order)
            + f'<p class="adds">{add_btn(lang, "+ " + t(lang, "im_add_stub"))}{add_btn(lang, "+ " + t(lang, "im_add_other"))}</p>'
            + "".join(f'<p class="err" data-check-stopped>{e(x)}</p>' for x in stopped)
            + '<p class="err" id="ierr"></p>' + (f'<div class="act end">{go}</div>' if go else "")
            # An account no longer used shows up as a row that asks for something every month: the way
            # to close it, on the dashboard's Accounts page, is said once (2026-12-15)
            + (f'<p class="fine">{e(t(lang, "no_longer"))} <a href="{e(base)}/?lang={e(lang)}#p=acct">{e(t(lang, "no_longer_go"))}</a></p>' if acct else "")
            + balances(lang, st, groups) + '</div>')


def month_done(base, root, st, rec, job, lang, groups):
    """The end of an import, in place of the list: how many files and entries, then what is left —
    a statement still missing, a file not imported and why. With nothing left, the toad of the
    logo beside it (the page hops it once) and, from the second month in a row, how long the run
    is (2026-12-02; DESIGN.md 5e): a run of one says nothing, and a broken run is never mentioned.
    With something left there is no toad: "the import is done" over a month with three accounts'
    statements missing read as the month being complete (2026-12-11)."""
    res = job["result"]
    put = place_files(lang, root, groups, res, act=False)
    left = {}
    for inst, g in groups.items():
        rows = [r for r in g["rows"] if r["state"] == "todo" or r["files"]]
        if rows:
            left[inst] = dict(g, rows=rows)
    short = bool(left or put["top"])
    said = t(lang, "v2_done", n=res.get("filed") or 0)
    if res.get("entries"):
        said += t(lang, "comma") + t(lang, "im_entries", n=res["entries"])
    head = f'<h2 data-check-done="{"short" if short else "complete"}">{e(said)}</h2>'
    if not short:
        n = streak.months(import_days(root))
        run = f'<p class="q">{e(t(lang, "done_run", n=n))}</p>' if n >= 2 else ""
        toad = TOAD.replace("<svg ", '<svg class="toad" ', 1)      # the class is what the page sizes and hops
        head = f'<div class="donehd">{toad}<div>{head}{run}</div></div>'
    back = f'<button type="button" class="btn" data-back>{e(t(lang, "im_back"))}</button>' if short else ""
    return (f'<div class="card" id="month" data-check-view="done" data-look="0" data-pending="0" data-writing="0">{head}'
            + (f'<div class="top" data-check-list="unnamed">{"".join(put["top"])}</div>' if put["top"] else "")
            + "".join(bank_block(lang, inst, g, act=False) for inst, g in left.items())
            # a second copy is out of the folder and leaves nothing to do: said, and not counted as left
            + "".join(file_line(lang, {"name": a}, "never", t(lang, "im_copy", file=b), "", False) for a, b in res.get("copies") or [])
            + binned(lang, job)
            + f'<div class="act end">{back}<a class="btn primary" href="{e(base)}/?lang={e(lang)}" data-dash>{e(t(lang, "open_dash"))}</a></div></div>')


# ---------------------------------------------------------------- the questions, for the setup's last step
def choices_for(item):
    return asks.choices(item.get("kind"), item.get("credit"), item.get("spent"), (item.get("facts") or {}).get("ask"))


def money_s(v, lang=languages.BASE):
    try:
        return languages.cash(lang, v)
    except (TypeError, ValueError):
        return str(v)


def say(lang, it):
    """The question in the user's language, from the facts the import recorded; the stored
    English sentence when there are none (items from before the facts, or kinds without them)."""
    f = it.get("facts") or {}
    k = f.get("kind")
    # a date is said the way the cards say it, with its weekday: "Tue Aug 11", not "2026-08-11"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(f.get("date") or "")):
        f = dict(f, date=wday(lang, f["date"]))
    if k == "credit":
        d = f.get("date") or ""
        if f.get("sender"):
            return t(lang, "qs_credit_named", amount=money_s(f.get("amount"), lang), date=d, who=str(f["sender"]).title())
        return t(lang, "qs_credit", amount=money_s(f.get("amount"), lang), date=d)
    if k == "sent":
        return t(lang, "qs_sent", amount=money_s(f.get("amount"), lang), date=f.get("date") or "")
    if k == "account":
        key = "qs_account_to" if f.get("way") == "to" else "qs_account_from"
        return t(lang, key, amount=money_s(f.get("amount"), lang), date=f.get("date") or "", desc=f.get("desc") or "")
    if k == "merchant":
        if f.get("starter"):
            return t(lang, "qs_merchant_starter", merchant=f.get("merchant"), cat=categories.label(f["starter"], lang))
        return t(lang, "qs_merchant", merchant=f.get("merchant"))
    if k == "statement":
        return t(lang, "qs_statement", doc=f.get("doc") or "", **{"from": day_s(lang, f.get("from")), "to": day_s(lang, f.get("to"))},
                 diff=money_s(f.get("diff"), lang))
    if k == "pay":
        # pay is said the way the setup said it: whole dollars unless there are cents
        pay_s = lambda v: "" if v is None else languages.cash(lang, v, 0 if float(v) == int(float(v)) else 2)
        return t(lang, "qs_pay_" + f.get("ask", "changed"), payer=f.get("payer") or "", old=pay_s(f.get("old")),
                 new=pay_s(f.get("new")), date=day_s(lang, f.get("last")))
    if k == "fire" or it.get("kind") == "fire":
        return t(lang, "qs_fire")
    return it.get("what") or ""


def option_label(lang, c):
    """What a choice is called on screen: a category's name, or the money words, in the language."""
    if c in categories.CATEGORIES:
        return categories.label(c, lang)
    return t(lang, "opt_" + c) if ("opt_" + c) in __import__("strings").S else c


def doc_names(root):
    """The import named a statement by its document without the number ("Chequing statement to
    Sep 5"); the panel names it the way the list does, as its account ("Primary Chequing ·4471",
    names.py), so a card says which account, not which kind (2026-11-17, 2026-12-11). A word two
    documents share maps to "": it names no account, and none is said (2026-12-16)."""
    try:
        reg = json.load(open(layout.path(root, "accounts.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for d in reg.get("documents") or []:
        k = str(d.get("key") or "")
        short = re.sub(r"\s*\d+$", "", k)
        out.setdefault(short, []).append(d)
    accounts = reg.get("accounts") or []
    return {short: identify.label(ds[0], accounts) if len(ds) == 1 else "" for short, ds in out.items()
            if len(ds) > 1 or identify.label(ds[0], accounts) != short}


def qdata(q, lang="en", names=None, root=None):
    """What the deck draws: every open item with its choices, and the spending totals the Other
    share is computed from. The page groups them — money first, then the merchants with a
    suggestion, then the unknown ones as cards by amount."""
    items = []
    try:
        accounts = json.load(open(layout.path(root, "accounts.json"), encoding="utf-8")).get("accounts") or [] if root else []
    except (OSError, ValueError):
        accounts = []
    by_key = {a.get("key"): a for a in accounts if a.get("key")}
    by_ledger = {a.get("ledger"): a for a in accounts if a.get("ledger")}
    for it in (q or {}).get("items") or []:
        d = dict(it)
        d["choices"] = choices_for(it)
        if it.get("credit") and d.get("suggest"):
            d["suggest"] = asks.INCOMING.get(d["suggest"], d["suggest"])
        d["text"] = say(lang, it)
        # which account, said once: by its key (the import writes it beside each row's question),
        # else by the ledger a credit lands in, else by the statement's words when only one
        # document has them; a word two documents share names none, and nothing is said rather
        # than the wrong one (2026-12-16, testing 1.11.2)
        cr = it.get("credit")                       # the row a credit lands on, or only "money in"
        acc = by_key.get(it.get("account")) or by_ledger.get(cr.get("ledger") if isinstance(cr, dict) else None)
        m = re.match(r"^(.*) statement to ", str(it.get("source") or ""))
        if acc:
            d["acct"] = naming.account(acc)
        elif m:
            d["acct"] = (names or {}).get(m.group(1), m.group(1))
        d["labels"] = {c: option_label(lang, c) for c in d["choices"]}
        d["labels"].update({x: option_label(lang, x) for x in (d.get("default"), d.get("suggest")) if x})
        items.append(d)
    return {"items": items, "spendTotal": (q or {}).get("spendTotal") or 0, "otherTotal": (q or {}).get("otherTotal") or 0,
            # for the cards: the user's own use of each category (the order of the buttons), what
            # the open merchants come to (the share still to sort) and what was answered "not sure"
            "catUse": (q or {}).get("catUse") or {}, "openOther": (q or {}).get("openOther") or 0,
            "unsure": (q or {}).get("unsure") or {"n": 0, "total": 0},
            "catLabels": {c: categories.label(c, lang) for c in categories.CATEGORIES},
            # AI assist (DESIGN.md 6a): on, or declined — the panel asks once, and asks the service
            # once for the open merchants when it was turned on in the middle of categorizing
            "ai": {"on": ai.enabled(root) if root else False, "declined": bool(ai.settings(root).get("declined")) if root else False}}


def questions(lang, q):
    """The setup's last step: what the first import could not file, one item at a time, drawn by the
    page from {{QDATA}}; this is the frame it fills, ending on Finish, which saves the answers."""
    if not (q or {}).get("items"):
        return ""
    return (f'<p class="q-of" id="qof"></p><div id="qdeck"></div>'
            f'<div class="act end" id="qend" style="display:none"><button type="button" class="btn primary" id="save">{e(t(lang, "finish"))}</button>'
            f'<span class="hint" id="qkeep"></span></div>')


# ---------------------------------------------------------------- the end of an import
def import_days(root):
    """The day of every import on record, for the run of months the end of an import says."""
    try:
        with open(layout.path(root, "imports.json"), encoding="utf-8") as fh:
            recs = json.load(fh)
    except (OSError, ValueError):
        return []
    recs = recs.get("imports") if isinstance(recs, dict) else recs
    return [r.get("date") for r in recs or [] if isinstance(r, dict) and r.get("date")]


def binned(lang, job):
    """What the app's import just moved to the Trash (update.bin_unreadable), said on Done by
    name: the user put those files in, and is told where they went."""
    r = (job or {}).get("result") or {}
    if not (job or {}).get("done") or (job or {}).get("verb") != "import" or not r.get("trashed"):
        return ""
    return f'<p class="note">{e(t(lang, "done_binned", files=t(lang, "list_sep").join(r["trashed"])))}</p>'


# ---------------------------------------------------------------- the page
def toast(lang, text, link=None):
    """A line the app says by itself, about itself: at the bottom of the page, over it, closed by
    its x or by itself after six seconds. The dashboard's own toast() draws the same thing (one
    toast in the app, 2026-12-08); the three templates carry the same .toast rules. The server
    puts this one into a page it is sending (server.launch_toast).

    `link` is (label, address, in a new tab): one place to go, after the sentence. A toast that
    carries one does not go by itself, since there is something to do: it stays until its x or
    its link is pressed."""
    a = ""
    if link:
        label, href, out = link
        tab = ' target="_blank" rel="noopener"' if out else ""
        a = f'<a href="{e(href)}"{tab}>{e(label)}</a>'
    return (f'<div class="toast" role="status"><span>{e(text)}</span>{a}'
            f'<button type="button" class="toast-x" aria-label="{e(t(lang, "dismiss"))}">×</button></div>'
            '<script>(function(){var el=document.currentScript.previousElementSibling;'
            'function off(){if(el.parentNode)el.parentNode.removeChild(el);}'
            'el.querySelector("button").onclick=off;'
            + ('el.querySelector("a").onclick=function(){setTimeout(off,0);};' if link else 'setTimeout(off,6000);')
            + '})();</script>')


def update_watch(lang, base):
    """Asks the app about a newer version when the page opens and each time the window is come back
    to (server.App.came_back), and shows what it answers on the page as it is: a page left open
    is not sent again, so the toast put into a page being sent (server.launch_toast) never reached
    it (2026-12-30). While a check or a download runs, asked again every three seconds. The
    dashboard hears `firetoad-update` and reads the state again (Settings › Software Update).
    A range's fragment, not innerHTML, so the toast's own script runs."""
    return ("<script>(function(){var on=false,url=" + json.dumps(f"{base}/api/updates?lang={lang}").replace("</", "<\\/") + """;
function ask(waited){
  fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:'{"back":true}'}).then(function(r){return r.json();}).then(function(j){
    var d=j.data||{};
    if(d.wait){setTimeout(function(){ask(true);},3000);return;}
    on=false;
    if(waited||d.toast)window.dispatchEvent(new Event("firetoad-update"));
    if(!d.toast)return;
    document.querySelectorAll(".toast").forEach(function(o){o.remove();});
    document.body.appendChild(document.createRange().createContextualFragment(d.toast));
  }).catch(function(){on=false;});
}
function back(){if(on||document.hidden)return;on=true;ask(false);}
document.addEventListener("visibilitychange",back);window.addEventListener("focus",back);back();
})();</script>""")


def page_version():
    """The version the pages print (templates/dashboards `const VERSION`), for a tool state that
    does not carry one."""
    try:
        m = re.search(r'const VERSION = "([^"]+)"', open(layout.template("dashboards", "finance_dashboard.html"), encoding="utf-8").read())
        return m.group(1) if m else ""
    except OSError:
        return ""


def tool_notice(lang, tool, root=None):
    """A launch's line that the user has something to do about: above the list, on the panel and
    the setup. That the app updated itself is not one (2026-12-08, the maintainer: not on the
    import page, and able to be closed): it is a toast on whatever page opens (toast, above).
    Nor is a conversion (2026-12-10, the maintainer): one that worked says nothing, and one that
    failed is a bug, the flag on every page (bug_flag)."""
    if (tool or {}).get("converted"):
        return ""
    if not tool or tool.get("state") == "same":
        return ""
    # the folder and the version named (2026-12-18, the maintainer: never "this folder", "this version")
    st, folder, version = tool.get("state"), os.path.basename(os.path.normpath(root or tool.get("root") or "")), tool.get("version") or page_version()
    said = lambda k: t(lang, k, folder=folder, version=version)
    if st == "newer":
        return f'<p class="busy bad">{e(said("tool_newer"))}</p>'
    if st == "migrate":
        return f'<p class="busy">{e(said("tool_migrate"))}</p>'
    return (f'<p class="busy">{e(said("tool_differs"))} '
            f'<button type="button" class="btn sm" id="syncbtn" data-folder="{e(folder)}">{e(t(lang, "refresh_copy"))}</button></p>')


def refused_said(lang, state, root, tool):
    """Why nothing may be written into the folder (server.Refused), and what to do about it."""
    return t(lang, "tool_newer" if state == "newer" else "tool_unconverted",
             folder=os.path.basename(os.path.normpath(root)), version=(tool or {}).get("version") or page_version())


def broke_page(lang, base, name):
    """What is sent when building a page raised: a page that says which one, never the API's JSON
    (issues 127, 291). What went wrong is the flag's, on it as on every page (server.dressed)."""
    link = "" if name == "page_dash" else f'<p><a href="{e(base)}/?lang={lang}">{e(t(lang, "open_dash"))}</a></p>'
    return (f'<!doctype html><html lang="{languages.LANGS[lang]["tag"]}"><head><meta charset="utf-8"><title>{e(t(lang, "brand"))}</title><style>'
            'body{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;'
            'background:#fcfcfb;color:#1c1b1a;font:15px/1.6 system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}'
            'p{margin:0}a{color:inherit}</style></head><body>'
            f'<p>{e(t(lang, "page_broke", page=t(lang, name)))}</p>{link}</body></html>')


def bug_flag(lang, bugs, base=""):
    """Every bug the app shows, in one place and one look (2026-12-10, the maintainer): a small red
    flag at the top right of the window, on the dashboard, the panel and the setup alike, put
    into the page as it is sent (server.dressed). The page keeps working. The flag opens a box:
    each bug newest first, one sentence, *Send to us* (the user's own mail app with the report
    written in: applog.mailto) and *Copy report*; a conversion that failed also has *Try again*
    (server.do_convert), after which the page is loaded again. The first time a bug is shown the box opens by
    itself; after that only the flag stays, for the launch.

    `bugs` are the reports the server kept (App.bug). A page learns of a new one from the reply
    that carries it: a request that raised (`error.report`), a run that broke (`report`, kind
    broke) or a write that landed and could not be shown, or does not add up (`bug`,
    App.after_write); the flag reads every reply the
    page gets, so no page has to pass them on. window.FTBug.add(report) is the same, by hand."""
    say = {"convert": t(lang, "bug_convert"), "check": t(lang, "bug_check"), "rebuild": t(lang, "bug_rebuild"), "": t(lang, "bug_other")}
    words = {"flag": t(lang, "bug_flag"), "send": t(lang, "bug_send"), "copy": t(lang, "err_copy"),
             "copied": t(lang, "err_copied"), "close": t(lang, "dismiss"), "say": say,
             "again": t(lang, "bug_again"), "converting": t(lang, "bug_converting")}
    data = json.dumps({"bugs": [{k: b.get(k) for k in ("code", "id", "verb", "mail", "text", "kind", "n")} for b in bugs or []],
                       "w": words, "convert": base + "/api/convert"}, ensure_ascii=False).replace("</", "<\\/")
    return ("""<style>
.ftbug{position:fixed;top:12px;right:14px;z-index:60;font:13px/1.45 system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.ftbug[hidden]{display:none}
.ftbug .ftb-f{width:30px;height:30px;border-radius:50%;border:1px solid rgba(179,38,30,.35);background:#fbeaea;color:#b3261e;
  display:flex;align-items:center;justify-content:center;cursor:pointer;padding:0}
.ftbug .ftb-f svg{width:16px;height:16px}
.ftbug .ftb-n{position:absolute;top:-4px;right:-4px;min-width:16px;height:16px;border-radius:8px;background:#b3261e;color:#fff;font-size:10px;line-height:16px;text-align:center;padding:0 4px}
.ftbug .ftb-n[hidden]{display:none}
.ftbug .ftb-box{position:absolute;top:38px;right:0;width:300px;background:#fcfcfb;color:#1c1b1a;border:1px solid rgba(28,27,26,.14);border-radius:10px;
  box-shadow:0 8px 24px rgba(0,0,0,.12);padding:10px 12px}
.ftbug .ftb-box[hidden]{display:none}
.ftbug .ftb-i{padding:8px 0;border-top:1px solid rgba(28,27,26,.08)}
.ftbug .ftb-i:first-child{border-top:0;padding-top:2px}
.ftbug .ftb-c{color:#75736d;font-size:11px;margin-top:2px}
.ftbug .ftb-a{display:flex;gap:8px;margin-top:8px;align-items:center}
.ftbug .ftb-a a,.ftbug .ftb-a button{font:inherit;font-size:12px;border-radius:7px;padding:4px 10px;cursor:pointer;text-decoration:none}
.ftbug .ftb-a a{background:#1c1b1a;color:#fff;border:1px solid #1c1b1a}
.ftbug .ftb-a button{background:none;border:1px solid rgba(28,27,26,.18);color:#1c1b1a}
.ftbug .ftb-x{display:block;margin:6px 0 0 auto;background:none;border:0;color:#75736d;font:inherit;font-size:12px;cursor:pointer}
</style>
<div class="ftbug" id="ftbug" hidden><button type="button" class="ftb-f" aria-expanded="false"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 21V3" stroke="currentColor"
 stroke-width="2" stroke-linecap="round"/><path d="M7 4h11l-3 4.5 3 4.5H7z" fill="currentColor"/></svg><span class="ftb-n" hidden></span></button>
<div class="ftb-box" role="dialog" hidden><div class="ftb-l"></div><button type="button" class="ftb-x"></button></div></div>
<script>(function(){
var D=""" + data + """,W=D.w,bugs=[],root=document.getElementById("ftbug"),flag=root.querySelector(".ftb-f"),
    box=root.querySelector(".ftb-box"),list=root.querySelector(".ftb-l"),num=root.querySelector(".ftb-n"),x=root.querySelector(".ftb-x");
flag.setAttribute("aria-label",W.flag);flag.title=W.flag;x.textContent=W.close;
function key(b){return (b.code||"")+"/"+(b.id||"");}
function seen(){try{return JSON.parse(sessionStorage.getItem("ft-bugs-seen")||"[]");}catch(e){return [];}}
function see(){try{sessionStorage.setItem("ft-bugs-seen",JSON.stringify(bugs.map(key)));}catch(e){}}
function open(on){box.hidden=!on;flag.setAttribute("aria-expanded",on?"true":"false");if(on)see();}
function draw(){
  list.textContent="";
  bugs.forEach(function(b){
    var i=document.createElement("div");i.className="ftb-i";
    var p=document.createElement("div");p.textContent=W.say[b.verb]||W.say[""];i.appendChild(p);
    var c=document.createElement("div");c.className="ftb-c";c.textContent=(b.code||"")+(b.n>1?" ×"+b.n:"");i.appendChild(c);
    var a=document.createElement("div");a.className="ftb-a";
    var m=document.createElement("a");m.href=b.mail||"";m.textContent=W.send;a.appendChild(m);
    var k=document.createElement("button");k.type="button";k.textContent=W.copy;
    k.onclick=function(){function ok(){k.textContent=W.copied;}
      if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(b.text||"").then(ok,function(){});
      else{var t=document.createElement("textarea");t.value=b.text||"";i.appendChild(t);t.select();try{document.execCommand("copy");ok();}catch(e){}i.removeChild(t);}};
    a.appendChild(k);
    if(b.verb==="convert"){
      var r=document.createElement("button");r.type="button";r.className="ftb-r";r.textContent=W.again;
      r.onclick=function(){r.disabled=true;r.textContent=W.converting;
        fetch(D.convert,{method:"POST"}).then(function(){location.reload();},function(){r.disabled=false;r.textContent=W.again;});};
      a.insertBefore(r,m);
    }
    i.appendChild(a);list.appendChild(i);
  });
  root.hidden=!bugs.length;num.hidden=bugs.length<2;num.textContent=bugs.length;
}
function add(b){
  if(!b||b.kind==="stopped"||!b.mail)return;
  if(bugs.some(function(o){return key(o)===key(b);}))return;
  bugs=bugs.filter(function(o){return o.code!==b.code;});      // again: the newest report, its count (App.bug)
  bugs.unshift(b);draw();
  if(seen().indexOf(key(b))<0)open(true);
}
flag.onclick=function(){open(box.hidden);};
x.onclick=function(){open(false);};
window.FTBug={add:add};
D.bugs.slice().reverse().forEach(add);
var f=window.fetch;
if(f)window.fetch=function(){
  return f.apply(this,arguments).then(function(r){
    var ct=r.headers&&r.headers.get("Content-Type")||"";
    if(ct.indexOf("application/json")>=0)r.clone().json().then(function(j){
      var d=j&&(j.ok?j.data:j.error)||{};
      if(d.report)add(d.report);if(d.bug)add(d.bug);
    },function(){});
    return r;
  });
};
})();</script>""")


def to_do(st):
    """What the month's import has for the user, the first of: "import", files that can be read;
    "get", something still to download or a balance to type; "name", a file nothing names; or
    None. A file nobody can name stops nothing (2026-11-12) and comes last: six screenshots once
    kept the page on "get the files" (2026-11-13)."""
    unnamed = len(st.get("unnamed") or [])
    if (st.get("inbox") or 0) - unnamed > 0:
        return "import"
    if any(r.get("state") == "todo" for k in ("statements", "exports", "screenshots", "balances") for r in st.get(k) or []):
        return "get"
    return "name" if unnamed else None


VERBS = ("import", "answers", "balance", "account", "setup", "suggest", "sync", "rebuild")


def verb_word(lang, verb, write=True):
    """A run named in the page's language (2026-12-22: 「正在进行：import」): the look before an
    import is "checking the files", a verb this table does not know is "another task"."""
    if verb == "import" and not write:
        return t(lang, "verb_look")
    return t(lang, f"verb_{verb}") if verb in VERBS else t(lang, "verb_other")


def busy_said(lang, verb):
    """What a request refused while another run holds the folder says, in the page's language."""
    return t(lang, "busy_wait", verb=verb_word(lang, verb))


def cycle_start(day, today):
    """The day this month's import fell due: the import day of this month once it has come, else
    last month's. A day the profile does not hold is the 1st (settings.py `importDay`)."""
    try:
        day = min(max(int(day or 1), 1), 28)
    except (TypeError, ValueError):
        day = 1
    if today.day >= day:
        return today.replace(day=day)
    y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return datetime.date(y, m, day)


def next_import_day(day, today):
    """The next import day after today: this month's while it is still to come, else next
    month's. What the list says once nothing is left to do."""
    start = cycle_start(day, today)
    y, m = (start.year, start.month + 1) if start.month < 12 else (start.year + 1, 1)
    return datetime.date(y, m, start.day)


def import_due(root, st):
    """Whether the month's import is due: its day has come (profile.json `importDay`) and no
    import has run since. Until 2026-12-19 the app opened on the panel whenever a statement was
    owed, and so on most days of the month; the maintainer wants it once a month."""
    today = datetime.date.fromisoformat(st.get("today") or datetime.date.today().isoformat())
    since = cycle_start(st.get("importDay"), today).isoformat()
    return not any((d or "")[:10] >= since for d in import_days(root))


def import_waits(root, st):
    """Whether the app opens on the panel and the dashboard marks "Monthly import": the files
    the user put in inbox/ wait to be imported, whatever the day; or the import is due and the
    panel has something to do (to_do). Mid-month, a statement owed waits for the import day. A
    question about a category is not the import's: it is on the dashboard, with its own mark
    (asks.placed, 2026-12-30)."""
    do = to_do(st)
    return do == "import" or (do is not None and import_due(root, st))


def template(name="panel.html"):
    """The panel's markup, from the running tool's templates/panel/ (layout.tool_dir), never the
    workspace's copy."""
    with open(layout.template("panel", name), encoding="utf-8") as fh:
        return fh.read()


def update_toast(lang, upd, base=None):
    """What a newer version has to say on a page being sent, as (which, sentence, link), or None:
    downloaded, being downloaded, out and not downloaded, or only out. `which` names the state
    and the version, so each is said once a launch (server.launch_toast, server.came_back). All
    but a download still running, which leaves nothing to do yet, carry "View update ›": Settings ›
    Software Update on the dashboard (its notes and Update Now, 2026-12-06); with no dashboard
    address, "Download ↗", the website. A downloaded version carries it since 2026-12-30: an app
    that is never quit has no next launch to install it.

    These were lines above the panel's steps until 2026-12-08, where they read as something
    about the import (the maintainer's decision, for the "was updated" line and then for these)."""
    if not upd or not upd.get("newer"):
        return None
    latest = upd.get("latest")
    if upd.get("downloading") and not upd.get("staged"):
        return (f"downloading:{latest}", t(lang, "upd_downloading", latest=latest), None)
    state = "staged" if upd.get("staged") else "failed" if upd.get("stageFailed") else "new"
    if base is not None:
        link = (t(lang, "upd_view"), f"{base}/?lang={lang}#p=set&ss=update", False)
    else:
        link = (t(lang, "upd_get"), (upd.get("site") or {}).get(lang) or (upd.get("site") or {}).get("en") or "", True)
    return (f"{state}:{latest}", t(lang, "upd_" + state, latest=latest), link)


# the toad of the logo, as the setup page draws it (templates/panel/setup.html TOAD): the same
# drawing, because the rail below is the setup's rail carried onto this page
TOAD = ('<svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="50" cy="50" r="46" stroke-width="3.2"/><g transform="translate(14 14) scale(0.72)" stroke-width="4.6">'
        '<circle cx="50" cy="25" r="8"/><circle cx="50" cy="25" r="2" fill="currentColor" stroke="none"/><line x1="50" y1="33" x2="50" y2="76"/>'
        '<polyline points="50,45 38,45 30,35 20,35"/><polyline points="50,45 62,45 70,35 80,35"/>'
        '<polyline points="50,63 38,63 30,73 20,73"/><polyline points="50,63 62,63 70,73 80,73"/>'
        '<path d="M20 35 L14 30 M20 35 L13 35 M20 35 L14 40 M80 35 L86 30 M80 35 L87 35 M80 35 L86 40"/>'
        '<path d="M20 73 L14 68 M20 73 L13 73 M20 73 L14 78 M80 73 L86 68 M80 73 L87 73 M80 73 L86 78"/></g></svg>')


def setup_rail(lang):
    """The setup's seven steps, on the view that is its seventh (2026-12-04: categorizing is
    a step of the setup the user can see). Six ticked, Categorize the one they are on; nothing
    in it is a link, because the folder is built and there is no going back into the screens.
    The toad at its foot carries no time (2026-12-30): how long the setup takes is said once, on
    the files screen."""
    names = [t_w(lang, k) for k in ("w_s1", "w_s2", "w_s_income", "w_s_spend", "w_s5", "w_s7", "w_s8")]
    li = "".join(f'<li class="done"><span><i>\u2713</i>{e(n)}</span></li>' for n in names[:-1])
    li += f'<li class="on" aria-current="step"><span><i></i>{e(names[-1])}</span></li>'
    return (f'<div class="rail"><div class="rbrand"><b>{e(t(lang, "brand"))}</b><small>{e(t_w(lang, "w_title"))}</small></div>'
            f'<ol class="steps">{li}</ol><div class="mascot">{TOAD}</div></div>')


def render(base, root, st, q, rec, job, held, tool=None, lang="en", first=False, look=None, via=None):
    """The panel: the month's import on one page (month), or, `first`, the last step of the setup
    (2026-11-15, 1.0.5): the setup has just imported and what it could not file is asked here, in
    the same window, without the word "import"; the way out is the dashboard."""
    tpl = template()
    busy = tool_notice(lang, tool, root)
    # an import or its check running is the one this page follows: no line, the page says it
    if job and not job.get("done") and job.get("verb") != "import":
        busy += f'<p class="busy">{e(t(lang, "running_busy", verb=verb_word(lang, job["verb"], job.get("write", True))))}</p>'
    elif held and not (job and not job.get("done")):
        busy += f'<p class="busy">{e(t(lang, "held", verb=verb_word(lang, held.get("verb")), since=held.get("since")))}</p>'
    if first:
        body = (f'<p class="lead" id="stepof">{e(t(lang, "first_last"))}</p><div class="card" id="step4">{questions(lang, q)}'
                f'<div class="err" id="ierr"></div></div>')
    else:
        body = month(base, root, st, q, rec, job, lang, look, via)
    fill = {"{{BASE}}": e(base), "{{LANG}}": e(languages.LANGS.get(lang, {}).get("tag", lang)), "{{TITLE}}": e(t(lang, "brand")),
            "{{SUBTITLE}}": e(t_w(lang, "w_title") if first else t(lang, "subtitle")),
            # the month's card is headed with the same words: said once
            "{{WHERE}}": f'<small>{e(t_w(lang, "w_title"))}</small>' if first else "",
            # As the setup's last step the view has one way out, Finish, which goes to the dashboard
            # (2026-12-04): the header's link to the dashboard was a second one beside it. At the
            # end of an import the page hides it the same way (panel.html, dashLink; 2026-12-30).
            "{{DASH_LINK}}": "" if first else f'<a id="dashlink" href="{e(base)}/?lang={e(lang)}">{e(t(lang, "open_dash"))}</a>',
            # the language is chosen under Settings › Language on the dashboard; only as the setup's
            # last step, when there is no dashboard yet to reach it from, does the panel carry the menu
            "{{LANG_MENU}}": lang_menu(lang, f"{e(base)}/panel?first=1&amp;") if first else "",
            "{{LANG_ROW}}": json.dumps(languages.page_table().get(lang, {}), ensure_ascii=False), "{{CODE}}": e(lang),
            "{{FIRST}}": "1" if first else "0", "{{RAIL}}": setup_rail(lang) if first else "",
            "{{ACCEPT}}": e(",".join(identify.ACCEPTS)), "{{BODY}}": body, "{{BUSY}}": busy,
            "{{JS}}": json.dumps(js_strings(lang), ensure_ascii=False).replace("</", "<\\/"),
            "{{QDATA}}": json.dumps(qdata(q if first else None, lang, doc_names(root), root), ensure_ascii=False).replace("</", "<\\/"),
            "{{VERSION}}": e((tool or {}).get("version") or "")}
    for k, v in fill.items():
        tpl = tpl.replace(k, v)
    return tpl


GLOBE = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
         'stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/>'
         '<path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/></svg>')


def lang_menu(lang, href):
    """The language list on the setup screens, which come before the dashboard and its Settings
    (DESIGN.md §5b″): the globe and this page's language; opened, the full languages in their own
    names, this one ticked. A draft shows only while it is the page's own (reached by ?lang=)."""
    shown = [c for c in languages.CODES if languages.LANGS[c]["status"] == "full" or c == lang]
    items = "".join(f'<a href="{href}lang={c}" lang="{languages.LANGS[c]["tag"]}" role="menuitemradio" '
                    f'aria-checked="{"true" if c == lang else "false"}">{e(languages.LANGS[c]["name"])}</a>' for c in shown)
    cur = languages.LANGS.get(lang, languages.LANGS[languages.BASE])["name"]
    return f'<details class="langs"><summary>{GLOBE}<span>{e(cur)}</span></summary><div class="langs-list" role="menu">{items}</div></details>'


# ---------------------------------------------------------------- the setup wizard
def t_w(lang, key):
    return wizard_strings(lang).get(key, key)


def render_setup(base, root, st, job, tool=None, lang="en"):
    tpl = template("setup.html")
    fill = {"{{BASE}}": e(base), "{{LANG}}": e(languages.LANGS.get(lang, {}).get("tag", lang)),
            "{{LANG_MENU}}": lang_menu(lang, f"{e(base)}/panel?"),
            "{{LANG_ROW}}": json.dumps(languages.page_table().get(lang, {}), ensure_ascii=False), "{{CODE}}": e(lang),
            "{{W_TITLE}}": e(t_w(lang, "w_title")), "{{BRAND}}": e(t(lang, "brand")), "{{W_SKIP}}": e(t_w(lang, "w_skip")),
            "{{STATE}}": json.dumps(st, ensure_ascii=False).replace("</", "<\\/"),
            "{{WS}}": json.dumps(wizard_strings(lang), ensure_ascii=False).replace("</", "<\\/"),
            "{{BUSY}}": tool_notice(lang, tool, root), "{{INBOX}}": e(os.path.join(root, "inbox")),
            "{{VERSION}}": e((tool or {}).get("version") or ""),
            "{{JOB}}": json.dumps(job, ensure_ascii=False).replace("</", "<\\/") if job else "null"}
    for k, v in fill.items():
        tpl = tpl.replace(k, v)
    return tpl

