"""panel.py — the monthly panel as a page: one step at a time, in the user's language.

Server-rendered from what the scripts return (status.run() for the rows, confirm.run() for the
open questions, the newest imports.json record for the result), in the dashboard's own tokens so
it reads as the same product. It invents no row and no question: a row exists because the
register has a document or an account for it; a question because decisions.json holds it, with
the choices the scripts already attach (PRODUCT.md §6.11). Every sentence comes from
strings.py, in English or Chinese; the markup is templates/panel/panel.html.

The first version (2026-11-06) was four cards named after the skill's internals — Bring,
Import, Questions, Result — and the user could not tell what to do first (2026-11-07). The
second showed the month's five steps, all at once in two columns, each with a paragraph. Since
2026-11-12 it is one step at a time (DESIGN.md 6a), and since 2026-12-10 three views under the
setup's bar — the questions are answered before the import writes, not after:

  1  Get this month's files    a table — the account, what is still needed — then one "How do I
                               download from <bank>?" a bank, the drop zone, what is in the
                               folder as a table, and the balances typed by hand under a fold
  2  Import N files            the look runs by itself; what will be added as rows, then the
                               questions it leaves, one at a time (the likeliest three answers and
                               More, Skip, Back), then one button: Import writes the files and the
                               answers together. With nothing to import, the questions an earlier
                               import left, and Finish
  3  Done                      what changed as rows, what was noticed, open the dashboard

The ids step1 … step5 stay in the markup: they are the five states `current_step` knows.

The same `current_step` decides where the app opens (server.py /open, 2026-12-04): here when
it says anything but done, on the dashboard when it says done. The ways to the dashboard are
plain links in this tab — the dashboard's own way back is too — so going back and forth leaves
one tab; only a link that leaves the app (the download, a merchant looked up) opens another.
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
import confirm  # noqa: E402  INCOMING: what money in from no named sender can be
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

# small inline glyphs for the kinds of thing a month brings (no icon font, no request)
ICON = {
    "statement": '<svg viewBox="0 0 20 20"><path d="M5 2h7l4 4v12H5z" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M12 2v4h4M7.5 10h6M7.5 13h6" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>',
    "export": '<svg viewBox="0 0 20 20"><rect x="3" y="4" width="14" height="12" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M3 8h14M8 8v8M13 8v8" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>',
    "typed": '<svg viewBox="0 0 20 20"><rect x="2.5" y="6" width="15" height="9" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M5.5 9h1M8.5 9h1M11.5 9h1M14.5 9h1M6 12h8" stroke="currentColor" stroke-width="1.4"/></svg>',
    "person": '<svg viewBox="0 0 20 20"><circle cx="10" cy="7" r="3" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M4 17c1-3.5 3-5 6-5s5 1.5 6 5" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>',
}


def e(s):
    return html.escape("" if s is None else str(s), quote=True)


def pill(lang, state):
    return f'<span class="st {e(state)}">{e(t(lang, "st_" + state))}</span>'


def row(icon, who, what, state, lang, extra="", kind=None):
    k = f'<span class="kind">{e(t(lang, "kind_" + kind))}</span>' if kind else ""
    return (f'<div class="row {e(state)}"><span class="ic">{ICON.get(icon, "")}</span><div class="rw"><b>{e(who)}</b>{k}'
            f'<span class="wh">{what}</span>{extra}</div>{pill(lang, state)}</div>')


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
            f'<input class="amt" inputmode="decimal" placeholder="{e(t(lang, "amount_ph"))}" aria-label="amount">'
            f'<input class="asof" type="date" value="{e(today)}" aria-label="as of">'
            f'<button type="button" class="btn sm primary sv">{e(t(lang, "save"))}</button></form>')


# ---------------------------------------------------------------- view 1: get the files
def need_table(lang, st, base=""):
    """What is still needed, a bank at a time (2026-12-15, the maintainer chose it): each bank or
    broker a heading, with *How to download* beside it, and its documents and accounts under it,
    the name left and its state right — missing what, in amber; up to date, a green check; added,
    in grey. A bank whose every file is up to date is its heading and the check alone. The way to
    close an account no longer used is said once, under the table, not under every row. Then the
    balances typed by hand under a fold. Returns (html, the rows still needed, the balances fold):
    the rows as (bank, name, what, how), which Done says again (done_head)."""
    today = st.get("today") or ""
    stated = {x["account"]: x for x in st.get("stated") or []}
    groups, forms, shown, need, asks = {}, [], set(), [], []

    def line(inst, name, what, cls, acct=None, how=""):
        groups.setdefault(inst or "", {"rows": []})["rows"].append((name, what, cls, how))
        if cls == "todo":
            need.append((inst or "", name, what, how))
            if acct:
                asks.append(acct)

    for b in st.get("statements") or []:
        groups.setdefault(b["bank"], {"rows": []})
        for r in b.get("docs") or []:
            name = r.get("shown") or r["key"]
            gaps = r.get("gaps") or []
            # what is still to fetch, the files already in the folder counted (status.still_missing)
            if b["state"] != "ok" and (r.get("missing") or gaps):
                line(b["bank"], name, e(t(lang, "need_missing", what=missing_said(lang, r))), "todo",
                     next(iter(r.get("accounts") or []), None), bank_how(lang, b["bank"], r.get("parser")))
            elif r.get("inbox"):
                line(b["bank"], name, e(t(lang, "in_folder")), "in")
            else:
                line(b["bank"], name, done_said(lang), "done")
    for x in st.get("exports") or []:
        # a bank's download of one account is that account, as on every screen (status.py
        # `shown`); a broker's file keeps its own word (2026-12-19, testing 1.11.4: after a switch
        # to OFX the account was "Primary Chequing 4471 OFX" under a heading "OFX")
        name = x.get("shown") or doc_word(lang, x, x.get("kind"))
        if x["state"] == "ok":
            line(x["from"], name, done_said(lang), "done"); continue
        if x["state"] == "inbox":
            line(x["from"], name, e(t(lang, "in_folder")), "in"); continue
        line(x["from"], name, e(t(lang, "need_newer")), "todo", None,
             export_how(lang, x["from"], x.get("kind")) if x["state"] == "todo" else "")
    for kind in ("screenshots", "balances"):
        for s in st.get(kind) or []:
            name = s.get("shown") or s.get("name") or ""          # names.py: one name on every screen
            inst = s.get("inst") or name
            if s["state"] == "ok":
                line(inst, name, done_said(lang), "done"); continue
            shown.add(s.get("account"))
            line(inst, name, e(t(lang, "need_balance")), "todo", s.get("account"))
            if s.get("account") in stated:
                forms.append(typed_balance(lang, stated[s["account"]], today))
    for x in stated.values():
        if x["account"] not in shown:
            forms.append(typed_balance(lang, x, today))
    out = by_bank(lang, groups)
    # An account no longer used shows up as a row that asks for something every month: the way to
    # close it, on the dashboard's Accounts page, is said once (2026-12-15; it was a line under
    # every such row, 2026-12-06, FINANCE.md §8a).
    if asks:
        out += (f'<p class="fine">{e(t(lang, "no_longer"))} <a href="{e(base)}/?lang={e(lang)}#p=acct">'
                f'{e(t(lang, "no_longer_go"))}</a></p>')
    more = ""
    if forms:
        more = (f'<details class="more"{" open" if any(s.get("state") != "ok" and s.get("account") in stated for k in ("screenshots", "balances") for s in st.get(k) or []) else ""}>'
                f'<summary>{e(t(lang, "other_balances", n=len(forms)))}</summary>{"".join(forms)}</details>')
    return out, need, more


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


def by_bank(lang, groups):
    """Step 1's list and Done's: a bank's name over its rows (need_table), each row a mark, the
    name, and under it what it is waiting for, in grey — the mark is the only colour, so the
    eye reads down one column instead of across the card (2026-12-15; it was a two-column
    table, the state far right in bold amber). A bank whose rows are all up to date is its name
    and one row that says so. A row still to fetch carries a ? beside its name: the bank's own
    way to download it (parsers/support.py), in a box over the page that the panel opens and
    closes (panel.html), so nothing below moves.

    The data-check-* attributes are for the selftest, which reads the rows by them and never by
    a class (2026-12-15: the list became li from tr, and a check that looked for tr.todo found
    none and took that for nothing missing). They say what a row is, not how it looks, so they
    stay when the look changes; tests/test_check_markers.py ties them to what the selftest reads."""
    out = []
    for inst, g in groups.items():
        rows = g["rows"]
        if all(r[2] == "done" for r in rows):
            rows = [("", "", "done", "")]
        items = "".join(
            f'<li class="{c}" data-check-need="{c}"><span class="mk" aria-hidden="true">{MARK[c]}</span><div>'
            + (f'<span class="nm" data-check-name>{e(n)}</span>{ask_how(lang, h)}<div class="sub">{w}</div>' if n else f'<span class="nm">{done_said(lang)}</span>')
            + '</div></li>' for n, w, c, h in rows)
        out.append(f'<div class="grp">{e(inst)}</div><ul class="need" data-check-list="need">{items}</ul>')
    return "".join(out)


def ask_how(lang, text):
    if not text:
        return ""
    label = e(t(lang, "how_short"))
    return (f'<span class="hq"><button type="button" class="q" aria-label="{label}" title="{label}" '
            f'aria-expanded="false">?</button><span class="pop" role="tooltip" hidden>{text}</span></span>')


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
        group(t(lang, "ask_docs"), [("doc:" + d["key"], identify.label(d, reg.get("accounts") or [])) for d in reg.get("documents", [])
                                    if identify.fits(d, r["path"])])
    if not opts:
        return ""                             # nothing it could be: no question with no right answer, only Remove
    # the file is named in the row's first cell: the list's first line does not name it again; a
    # screen reader, which reads the list alone, hears the question with the file in it
    q = t(lang, "attach_q", file=r["name"])
    return (f'<div class="ask" data-file="{e(r["name"])}"><select aria-label="{e(q)}">'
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
    the tool had them does not carry (2026-12-16, testing 1.11.2: in Chinese, step 1 said
    "Wealthsimple Activities" and "Holdings"). A word the user typed stays as typed."""
    said = languages.own(doc, "key", lang)
    std = add_account.EXPORT_DOCS.get(kind or identify.export_of(doc or {}) or "")
    if said == (doc or {}).get("key") and std and std["key"] == said:
        said = languages.own(std, "key", lang)
    return said


