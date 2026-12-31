#!/usr/bin/env python3
"""identify.py — which document of the register a file is, from what the file says.

    python3 .claude/skills/update-dashboard/scripts/identify.py .            # every file in inbox/
    python3 .claude/skills/update-dashboard/scripts/identify.py . FILE       # one file, anywhere
    python3 .claude/skills/update-dashboard/scripts/identify.py . --choose "FILE" doc:KEY|ask
                                    # the user's answer for a file in inbox/ nothing names

WHY. Until 1.5.0 a file was named twice, two ways. The setup read every file (a PDF by the
parsers, a CSV by its columns, an OFX by its account ids); the monthly import, the panel and
fetch.py named a file by its NAME — documents[].file, a pattern taken from the name the first
file had — and the import alone fell back on the contents of a PDF. A name is the least
reliable thing a file carries: a bank names it one way, a browser adds "(1)", an earlier archive
adds "20260812_BMO_CHQ123_", a person renames it. On 2026-12-06 the panel listed all 68 files of
a user's inbox as "not recognised, will not be imported"; the import would have named 47 of
them, and nothing at all could name the Wealthsimple exports. Each rule the name needed had been
added as a patch (the close day, "-2", "(1)", "two documents under one name").

So, one way, for every door: a file is named by what it says.

  a PDF    every PDF parser is offered it; the account the statement prints, matched against the
           register's account ids, names the document (a reconciled reading first)
  a CSV    a broker's file by what it carries (EXPORTS); a bank's own download by the register's
           `csv` map that reads it
  an OFX   by the account ids inside it (accounts[].ofxId, else the last digits of the number)
  an image a screenshot, for the document that takes screenshots (foreign.json)

The name is a hint only where the contents cannot decide: two documents read the same way (a
bank's CSV layout used for two accounts, with no number in it), or a document with nothing to
read it by (a counterparty's ledger). What nothing names is asked: the user says which account
it is (`choose`), and that answer is kept for that file. A file that should not be here at all is
taken out of inbox/ (trash.py): until 2026-12-08 it could be marked "not to be imported" and
left in the folder instead, a second way of doing the same thing that every reader of the
folder had to know about.

Every answer is kept in .firetoad/identified.json under the file's content hash, so a file is
read once — renamed, it is not read again — and the panel draws from what is kept, never reading
a PDF itself (a first inbox of 48 statements took 8.6 s to read). An answer from the contents is
dropped when accounts.json changes; the user's own answer is kept until the file leaves inbox/.
"""
import copy
import csv
import hashlib
import json
import os
import re
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from parsers import parse as parse_file, ParserUnavailable, ParseError, NAMES as PARSERS  # noqa: E402
from parsers import csv_bank  # noqa: E402
import layout  # noqa: E402
import names  # noqa: E402  what a document is called to the user
import live  # noqa: E402  whether an account is still in use

STORE = "identified.json"
IGNORE = {".DS_Store", "README.txt", "Icon\r", ".gitkeep"}
IMAGES = (".png", ".jpg", ".jpeg", ".heic", ".webp")
# What a file may be to come in at all (2026-12-10): what something here reads — a PDF statement
# or pay stub, a bank's or the broker's CSV, an OFX/QFX download, a screenshot of a balance. The
# app's upload refuses anything else before it reaches inbox/ (server.save_inbox), and both pages'
# file pickers offer only these; a Word file or a spreadsheet used to go in and sit there unread.
# What the app takes into inbox/: no picture (2026-12-18, the maintainer: 「目前还不支持截图。」,
# then of the balance read off one: 「一并去掉」). A picture put there another way is named no
# document's, whatever the register keeps (2026-12-18, the maintainer chose it: 「改成乙」).
ACCEPTS = (".pdf", ".csv", ".ofx", ".qfx")


def accepted(name):
    """Whether a file of this name is one of ACCEPTS."""
    return str(name or "").lower().endswith(ACCEPTS)