def doc_label(lang, doc, accounts):
    """What step 1 says a file was read as: one account's statement is that account (names.py),
    any other '<bank> <document>' in the user's language (identify.label, said in the panel's)."""
    if len(doc.get("covers") or []) == 1 and any(a.get("key") == doc["covers"][0] for a in accounts or ()):
        return identify.label(doc, accounts)
    return f"{doc.get('ep', '')} {doc_word(lang, doc)}".strip()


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


def new_format_row(lang, r, reg, rm):
    """A file of an account the register has, of a kind none of its documents reads (identify
    `new_format`): one button, which adds a document for this kind and ends the other kind
    (add_account.switch_format, /api/account choice "switch"); nothing is imported then, and the
    check reads the file with the rest. The kind last confirmed is the account's: a PDF brought
    again later is confirmed the same way (2026-12-16, the maintainer: confirm, no second question).
    Both kinds are named as the data has them, the one before from the account's own documents and
    the one after from this file; when the one before cannot be read, only the one after is said
    (2026-12-18, the maintainer: no fixed wording, no "this kind"). Remove beside it, as on every
    file. None when the file's kind is not one strings.py names, and the row is asked as any other."""
    new = NEW_FMT.get(r.get("kind"))
    if new is None:
        return None
    acct, now = acct_name(reg, r["acct"]), t(lang, "fmt_" + new)
    old = kinds_of(lang, reg, [r["acct"]], but=new)
    said = t(lang, "fmt_is", acct=acct, fmt=now)
    # what it was, when the account's documents say; what it becomes is the button's (2026-12-30)
    ask = f'<small>{e(t(lang, "fmt_ask", old=old))}</small>' if old else ""
    n = r["name"]
    return (f'<tr class="asks" data-check-file="asks"><td>{e(n)}</td><td class="is">{e(said)}{ask}'
            f'<div class="fmt" data-file="{e(n)}" data-acct="{e(acct)}" data-new="{e(now)}">'
            f'<button type="button" class="btn sm primary" data-switch>{e(t(lang, "fmt_yes", new=now))}</button>'
            f'<span class="note"></span></div></td>{rm}</tr>')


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
    """What became of one uploaded file (server.save_inbox), in the page's language: step 1
    shows what POST /api/inbox says and keeps no wording of its own (2026-12-26)."""
    word = t(lang, {"saved": "saved", "already there": "already"}.get(f.get("state"), "refused"))
    more, name = f.get("label") or "", f.get("name") or ""
    if f.get("code") == "format":
        ext = os.path.splitext(name)[1].lstrip(".")
        more = t(lang, "refused_format", type=ext.upper()) if ext else t(lang, "refused_format_na", file=name)
    elif f.get("code") in ("same_name", "name"):
        more = t(lang, "refused_" + f["code"], file=name)
    return word + (t(lang, "label_colon") + more if more else "")