PDF_PARSERS = tuple(n for n in PARSERS if n not in ("csv", "ofx"))
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
# A broker's file is recognised by what it carries: Wealthsimple's two exports by their column
# sets, an IBKR Activity Statement by its first lines (parsers/ibkr.py). All three land in the
# broker ledgers (broker.py), in one shape. An IBKR statement is one file for both ledgers; its
# document names it with `export: "ibkr"` and `into` the holdings, which is where its balance is.
EXPORTS = {
    "holdings": {"inst": "Wealthsimple", "cols": {"Account Name", "Account Type", "Account Number",
                                                  "Symbol", "Market Value", "Market Value Currency"},
                 "into": "holdings_latest.csv", "reconcile": "positions replace the account's previous snapshot"},
    "activities": {"inst": "Wealthsimple", "cols": {"account_id", "account_type", "activity_type",
                                                    "net_cash_amount", "effective_date"},
                   "into": "broker_activities.csv", "reconcile": "new rows are added"},
    "ibkr": {"inst": "Interactive Brokers", "cols": None, "into": "holdings_latest.csv",
             "reconcile": "cash, change in net asset value, and positions + cash = net asset value, "
                          "as the statement prints them"},
}


def export_of(doc):
    """Which broker file a document is: a key of EXPORTS, or None for any other document."""
    if doc.get("parser"):
        return None
    if doc.get("export") in EXPORTS:
        return doc["export"]
    return next((k for k, spec in EXPORTS.items() if spec["cols"] and spec["into"] == doc.get("into")), None)


# What to do with each target file, for the chat's report: tool knowledge, keyed by file.
NOTES = {
    "spending.csv": "Categorise via merchants.json; a miss is a new merchant for the report.",
    "chequing.csv": "Payroll and broker transfers are typed on the ledger rows. Check every "
                    "Interac sender against the friend ledger before typing anything as income.",
    "rbc_chequing.csv": "Contactless Interac purchases ALSO go to spending.csv, tagged with this "
                        "account's spendTag. An e-Transfer received from the user's own name is a "
                        "move between their banks, not income.",
    "holdings_latest.csv": "Replaces the positions of the accounts the file speaks for. Also refresh accounts.json balances.",
    "broker_activities.csv": "WSDEP / WSINC come from it; the exchange rates come from rates.py, not its 'FX Rate:' rows.",
    "foreign.json": "Read the balances off the image; each account carries its own as-of.",
}
# Why a file was not named, as a code the panel says in the user's language (strings.py
# `why_<code>`); `why` beside it is the English for the chat.
WHY = ("new_account", "new_format", "new_export", "ambiguous", "unread", "pypdf", "no_ofx_doc", "empty", "not_yet")
# the codes whose reason names something the file's reading found: the bank, the accounts
ABOUT = ("not_yet", "no_ofx_doc")

digits = lambda s: re.sub(r"\D", "", s or "")


def _family(parser):
    """What kind of file a document's reader reads: pdf, csv, ofx — or None, read by hand (a
    broker export, a counterparty's ledger, a screenshot), which any file may be."""
    if parser == "ofx":
        return "ofx"
    if parser == "csv":
        return "csv"
    return "pdf" if parser in PDF_PARSERS else None


def never(r, reg):
    """Whether a file nothing names can never be imported as it is, whatever the user answers:
    nothing in it to import, a kind nothing reads yet, or nothing it could be — no registered
    document whose reader could read it (`fits`), a picture when no account is kept from one.
    The panel says "will not be imported" beside it, and the app's import moves it to the Trash
    once it has written (update.bin_unreadable, 2026-12-15: they stayed in the folder month after
    month, in red). A file the user can still name, and a PDF this computer cannot read yet, are
    not: an answer, or the reader, makes them importable."""
    if r.get("label") or r.get("pending"):
        return False
    if r["code"] in ("empty", "not_yet"):
        return True
    if r["code"] in ("unread", "no_ofx_doc"):
        return r.get("kind") == "image" or not any(fits(d, r["path"]) for d in reg.get("documents") or [])
    return False


def fits(doc, path):
    """Whether this document's reader could read this file. The user is never offered, and
    choose() refuses, a document whose reader cannot (2026-12-06: an OFX download pointed at a
    PDF statement's document would fail at the import, after the user had answered). Only what
    can never work is ruled out: an OFX is read by the OFX reader alone, a PDF reader reads only a
    PDF, a CSV reader no PDF, OFX or picture — and a broker's export only a file with that
    export's columns (2026-12-14: a cash-account download offered the broker's holdings and
    activities, and either answer stopped the import), and a bank download's reader only a file
    it reads (2026-12-16)."""
    low = path.lower()
    export = export_of(doc)
    if export:
        return low.endswith(".csv") and sniff_csv(path) == export
    kind = "ofx" if low.endswith((".ofx", ".qfx")) else "pdf" if low.endswith(".pdf") \
        else "image" if low.endswith(IMAGES) else "other"
    fam = _family(doc.get("parser"))
    if kind == "ofx" or fam == "ofx":
        return kind == fam
    if fam == "pdf":
        return kind == "pdf"
    if fam == "csv":
        # a bank download's reader reads the columns its `csv` map names, and nothing else: a
        # notes file is no candidate for it (2026-12-16, testing 1.11.2: once a Wealthsimple cash
        # download's document was in the register, any CSV was asked "which account?", and the
        # one answer offered would have failed at the import)
        if kind != "other":
            return False
        try:
            parse_once(path, "csv", doc.get("csv"))
            return True
        except (ParseError, OSError, ValueError):
            return False
    return True


# ---------------------------------------------------------------- reading a file
_PARSED = {}
_parsed_lock = threading.Lock()


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def parse_once(path, name, spec=None):
    """One reading of a file by one parser, kept for the life of the process: the file is named
    by it and then filed by the same reading. Keyed by size and time as well as path — the app's
    server lives across runs, and a file put back under the same name may be another one."""
    st = os.stat(path)
    k = (os.path.abspath(path), st.st_size, st.st_mtime_ns, name, json.dumps(spec, sort_keys=True))
    with _parsed_lock:
        hit = _PARSED.get(k)
    if hit is None:
        try:
            hit = parse_file(path, name, spec)
        except ParserUnavailable:
            raise
        except ParseError as e:
            hit = e
        except Exception as e:  # noqa: BLE001  a damaged file (pypdf's own errors) is one no parser reads
            hit = ParseError(f"the file cannot be read: {type(e).__name__}: {e}")
        with _parsed_lock:
            _PARSED[k] = hit
    if isinstance(hit, ParseError):
        raise hit
    return copy.deepcopy(hit)


def read_statement(path):
    """Offer the PDF to every parser; the first that reads it wins. (result, None) or (None, why).
    ParserUnavailable (no pypdf) is raised, not swallowed: nothing can be read without it."""
    last = None
    for name in PDF_PARSERS:
        try:
            return parse_once(path, name), None
        except ParseError as e:
            last = str(e)
    return None, last or "no parser reads this layout"


def sniff_csv(path):
    """The broker file a CSV is — "holdings", "activities" or "ibkr" (EXPORTS) — else None."""
    from parsers import ibkr
    if ibkr.is_statement(path):
        return "ibkr"
    try:
        with open(path, encoding="utf-8-sig") as fh:
            header = {c.strip() for c in next(csv.reader(fh), [])}
    except (OSError, UnicodeDecodeError):
        return None
    for kind, spec in EXPORTS.items():
        if spec["cols"] and spec["cols"] <= header:
            return kind
    return None


def _statements(path):
    """Every PDF parser's reading of the file: [(parser, result)]. Raises ParserUnavailable."""
    out = []
    for name in PDF_PARSERS:
        try:
            out.append((name, parse_once(path, name)))
        except ParseError:
            continue
    return out