def drop_zone(lang, st, root):
    """Where the files go, and the files added so far as a table: the file left, what it was read
    as beside it, Remove right. The user adds files to the app and takes them out of it; that
    they wait in a folder is not said (2026-12-08, the maintainer: other apps do not make one
    think of a folder). Returns (html, the files in the folder, how many the import can read, how
    many wait for the user to confirm an account in them); step 2 has something to say of both. Each file is named by what it says (identify.py, 1.5.0), from what is
    kept: the page never reads a PDF, and a file not read yet says so until the server has read
    it. A file nothing names asks which account it is."""
    files = identify.inbox(root, read=False)
    reg = identify.load_register(root)
    items, ready, waiting = [], 0, 0
    fresh = add_account.broker_new(root, reg) if any(r["code"] == "new_export" or r["label"] and
                                                         identify.export_of(r["doc"] or {}) for r in files) else []
    for r in files:
        n = r["name"]
        rm = f'<td class="rm">{remove_btn(lang, n)}</td>'
        listed, waits = export_new(lang, r, reg, fresh)
        if waits:                       # an account in it may be one typed by hand: the import holds it
            waiting += 1
            items.append(f'<tr class="asks" data-check-file="asks"><td>{e(n)}</td><td class="is">{e(t(lang, "same_h"))}{listed}</td>{rm}</tr>')
        elif r["label"]:
            ready += 1
            more = listed
            if r.get("already"):
                # imported before: said beside the file, that nothing is recorded twice (2026-12-19,
                # the maintainer chose it from three drawn); the import reads it as always
                more += f'<small>{e(t(lang, "file_already", date=strings.day(lang, r["end"])))}</small>'
            said = doc_label(lang, r["doc"], reg.get("accounts") or []) if r["doc"] else r["label"]
            items.append(f'<tr class="ok" data-check-file="ok"><td>{e(n)}</td><td class="is">{e(said)}{more}</td>{rm}</tr>')
        elif r["code"] == "new_export" and export_label(lang, r["path"]):
            ready += 1                  # its first file: the import adds the account and the document
            items.append(f'<tr class="ok" data-check-file="ok"><td>{e(n)}</td><td class="is">{e(export_label(lang, r["path"]))}'
                         f'{listed}</td>{rm}</tr>')
        elif r["pending"]:
            ready += 1                  # the import reads it, whatever the page has seen yet
            items.append(f'<tr class="wait" data-check-file="wait"><td>{e(n)}</td><td class="is">{e(t(lang, "reading"))}</td>{rm}</tr>')
        else:
            # Three things, said apart (2026-12-15: all were a red "Not recognised", a question the
            # user could answer looking like a failure): a file that can never be imported as it is
            # (identify.never), grey, and the import moves it to the Trash; a PDF this computer
            # cannot read yet, grey, kept; and a file the user can name, a question, in amber.
            why = why_said(lang, r, reg)
            row = new_format_row(lang, r, reg, rm) if r["code"] == "new_format" and r.get("acct") else None
            if row:
                items.append(row)
                continue
            if identify.never(r, reg):
                items.append(f'<tr class="never" data-check-file="never"><td>{e(n)}</td><td class="is">{e(t(lang, "file_never"))}'
                             f'<small>{e(t(lang, "sentence_gap").join(x for x in (why, t(lang, "file_never_bin")) if x))}</small></td>{rm}</tr>')
                continue
            q = ask(lang, r, reg, root)
            cls, said = ("later", "file_later") if r["code"] == "pypdf" else ("asks", "file_asks") if q else ("never", "file_never")
            items.append(f'<tr class="{cls}" data-check-file="{cls}"><td>{e(n)}</td><td class="is">{e(t(lang, said))}<small>{e(why)}</small>'
                         f'{q}</td>{rm}</tr>')
    out = (f'<div class="drop" id="drop"><b>{e(t(lang, "drop"))}</b>'
           f'<label class="lnk">{e(t(lang, "or_choose"))}<input type="file" multiple hidden id="pick" accept="{e(",".join(identify.ACCEPTS))}"></label>'
           f'<small>{e(t(lang, "none_waiting"))}</small><div class="dropped" id="dropped"></div></div>')
    if items:
        out += (f'<table class="tbl" id="infolder" data-check-list="files"><tr><th>{e(t(lang, "col_file"))}</th><th>{e(t(lang, "col_is"))}</th><th></th></tr>'
                + "".join(items) + '</table><p class="note" id="rmnote"></p>')
    return out, len(files), ready, waiting