# ---------------------------------------------------------------- the register
def load_register(root):
    try:
        return json.load(open(layout.path(root, "accounts.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_READERS = []


def readers_hash():
    """The code that names a file — this module and every reader in parsers/ — as one hash. A
    reader that learns a new layout changes it, so every answer kept from before is read again
    (2026-12-14: a cash-account download kept "not recognised" after the update that reads it)."""
    if not _READERS:
        h = hashlib.sha256()
        pdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "parsers")
        for p in [os.path.abspath(__file__)] + sorted(os.path.join(pdir, f) for f in os.listdir(pdir) if f.endswith(".py")):
            with open(p, "rb") as fh:
                h.update(fh.read())
        _READERS.append(h.hexdigest()[:16])
    return _READERS[0]


def register_hash(root):
    """What a kept answer was read against: the register and the readers' code. Either changed,
    and the answer is read again."""
    try:
        return sha(layout.path(root, "accounts.json")) + ":" + readers_hash()
    except OSError:
        return ""


def label(doc, accounts=()):
    """How a document is said in the chat's report and on the panel: a statement of one account
    is that account ("Primary Chequing ·4471", names.py); any other is '<bank> <key>'
    ("Wealthsimple Holdings"). Shown only: a file is matched to its document by `key`."""
    if len(doc.get("covers") or []) == 1 and any(a.get("key") == doc["covers"][0] for a in accounts or ()):
        return names.document(doc, accounts)
    return f"{doc.get('ep', '')} {doc['key']}".strip()


def note(doc):
    return ((doc.get("reconcile") or "") + " " + NOTES.get(doc.get("into"), "")).strip()


def _acct_of(reg, doc):
    by_key = {a["key"]: a for a in reg.get("accounts", [])}
    return by_key.get((doc.get("covers") or [None])[0]) or {}


def _content_free(doc):
    """A document nothing in a file can name: no parser, not a broker export, not screenshots —
    a counterparty's ledger, kept by hand. Only its name says what it is."""
    return not doc.get("parser") and doc.get("into") not in (
        {x["into"] for x in EXPORTS.values()} | {"foreign.json"})


# ---------------------------------------------------------------- the name, as a hint only
_PH = {"<date>": r"(?:20\d{6}|20\d{2}-\d{2}-\d{2})", "<Month D, YYYY>": MONTH + r" \d{1,2}, 20\d{2}"}


def _pattern_rx(pattern):
    stem, ext = os.path.splitext(pattern or "")
    if not stem:
        return None
    body = "".join(_PH.get(p, re.escape(p)) for p in re.split(r"(<date>|<Month D, YYYY>)", stem))
    # a "-2" or a browser's copy number, or a note in brackets, after what the bank wrote
    return re.compile("^" + body + r"(?:-2| \([^)]*\))?" + re.escape(ext) + "$", re.I)


def _literal(pattern):
    """The text of a pattern that is not a placeholder or the extension."""
    return re.sub(r"<[^>]+>", "", os.path.splitext(pattern or "")[0])


def by_name(name, docs, reg):
    """The one document among `docs` the filename points at, or None. Asked only when the
    contents cannot decide. The pattern as a whole (a name an archive gave), the bank's own part
    of it (after the last "_", when it has words of its own), and the last digits of the account
    each document covers."""
    canon = re.sub(r"_+", " ", name)
    hits = []
    for d in docs:
        pats = [d.get("file") or ""]
        tail = pats[0].rsplit("_", 1)[-1]
        if tail != pats[0] and len(re.sub(r"[^A-Za-z0-9]", "", _literal(tail))) >= 3:
            pats.append(tail)
        if any(rx and (rx.match(name) or rx.match(canon)) for rx in map(_pattern_rx, pats)):
            hits.append(d)
    if len(hits) != 1:
        nums = set(re.findall(r"\d{3,}", name))
        by_num = [d for d in (hits or docs)
                  if (n := digits(_acct_of(reg, d).get("id"))[-4:]) and any(x.endswith(n) for x in nums)]
        if len(by_num) == 1:
            return by_num[0]
    return hits[0] if len(hits) == 1 else None


# ---------------------------------------------------------------- naming a file
def ended_for(doc, end):
    """The account this document carried alone, when it ended (`until`) before the period this
    file runs to: the account came another way since (add_account.switch_format), and a file of
    this kind again is that kind again — confirmed, as the first switch was (2026-12-16, the
    maintainer: the two kinds may take turns). Filed silently, it was a month after `until` (D33)
    and the account went on being asked for the other kind."""
    u, covers = doc.get("until"), doc.get("covers") or []
    if u and end and str(end)[:7] > u and len(covers) == 1:
        return covers[0]
    return None


def ofx_end(path):
    """The last day an OFX download runs to (its DTEND), or None."""
    try:
        m = re.search(r"<DTEND>\s*(\d{4})(\d{2})(\d{2})", open(path, encoding="utf-8", errors="replace").read())
    except OSError:
        return None
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None


def name_file(path, reg, name=None):
    """{doc: key | None, by, why, code, kind, end}: the register's document this file is, from what
    it says, and for a statement the last day of the period it prints (`end`, so the panel can say
    which months are still to fetch without reading it again). Reads the file; stores nothing.
    `name` is the file's name when `path` is a copy."""
    name = name or os.path.basename(path)
    low = name.lower()
    docs = reg.get("documents", [])
    # `about`: what the panel names in its reason (2026-12-18, the maintainer: the bank, the
    # accounts, never "this kind" or "these accounts")
    out = lambda doc, by, kind, why=None, code=None, end=None, also=None, acct=None, about=None: {
        "doc": doc["key"] if doc else None, "by": by if doc else None, "kind": kind, "why": why,
        "code": None if doc else code, "end": end if doc else None, "also": (also or {}) if doc else {},
        **({"acct": acct} if acct and not doc else {}), **({"about": about} if about and not doc else {})}

    if low.endswith(IMAGES):
        # never any document's, an account kept from a phone app's screen's included: its
        # balance is typed (2026-12-18)
        return out(None, None, "image", "a picture, and FIRE Toad reads no picture", "unread")

    if low.endswith((".ofx", ".qfx")):
        from parsers import ofx
        try:
            ids = ofx.accounts_in(path)
        except Exception:  # noqa: BLE001
            ids = []
        accts = reg.get("accounts", [])
        def key_of(i):
            exact = [a["key"] for a in accts if a.get("ofxId") == i]
            if exact:
                return exact[0]
            tail = [a["key"] for a in accts if len(digits(a.get("id"))) >= 3 and i.endswith(digits(a.get("id"))[-4:])]
            return tail[0] if len(tail) == 1 else None
        keys = {key_of(i) for i in ids} - {None}
        new = [i for i in ids if key_of(i) is None]
        hit = [d for d in docs if d.get("parser") == "ofx" and keys & set(d.get("covers") or [])]
        if len(hit) == 1 and not new:
            back = ended_for(hit[0], ofx_end(path))
            if back:
                return out(None, None, "ofx", "an OFX download for an account that has come another way since", "new_format", acct=back)
            return out(hit[0], "contents", "ofx")
        if new:
            return out(None, None, "ofx", f"an OFX download for account(s) {', '.join('…' + i[-4:] for i in new)} "
                                          f"the register does not know yet", "new_account")
        if hit:
            return out(None, None, "ofx", "an OFX download whose accounts belong to more than one document", "ambiguous")
        if len(keys) == 1:
            # One account the register has, read from another kind of file (a PDF statement): the
            # user says whether this kind is the account's from now on (add_account.switch_format,
            # 2026-12-16 — until then the file was never importable and the import binned it).
            # Both kinds for one account would overlap (statements.py), so it is never guessed.
            (k,) = keys
            have = sorted({d["key"] for d in docs if k in (d.get("covers") or [])})
            return out(None, None, "ofx", f"an OFX download for an account registered with other files ({', '.join(have)})",
                       "new_format", acct=k)
        if keys:
            have = sorted({d["key"] for d in docs if keys & set(d.get("covers") or [])})
            return out(None, None, "ofx", "an OFX download for accounts registered with other files ("
                       + ", ".join(have) + "); accounts.json has no OFX document for them", "no_ofx_doc",
                       about={"accts": sorted(keys)})
        return out(None, None, "ofx", "an OFX download with no account in it", "unread")

    if low.endswith(".csv"):
        kind = sniff_csv(path)
        if kind:
            hit = [d for d in docs if export_of(d) == kind]
            if hit:
                return out(hit[0], "contents", "export")
            # a broker the register has no document for yet: what the money is for is asked
            # beside the file, and the answer adds the account and the document (add_account.py)
            return out(None, None, "export", f"a file from {EXPORTS[kind]['inst']} ({kind}), and the register has no document "
                                             f"for it", "new_export")
        readers = []
        for d in docs:
            if d.get("parser") == "csv":
                try:
                    parse_once(path, "csv", d.get("csv"))
                    readers.append(d)
                except ParseError:
                    continue
        if len(readers) == 1:
            return out(readers[0], "contents", "bank_csv")
        if readers:
            d = by_name(name, readers, reg)
            if d:
                return out(d, "name", "bank_csv")
            return out(None, None, "bank_csv", "a bank download that more than one document reads the same way, "
                                               "and its name does not say which: " + ", ".join(x["key"] for x in readers),
                       "ambiguous")
        try:
            prof = csv_bank.detect(path)
        except (ParseError, OSError):
            prof = None
        if prof:
            label = csv_bank.PROFILES[prof]["label"]
            # a download with its columns and not one row under them has nothing to import: said,
            # never asked which account it is (2026-12-14, Wealthsimple's empty credit card file)
            if csv_bank.PROFILES[prof].get("header") and len(csv_bank.read_lines(path)) <= 1:
                return out(None, None, "bank_csv", f"a {label} download with no transactions in it", "empty")
            if csv_bank.PROFILES[prof].get("notYet"):
                return out(None, None, "bank_csv", f"a {label} download FIRE Toad does not read yet ({prof})", "not_yet",
                           about={"bank": label})
            return out(None, None, "bank_csv", f"a {label} transaction download no document "
                                               f"of the register reads", "new_account")

    if low.endswith(".pdf"):
        try:
            reads = _statements(path)
        except ParserUnavailable as e:
            return out(None, None, "statement", f"{e}", "pypdf")
        hits, plain, seen, ends, others = [], [], [], {}, {}
        for parser, res in reads:
            parts = res.get("accounts") or [res]
            d4 = digits(parts[0].get("account"))[-4:]
            end = (parts[0].get("period") or res.get("period") or {}).get("to")
            seen.append((parser, parts[0], d4))
            # one statement may print several accounts (a BMO chequing statement prints the
            # savings account too): the import reads each, so each is counted as in the folder
            for x in parts[1:]:
                x4 = digits(x.get("account"))[-4:]
                for d in docs:
                    if x4 and d.get("parser") == parser and digits(_acct_of(reg, d).get("id")).endswith(x4):
                        others.setdefault(parser, {})[d["key"]] = (x.get("period") or res.get("period") or {}).get("to")
            for d in docs:
                if d.get("parser") != parser:
                    continue
                ends.setdefault(d["key"], end)
                if not d4:
                    plain.append(d)
                elif digits(_acct_of(reg, d).get("id")).endswith(d4):
                    hits.append((bool(res["reconcile"]["ok"]), d))
        # a reading that reconciles is trusted over one that does not
        best = [d for ok, d in hits if ok] or [d for ok, d in hits]
        best = list({d["key"]: d for d in best}.values()) or list({d["key"]: d for d in plain}.values())
        also = lambda d: {k: v for k, v in others.get(d.get("parser"), {}).items() if k != d["key"]}
        if len(best) == 1:
            back = ended_for(best[0], ends.get(best[0]["key"]))
            if back:
                return out(None, None, "statement", "a statement for an account that has come another way since",
                           "new_format", acct=back)
            return out(best[0], "contents", "statement", end=ends.get(best[0]["key"]), also=also(best[0]))
        if best:
            d = by_name(name, best, reg)
            if d:
                return out(d, "name", "statement", end=ends.get(d["key"]), also=also(d))
            return out(None, None, "statement", "a statement more than one document could be, and its name does not "
                                                "say which: " + ", ".join(x["key"] for x in best), "ambiguous")
        if seen:
            parser, part, d4 = seen[0]
            what = part.get("product") or part.get("kind") or "statement"
            # an account the register has, by its number, whose statements came another way (an
            # OFX download, a CSV): which kind is the account's is the user's to say (new_format)
            mine = [a for a in reg.get("accounts", []) if d4 and len(digits(a.get("id"))) >= 4
                    and digits(a.get("id")).endswith(d4) and not live.is_closed(a)]
            if len(mine) == 1:
                return out(None, None, "statement", f"a {parser.split('_')[0].upper()} {what} for an account registered "
                                                    f"with other files", "new_format", acct=mine[0]["key"])
            return out(None, None, "statement", f"a {parser.split('_')[0].upper()} {what} for the account ending "
                                                f"{d4 or '(no number)'}, which the register does not have", "new_account")

    # nothing in the file names it: only a document that has nothing to read it by goes by name
    d = by_name(name, [x for x in docs if _content_free(x)], reg)
    if d:
        return out(d, "name", "other")
    return out(None, None, "other", "FIRE Toad reads no statement in this file", "unread")


# ---------------------------------------------------------------- what is kept
_store_lock = threading.Lock()


def _store_path(root):
    return os.path.join(layout.state_dir(root), STORE)


def _load(root):
    try:
        st = json.load(open(_store_path(root), encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    st.setdefault("register", "")
    st.setdefault("files", {})
    # the user's answer is a document; a "skip" kept by an earlier version is not one any more
    st["user"] = {h: a for h, a in (st.get("user") or {}).items() if isinstance(a, dict) and a.get("doc")}
    # {file hash: {a broker's account number: the typed account's key, or "new"}} (answer_account)
    st.setdefault("accounts", {})
    return st


def _save(root, st):
    p = _store_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, ensure_ascii=False, indent=1)
    layout.replace(tmp, p)


def _update(root, fn):
    with _store_lock:
        st = _load(root)
        fn(st)
        _save(root, st)
        return st


def identify(root, path, reg=None, read=True, name=None, h=None, draft=False):
    """What one file is: {name, path, sha, doc (the register's document or None), key, label,
    by ("contents" | "name" | "user"), kind, why, code, pending}.

    read=False never opens the file beyond its hash: a file nobody has read yet comes back
    `pending` (the panel draws at once and the server reads it in the background).

    draft=True: `reg` is a register not written yet — the import's, with the broker accounts it
    is about to add (update.broker_accounts). A broker's file kept as having no document is read
    again against it, and that answer is not kept: it is the written register's to keep."""
    reg = load_register(root) if reg is None else reg
    name = name or os.path.basename(path)
    h = h or sha(path)
    rh = register_hash(root)
    st = _load(root)
    docs = {d["key"]: d for d in reg.get("documents", [])}
    res = {"name": name, "path": path, "sha": h, "doc": None, "key": None, "label": None, "by": None,
           "kind": None, "why": None, "code": None, "end": None, "also": {}, "pending": False}
    mine = st["user"].get(h)
    kept = st["files"].get(h) if st.get("register") == rh else None
    if kept and kept.get("code") in ABOUT and not kept.get("about"):
        kept = None                           # kept before the reason named its bank or accounts: read again
    if draft and (kept is None and read or kept and kept.get("code") == "new_export"):
        kept = name_file(path, reg, name)     # never kept: the written register's answer is
    elif kept is None and read:
        kept = name_file(path, reg, name)
        if kept.get("code") != "pypdf":       # read again once pypdf is there
            def put(s):
                if s.get("register") != rh:
                    s["register"], s["files"] = rh, {}
                s["files"][h] = kept
            _update(root, put)
    if kept:
        res.update({k: kept.get(k) for k in ("by", "kind", "why", "code", "end")}, also=kept.get("also") or {})
        if kept.get("acct"):
            res["acct"] = kept["acct"]                 # new_format: the account the file is, by its number
        if kept.get("about"):
            res["about"] = kept["about"]               # what the reason names (ABOUT)
        res["key"] = kept.get("doc") if kept.get("doc") in docs else None
    elif not mine:
        res["pending"] = True
    # Which document a file is stays the file's to say first; the user's answer holds only
    # where it says nothing.
    if mine and not res["key"] and mine.get("doc") in docs:
        res.update(key=mine["doc"], by="user", pending=False)
    if res["key"]:
        res["doc"] = docs[res["key"]]
        res["label"] = label(res["doc"], reg.get("accounts") or [])
        res["why"] = res["code"] = None
    return res


def files_in(root):
    """Every file under inbox/, its folders included (an import has always taken them), as
    (name relative to inbox/, path). In order of name without its ending, so "May.pdf" is before
    "May (1).pdf", and the second download is the one called a duplicate (update.py plan.copies)."""
    inbox = os.path.join(root, "inbox")
    out = []
    for dirpath, dirs, files in os.walk(inbox):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for f in sorted(files, key=lambda f: (os.path.splitext(f), f)):
            if f in IGNORE or f.startswith("."):
                continue
            p = os.path.join(dirpath, f)
            out.append((os.path.relpath(p, inbox), p))
    return out


def inbox(root, read=True, reg=None):
    """identify() for every file in inbox/, in name order; what is kept for a file no longer
    there is let go (an imported statement's entry, a user's answer about a deleted file).
    `reg` is a register not written yet (identify's draft)."""
    draft = reg is not None
    reg = load_register(root) if reg is None else reg
    paths = files_in(root)
    hashes = {p: sha(p) for _n, p in paths}
    out = [identify(root, p, reg, read=read, name=n, h=hashes[p], draft=draft) for n, p in paths]
    if not draft:
        mark_already(root, out, reg)
    here = set(hashes.values())
    st = _load(root)
    if (set(st["files"]) | set(st["user"]) | set(st["accounts"])) - here:
        def prune(s):
            s["accounts"] = {k: v for k, v in s["accounts"].items() if k in here}
            s["files"] = {k: v for k, v in s["files"].items() if k in here}
            s["user"] = {k: v for k, v in s["user"].items() if k in here}
        _update(root, prune)
    return out


def mark_already(root, files, reg):
    """`already` on a statement whose every account already has it in statements.csv — the same
    account, closing the same day: imported before, said beside the file on the import page (2026-12-19,
    the maintainer chose it from three drawn). For the page only: the import reads it as always,
    rows matched one by one, so nothing is recorded twice and a row since taken out of a ledger
    comes back. Worked out each time, never kept: an import changes what is filed. A download
    has no closing day here and is not marked."""
    p = layout.path(root, "statements.csv")
    try:
        with open(p, encoding="utf-8") as fh:
            have = {(r.get("account"), r.get("to")) for r in csv.DictReader(fh)}
    except OSError:
        return
    docs = {d.get("key"): d for d in reg.get("documents") or []}
    for r in files:
        d = docs.get(r.get("key"))
        if not d or not r.get("end") or len(d.get("covers") or []) < 1:
            continue
        want = {(d["covers"][0], r["end"])} | {(k, e) for k, e in (r.get("also") or {}).items() if e}
        if want <= have:
            r["already"] = True


_filling = threading.Lock()


def fill(root):
    """Read every file in inbox/ nothing is kept for — the server runs this in the background so
    the panel never waits on a PDF. True when this call did the reading, False when another
    call already is."""
    if not _filling.acquire(blocking=False):
        return False
    try:
        inbox(root, read=True)
        return True
    finally:
        _filling.release()


def choose(root, name, choice):
    """The user's answer for one file in inbox/ that nothing names: "doc:<key>" — it is that
    document's. "ask" takes the answer back. Kept under the file's hash until the file leaves
    inbox/. Returns identify() of the file after it. (A file not to be imported at all is taken
    out of the folder: trash.py.)"""
    inbox_dir = os.path.realpath(os.path.join(root, "inbox"))
    path = os.path.realpath(os.path.join(inbox_dir, name))
    if not path.startswith(inbox_dir + os.sep) or not os.path.isfile(path):
        raise ValueError(f"no file {name!r} in inbox/")
    reg = load_register(root)
    if choice.startswith("doc:") and any(d["key"] == choice[4:] for d in reg.get("documents", [])):
        if not fits(next(d for d in reg["documents"] if d["key"] == choice[4:]), path):
            raise ValueError(f"{choice[4:]!r} is read from another kind of file; {name!r} cannot be its")
        ans = {"doc": choice[4:]}
    elif choice == "ask":
        ans = None                              # take the answer back
    else:
        raise ValueError(f"{choice!r}: the answer is doc:<document key> or ask")
    h = sha(path)
    def put(s):
        if ans is None:
            s["user"].pop(h, None)
        else:
            s["user"][h] = ans
    _update(root, put)
    return identify(root, path, reg, read=False, name=name, h=h)


def account_answers(root):
    """{a broker's account number: the key of the typed account it is, or "new"}: what the user
    said about the accounts the files in inbox/ list (add_account.broker_new)."""
    kept = _load(root)["accounts"]
    out = {}
    for _n, p in files_in(root) if kept else ():
        out.update(kept.get(sha(p)) or {})
    return out


def answer_account(root, names, acct, answer):
    """Keep one such answer with every file in inbox/ that lists the account, or take it back
    (None). It goes with the files; the import writes it into the register."""
    hashes = [sha(p) for n, p in files_in(root) if n in names]
    def put(s):
        for h in hashes:
            mine = s["accounts"].setdefault(h, {})
            mine.pop(acct, None)
            if answer:
                mine[acct] = answer
            if not mine:
                del s["accounts"][h]
    _update(root, put)


def main(argv):
    root = os.path.abspath(argv[1]) if len(argv) > 1 else os.getcwd()
    if "--choose" in argv:
        i = argv.index("--choose")
        if len(argv) < i + 3:
            print('usage: identify.py <workspace> --choose "<file in inbox>" doc:<KEY>|ask')
            return 2
        try:
            r = choose(root, argv[i + 1], argv[i + 2])
        except ValueError as e:
            print(f"✗ {e}"); return 2
        print(f"  {r['name']}  →  {r['label'] or r['why']}")
        return 0
    paths = [os.path.abspath(p) for p in argv[2:]]
    rows = [identify(root, p) for p in paths] if paths else inbox(root)
    if not rows:
        print("inbox/ is empty")
        return 0
    w = max(len(r["name"]) for r in rows)
    for r in rows:
        if r["key"]:
            print(f"  {r['name']:<{w}}  →  {r['label']}  (by {r['by']})")
        else:
            print(f"  {r['name']:<{w}}  ✗  {r['why']}")
    return 1 if any(not r["key"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