# ---------------------------------------------------------------- step 4
def choices_for(item):
    kind = item.get("kind")
    if kind == "fire":
        return ["Yes", "No"]
    if kind == "statement":
        return list(confirm.STATEMENT)
    if kind == "pay":
        return list(confirm.pay.ANSWERS.get((item.get("facts") or {}).get("ask"), ()))
    if item.get("credit"):
        return list(confirm.INCOMING.values())
    if kind == "merchant" or (kind == "transfer" and item.get("spent")):
        return list(categories.CATEGORIES)
    return []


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
    Sep 5"); the panel names it the way step 1 does, as its account ("Primary Chequing ·4471",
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
    """What step 4 draws: every open item with its choices, and the spending totals the Other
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
            d["suggest"] = confirm.INCOMING.get(d["suggest"], d["suggest"])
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


def questions(lang, q, importing, first=False):
    """Step 2's questions: one item at a time, drawn by the page from {{QDATA}}; this is the frame
    it fills. With files to import, Import (the step's one button) writes the answers with them;
    with none, the questions an earlier import left end on Save, which saves them. As the setup's
    last step (`first`) the same button is Finish, the end of the setup (DESIGN.md 6a)."""
    if not (q or {}).get("items") and not importing:
        return ""
    word = t(lang, "finish" if first else "save_answers")
    end = "" if importing else f'<button type="button" class="btn primary" id="save">{e(word)}</button>'
    return (f'<p class="q-of" id="qof"></p><div id="qdeck"></div>'
            f'<div class="act end" id="qend" style="display:none">{end}'
            f'<span class="hint" id="qkeep"></span></div>')


# ---------------------------------------------------------------- step 5
def import_days(root):
    """The day of every import on record, for the run of months the Done view says."""
    try:
        with open(layout.path(root, "imports.json"), encoding="utf-8") as fh:
            recs = json.load(fh)
    except (OSError, ValueError):
        return []
    recs = recs.get("imports") if isinstance(recs, dict) else recs
    return [r.get("date") for r in recs or [] if isinstance(r, dict) and r.get("date")]


def missing_said(lang, r):
    """What one document still lacks, as step 1 and Done both say it: the months after its last
    statement, then each stretch missing in between (1.4.0)."""
    said = [months(lang, r["missing"])] if r.get("missing") else []
    said += [t(lang, "gap_between", **{"from": day_s(lang, g["from"]), "to": day_s(lang, g["to"])}) for g in r.get("gaps") or []]
    return t(lang, "list_sep").join(said)


def done_head(lang, rec, days, short=()):
    """The Done view's heading. After an import it is said for the doing, with the toad of the
    logo beside it (the page hops it once, panel.html): which month's import is done, and from
    the second month in a row, how long the run is. The numbers stay rows below, the same size
    whether they rose or fell (2026-12-02; DESIGN.md 5e). A run of one says nothing,
    and a broken run is never mentioned.

    With something still to come it says that instead, first, and what (2026-12-11): "the
    import is done" over a month with three accounts' statements missing read as the month
    being complete. `short` is step 1's own rows still needed (need_table), so the two screens
    cannot list different things; the way back to step 1 is a link."""
    d = (rec or {}).get("date") or ""
    if not re.match(r"\d{4}-\d{2}-\d{2}$", d):
        return f'<h2 data-check-done="plain">{e(t(lang, "v4_h"))}</h2>'
    if short:
        groups = {}
        for inst, name, what, how in short:
            groups.setdefault(inst, {"rows": []})["rows"].append((name, what, "todo", how))
        return (f'<h2 id="doneshort" data-check-done="short">{e(t(lang, "done_short_h", n=len(short)))}</h2>'
                + by_bank(lang, groups) +
                f'<p class="q"><a class="back1" href="#v1" data-go="1">{e(t(lang, "done_short_back"))}</a></p>')
    m = int(d[5:7])
    name = t(lang, "month_names").split(",")[m - 1]      # "September", "9月", "septembre"
    n = streak.months(days)
    run = f'<p class="q">{e(t(lang, "done_run", n=n))}</p>' if n >= 2 else ""
    toad = TOAD.replace("<svg ", '<svg class="toad" ', 1)      # the logo's toad (below); the class is what the page sizes and hops
    return f'<div class="donehd">{toad}<div><h2 data-check-done="complete">{e(t(lang, "done_h", month=name))}</h2>{run}</div></div>'


def binned(lang, job):
    """What the app's import just moved to the Trash (update.bin_unreadable), said on Done by
    name: the user put those files in, and is told where they went."""
    r = (job or {}).get("result") or {}
    if not (job or {}).get("done") or (job or {}).get("verb") != "import" or not r.get("trashed"):
        return ""
    return f'<p class="note">{e(t(lang, "done_binned", files=t(lang, "list_sep").join(r["trashed"])))}</p>'


def step5(lang, rec, base):
    if not rec:
        return f'<p class="foot">{e(t(lang, "no_import"))}</p>'
    # Three lines, said from facts in the panel's language (1.0.7; the
    # record is the tool's — for a report, the chat, the Updates page — not the Done screen's):
    # what was read and how far it reaches, what net worth did, and the way to the page.
    f = rec.get("facts") or {}
    n = f.get("files", len(rec.get("files") or []))
    reach = f.get("reach")
    nw = next((c for c in rec.get("changed") or [] if (c.get("label") or "").lower() == "net worth"), None)
    out = [f'<table class="tbl"><tr><td>{e(t(lang, "done_read"))}</td><td>'
           + e(t(lang, "done_files", n=n))
           + (e(t(lang, "done_reach", date=day(lang, reach))) if reach else "") + '</td></tr>']
    if nw:
        out.append(f'<tr><td>{e(t(lang, "done_nw"))}</td><td>{e(nw.get("from"))} → {e(nw.get("to"))}</td></tr>')
    out.append('</table>')
    out.append(f'<div class="act end"><a class="btn primary" href="{e(base)}/" data-dash>{e(t(lang, "open_dash"))}</a></div>')
    return "".join(out)


def done_now(lang, root, st, rec, base, job=None):
    """The end of an import, said on step 2 where the import ran (GET /api/done, 2026-12-19): the
    Done view's own heading — the month done and the run of months, or what is still missing,
    the same rows as step 1 — and the files moved to the Trash. One judgement for both places."""
    return done_head(lang, rec, import_days(root), need_table(lang, st, base)[1]) + binned(lang, job)


def rec_strings(lang, root):
    """What the panel needs to say an import's changed and noticed lines in the user's language
    the way the dashboard does: the record carries each line's key (`t`) and values (update.py
    `keyed`), and the words are the dashboard's own, read from templates/dashboards/strings.json —
    `upd.rec.*`, the month names and the date forms — with the categories' names. {} in English,
    the language the import stores its sentences in: there the panel shows them as stored."""
    if lang == languages.BASE:
        return {}
    try:
        table = json.load(open(layout.template("dashboards", "strings.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    want = lambda k: k.startswith(("upd.rec.", "common.month_", "common.date_"))
    return {"s": {k: languages.text(v, lang) for k, v in table.items() if want(k) and isinstance(v, dict)},
            "cat": {c: categories.label(c, lang) for c in categories.CATEGORIES}}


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
    """A launch's line that the user has something to do about: above the steps, on the panel and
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


def bug_flag(lang, bugs):
    """Every bug the app shows, in one place and one look (2026-12-10, the maintainer): a small red
    flag at the top right of the window, on the dashboard, the panel and the setup alike, put
    into the page as it is sent (server.dressed). The page keeps working. The flag opens a box:
    each bug newest first, one sentence, *Send to us* (the user's own mail app with the report
    written in: applog.mailto) and *Copy report*. The first time a bug is shown the box opens by
    itself; after that only the flag stays, for the launch.

    `bugs` are the reports the server kept (App.bug). A page learns of a new one from the reply
    that carries it: a request that raised (`error.report`), a run that broke (`report`, kind
    broke) or that ended with the money not adding up (`bug`); the flag reads every reply the
    page gets, so no page has to pass them on. window.FTBug.add(report) is the same, by hand."""
    say = {"convert": t(lang, "bug_convert"), "check": t(lang, "bug_check"), "": t(lang, "bug_other")}
    words = {"flag": t(lang, "bug_flag"), "send": t(lang, "bug_send"), "copy": t(lang, "err_copy"),
             "copied": t(lang, "err_copied"), "close": t(lang, "dismiss"), "say": say}
    data = json.dumps({"bugs": [{k: b.get(k) for k in ("code", "id", "verb", "mail", "text", "kind")} for b in bugs or []],
                       "w": words}, ensure_ascii=False).replace("</", "<\\/")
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
    var c=document.createElement("div");c.className="ftb-c";c.textContent=b.code||"";i.appendChild(c);
    var a=document.createElement("div");a.className="ftb-a";
    var m=document.createElement("a");m.href=b.mail||"";m.textContent=W.send;a.appendChild(m);
    var k=document.createElement("button");k.type="button";k.textContent=W.copy;
    k.onclick=function(){function ok(){k.textContent=W.copied;}
      if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(b.text||"").then(ok,function(){});
      else{var t=document.createElement("textarea");t.value=b.text||"";i.appendChild(t);t.select();try{document.execCommand("copy");ok();}catch(e){}i.removeChild(t);}};
    a.appendChild(k);i.appendChild(a);list.appendChild(i);
  });
  root.hidden=!bugs.length;num.hidden=bugs.length<2;num.textContent=bugs.length;
}
function add(b){
  if(!b||b.kind==="stopped"||!b.mail)return;
  if(bugs.some(function(o){return key(o)===key(b);}))return;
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


def current_step(st, q):
    """Which of the five states the user is at: the first thing left to do, in order."""
    todo = sum(1 for k in ("statements", "exports", "screenshots", "balances") for r in st.get(k) or [] if r.get("state") == "todo")
    unnamed = len(st.get("unnamed") or [])
    nq = len((q or {}).get("items") or [])
    inbox = st.get("inbox") or 0
    # A file nobody can name stays in the folder and stops nothing (2026-11-12), so it must not
    # hold the user on the first view either (2026-11-13: six screenshots kept the
    # panel on "get the files" with an "Import 6 files" button that had nothing to import).
    # What can be done now comes first: files that can be read, then what is waiting to be
    # categorized, then what is still to download.
    if inbox - unnamed > 0:
        return 3
    if nq:
        return 4
    if todo:
        return 1
    if unnamed:
        return 2
    return 5


VIEW_OF = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3}     # the five states the user can be in → the three views
STEPS = 2       # the steps the bar shows: get the files, check and import (2026-12-19)


def bars(view, lang="en"):
    """The panel's progress bar: two segments, done, here, to come. Each is a link to its view,
    named for a screen reader by the step's name; the line under it says which step of how many
    (`v_step`), and step 1's button names the step it opens.

    Two steps since 2026-12-19, the maintainer's: Done was a third step that the import's result
    reached only by Continue, one more press after Import. The import now ends on its own step,
    with the month said done there and the way to the dashboard; view 3, Done, is that same end,
    reached by opening the panel with nothing left to do, and the bar shows both steps done."""
    return "".join(f'<a href="#v{i}" data-go="{i}" aria-label="{e(t(lang, f"v_name_{i}"))}" '
                   f'class="{"done" if i < view else ("on" if i == view else "")}"></a>' for i in range(1, STEPS + 1))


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
    month's. What step 1 says once nothing is left to do."""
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


def import_waits(root, st, q):
    """Whether the app opens on the panel and the dashboard marks "Monthly import": the files
    the user put in inbox/ wait to be imported, whatever the day; or the import is due and the
    panel has something to do (current_step). Mid-month, a statement owed or a question open
    waits for the import day."""
    cur = current_step(st, q)
    return cur == 3 or (cur != 5 and import_due(root, st))


def template(name="panel.html"):
    """The panel's markup, from the running tool's templates/panel/ (layout.tool_dir), never the
    workspace's copy."""
    with open(layout.template("panel", name), encoding="utf-8") as fh:
        return fh.read()


def waiting_words(lang, items):
    """What is waiting, by what it is: "3 merchants and 2 transfers" — never a bare number."""
    n = {"merchant": 0, "transfer": 0, "other": 0}
    for d in items:
        n[d.get("kind") if d.get("kind") in ("merchant", "transfer") else "other"] += 1
    parts = [t_w(lang, f"w_n_{k}_{languages.plural(lang, v)}").format(n=v) for k, v in n.items() if v]
    return t_w(lang, "w_and").join(parts)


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


def way_on(lang, items, v3_h, base):
    """The way on when there is nothing to import: what is waiting to be categorized, else the
    page. One rule for step 1 and for step 2 with nothing to import (2026-12-07: step 2 had no
    button there, only the bar at the top)."""
    if items:
        return f'<button type="button" class="btn primary" data-go="2">{e(t(lang, "next_to", what=t(lang, "v_name_2")))}</button>'
    return f'<a class="btn primary" href="{e(base)}/" data-dash>{e(t(lang, "open_dash"))}</a>'


def render(base, root, st, q, rec, job, held, tool=None, lang="en", first=False, look=None):
    """The monthly panel, one step at a time (2026-11-12: four cards in two columns
    showed every step at once, each with a paragraph). Four views — get the files, import,
    categorize, done — each with a heading that says the one thing to do, one sentence at most,
    and its content as a table. The page shows the view the user is at; the bar goes to the others.

    `first` is the last step of the setup (2026-11-15, 1.0.5): the setup has just imported
    and what it could not file is asked here, in the same window, without the monthly bar or the
    word "import"; the way out is the dashboard.

    `look` is the look before an import while the folder is still what it looked at
    (server.py fresh_look): step 2 is drawn from it — what will be added, and its questions in
    place of the open ones, which they include. Without it the page runs the look, and draws the
    look's questions where it is when it ends (GET /api/look/questions); until then it draws no
    card (2026-12-16: the open questions were drawn first and the page loaded itself again under
    them when the look ended, and the user was taken back to the first card)."""
    tpl = template()
    if look and look.get("questions"):
        q = look["questions"]
    items = (q or {}).get("items") or []
    cur = current_step(st, q)
    view = VIEW_OF[cur]
    busy = tool_notice(lang, tool, root)
    # a look running is the one this page follows (server.do_import): no line, the step says it
    if job and not job.get("done") and not (job.get("verb") == "import" and not job.get("write")):
        busy += f'<p class="busy">{e(t(lang, "running_busy", verb=verb_word(lang, job["verb"], job.get("write", True))))}</p>'
    elif held and not (job and not job.get("done")):
        busy += f'<p class="busy">{e(t(lang, "held", verb=verb_word(lang, held.get("verb")), since=held.get("since")))}</p>'
    need_html, need, more = need_table(lang, st, base)
    drop_html, in_folder, ready, waiting = drop_zone(lang, st, root)
    imp_day = st.get("importDay")
    v1_h = t(lang, "v1_h") if need or in_folder else t(lang, "v1_none_h")
    # nothing to get: the heading says so, and nothing under it says it again (2026-12-30)
    v1_s = t(lang, "v1_s") if need else ""
    if not need and not in_folder and imp_day:
        # the date it next comes, 「1月1日」, not the bare day of the month (2026-12-22: 「下次导入日 1」)
        nxt = next_import_day(imp_day, datetime.date.fromisoformat(st.get("today") or datetime.date.today().isoformat()))
        need_html += f'<table class="tbl"><tr><td>{e(t(lang, "v1_day"))}</td><td>{e(day(lang, nxt.isoformat()))}</td></tr></table>'
    what = waiting_words(lang, items)
    v3_h = t(lang, "v3_h_n", what=what) if items else t(lang, "v3_none_h")
    v2_h = t(lang, "v2_h", n=ready) if ready else (v3_h if items else t(lang, "v2_none_h"))
    # the way on is always a button under the view, never only the bar at the top: the files
    # that can be read, else what is waiting to be categorized, else the page
    on = way_on(lang, items, v3_h, base)
    # it opens step 2, which looks first: it says so ("Check 3 files"), not "Import" (2026-12-11)
    # one name for step 2 on its button and on the bar, whatever it holds — files to import or
    # only questions left (2026-12-15, the maintainer: "Next: Categorize 1 transfer" under a bar
    # that said "Check and import" left it unclear which came next)
    v1_next = f'<button type="button" class="btn primary" data-go="2">{e(t(lang, "next_to", what=t(lang, "v_name_2")))}</button>' if ready else on
    # step 2 carries the same way on, shown when there is nothing to import: from the start when
    # nothing in the folder can be read, else by the page once its look finds nothing
    v2_next = f'<span id="v2next"{" hidden" if ready or items else ""}>{on if not items else ""}</span>'
    # the page will run the look (files to read, none looked at yet): no card until it has ended
    looking = bool(ready) and not look and not first
    fill = {"{{BASE}}": e(base), "{{LANG}}": e(languages.LANGS.get(lang, {}).get("tag", lang)), "{{TITLE}}": e(t(lang, "brand")),
            "{{SUBTITLE}}": e(t_w(lang, "w_title") if first else t(lang, "subtitle")),
            # As the setup's last step the view has one way out, Finish, which goes to the dashboard
            # (2026-12-04): the header's link to the dashboard was a second one beside
            # it. And the other language keeps the user on this step: the link dropped first=1
            # and showed the monthly panel. On a view whose one button is Open the dashboard the
            # page hides it the same way (panel.html, dashLink; 2026-12-30).
            "{{DASH_LINK}}": "" if first else f'<a id="dashlink" href="{e(base)}/?lang={e(lang)}">{e(t(lang, "open_dash"))}</a>',
            "{{FIRST_Q}}": "first=1&amp;" if first else "",
            # the language is chosen under Settings › Language on the dashboard; only as the setup's
            # last step, when there is no dashboard yet to reach it from, does the panel carry the menu
            "{{LANG_MENU}}": lang_menu(lang, f"{e(base)}/panel?first=1&amp;") if first else "",
            "{{LANG_ROW}}": json.dumps(languages.page_table().get(lang, {}), ensure_ascii=False), "{{CODE}}": e(lang),
            "{{BARS}}": bars(view, lang), "{{VIEW}}": str(view), "{{CUR}}": str(cur), "{{INFOLDER}}": str(ready), "{{WAITING}}": str(waiting),
            "{{STEP_OF}}": e(t(lang, "first_last") if first else t(lang, "v_step", i="{i}", n=STEPS)),
            "{{STEP_NAMES}}": e(json.dumps([t(lang, f"v_name_{i}") for i in range(1, STEPS + 1)], ensure_ascii=False)),
            "{{FIRST}}": "1" if first else "0", "{{RAIL}}": setup_rail(lang) if first else "",
            "{{V1_H}}": e(v1_h), "{{V1_S}}": e(v1_s), "{{V2_H}}": e(v2_h), "{{V3_HEAD}}": done_head(lang, rec, import_days(root), need),
            "{{STEP1}}": need_html, "{{STEP2}}": drop_html, "{{BALANCES}}": more,
            # with files in the folder the way on is one button, whatever else is still to come
            "{{V1_NEXT}}": f'<div class="act end">{v1_next}</div>', "{{V2_NEXT}}": v2_next,
            "{{QUESTIONS}}": questions(lang, q, bool(ready), first),
            "{{STEP5}}": binned(lang, job) + step5(lang, rec, base),
            # what the look found, for the rows on step 2; its questions are QDATA's
            "{{LOOK}}": json.dumps({k: v for k, v in look.items() if k != "questions"}, ensure_ascii=False).replace("</", "<\\/") if look else "null",
            "{{GO}}": e(t(lang, "go")), "{{DRY_HINT}}": e(t(lang, "dry_hint")) if ready or waiting else "",
            "{{BUSY}}": busy,
            "{{SETTINGS}}": e(t(lang, "settings")), "{{MORE}}": e(t(lang, "more_h")),
            "{{JS}}": json.dumps(js_strings(lang), ensure_ascii=False).replace("</", "<\\/"),
            "{{REC}}": json.dumps(rec_strings(lang, root), ensure_ascii=False).replace("</", "<\\/"),
            "{{QDATA}}": json.dumps(qdata(None if looking else q, lang, doc_names(root), root), ensure_ascii=False).replace("</", "<\\/"),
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

