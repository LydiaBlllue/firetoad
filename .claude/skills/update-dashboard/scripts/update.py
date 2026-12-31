#!/usr/bin/env python3
"""update.py — the monthly import as one local run.

    python3 .claude/skills/update-dashboard/scripts/update.py .            # say what would happen
    python3 .claude/skills/update-dashboard/scripts/update.py . --write    # do it
    ... --json                                                              # the summary as JSON
    ... --hand rows.json    # statements read by the model, transcribed: [{file, doc, account,
                            #   period{from,to}, opening, closing, rows[{date, description,
                            #   amount, balance}], totals{...}}]; amounts signed the ledger's way
    ... --write --set 3=Shopping --ok   # with the answers to the look's questions (confirm.py's --set)

WHY. Until 2026-09-14 the import was: a script parsed each statement and PRINTED every row, and
the model then categorised the rows, typed them, and wrote the ledgers by hand. So the model read
every transaction every month even when every parser succeeded, and the README's "nothing leaves
your computer" was true of the files and false of their contents. Arithmetic and bookkeeping do
not need a model. This script does Steps 0–7 of the update-dashboard skill for everything a
parser can read, and prints a summary: what was filed, and the short list of things a program
cannot decide. Those — and only those — are what the model reads:

  · a merchant seen for the first time (filed as Other meanwhile — or as the starter map of
    common chains suggests — and queued in decisions.json);
  · an e-Transfer whose other side it cannot name (typed by default, queued the same way);
  · a ledger row it could not type (left blank; D22 keeps pointing at it);
  · a file no parser reads: a statement that does not reconcile, a layout nobody wrote a parser
    for, a screenshot of an account held abroad. A statement like that is read by the model —
    the one thing it still opens — but only transcribed: the rows and the printed totals come
    back as JSON (`--hand rows.json`), and this script reconciles them and files them the same
    way it files a parser's. A transcription that does not add up is refused, not written.

What it never does: infer an account from a filename (identify.py names each file by what it
says, and anything it cannot name stops the run or waits for the user's word), write a row that does not reconcile, or type a repayment as income
(the counterparty ledger is checked first, the way D10 checks it afterwards).

The questions come before the write (2026-12-10). The look (no --write) writes the import into
a copy of findata/ in a temporary folder and returns the questions as confirm.py would ask them
afterwards — every fact and memory a card shows included — so the user answers them first, and
--write applies the answers (`--set`, `--ok`, confirm.py's own) inside the same write. Until
then the import wrote first and asked after, and an Undo had to exist for a wrong answer or an
unwanted file; it was taken out the same day.

A write is all or nothing. Before the first byte, findata/ is copied to .undo/ with the list of
files the run will move out of inbox/ (snapshots.py); if anything fails before the update record
is appended — the answers included — that copy is put back and the files return to inbox/. On
2026-10-25 a run died after the ledgers were written and before the activities merge, and the
books had to be taken apart by hand. The copy is dropped once the run has finished.

Exit 0: done (or, without --write, the plan). 1: stopped before writing — an unnamed file, an
identical pair that classifies as two documents, a statement that does not follow its ledger —
or the write failed and was rolled back. 2: written, but a checker found something. 3: pypdf
is missing; nothing can be parsed.
"""
import argparse
import time
import collections
import copy
import csv
import datetime
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CHECKS = os.path.join(os.path.dirname(os.path.dirname(SKILL)), "skills", "workspace-checks", "scripts")
sys.path.insert(0, SKILL)
from parsers import parse as parse_file, ParserUnavailable, ParseError  # noqa: E402
sys.path.insert(0, HERE)
import layout  # noqa: E402
import identify  # noqa: E402  which document each file is, by what it says
import seen_accounts  # noqa: E402
import categories  # noqa: E402
import fixed  # noqa: E402  which spending rows are a declared payment
import rebuild  # noqa: E402
import verbs  # noqa: E402
import jlock  # noqa: E402  one writer at a time, both doors
import loans  # noqa: E402  what a borrower still owes (loans.py)
import statements  # noqa: E402  one row per statement, and the gaps between them (schema 20)
import live  # noqa: E402  whether an account is still in use (live.py)
import names as naming  # noqa: E402  what an account is called on every screen
import money as currency  # noqa: E402  money.py, the table of exchange rates (schema 22); money() below formats an amount
import rates  # noqa: E402  the Bank of Canada's rates, fetched into that table
import prices  # noqa: E402  the benchmark's prices, after every import
import afterwrite  # noqa: E402  rebuild, re-point the fingerprint, check the money
import broker  # noqa: E402  the broker ledgers, and how a broker's file is read into them
import snapshots  # noqa: E402  the copy in .undo/ a failed write is put back from
import tempfile
from clock import clock  # noqa: E402
import ai  # noqa: E402  AI assist, where the maps miss (ai.py; off unless the user turned it on)
import pay  # noqa: E402  pay held to the plan's (pay.py, schema 25)
import usual  # noqa: E402  the newest month every source has reported in full
sys.path.insert(0, os.path.join(os.path.dirname(SKILL), "setup", "scripts"))
import add_account  # noqa: E402  a broker's new account, added the way setup writes one
sys.path.insert(0, CHECKS)
from check_data import merchant_key, refund_pool  # noqa: E402  the one definition of "the same merchant"

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
LONG = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
        "October", "November", "December")
LEDGER_COLS = layout.LEDGER_COLS
SPEND_COLS = ["date", "amount", "currency", "category", "note"]
REWARD_COLS = ["date", "amount", "currency", "note"]
# The interest a card statement charged (1.0.1): its printed Interest total, which the card parsers
# already read to reconcile. One row per statement; a card paid in full has rows of 0.00.
INTEREST_COLS = ["date", "account", "statement", "interest"]
CARD_PDF_PARSERS = ("rbc_visa", "bmo_mastercard")
# How a bank's statement names a broker when it does not spell its name: money to or from one is
# moved, never spent, whether or not its file is in the register yet.
BROKER_WORDS = {"Wealthsimple": ("WSINVESTMENT", "WSIMPLE"), "Interactive Brokers": ("INTERACTIVEBROKERS", "IBKR")}
# A card's cash back or points turned into money (2026-10-28: a redemption sat as a
# credit nobody claimed). Income, shown on its own line, never pay (FINANCE.md §2).
REWARD = re.compile(r"CASH\s*BACK|REWARDS?\b|REDEMPTION|REDEEM|POINTS\s+(?:CREDIT|CONVERSION)", re.I)
NEW_MERCHANT_CATEGORY = "Other"      # a merchant nobody has decided, until the user does
# Common Canadian chains, shipped with the setup and owned by nobody: a first sighting the starter
# map knows is filed under its category instead of Other, and is still asked (a user's
# first import put every purchase in Other, 2026-10).
STARTER = os.path.join(os.path.dirname(SKILL), "setup", "data", "starter_merchants.json")


def _words(s):
    return " " + re.sub(r"[^A-Z0-9&]+", " ", s.upper().replace("'", "").replace("\u2019", "")).strip() + " "


def starter_category(key, patterns=None):
    """The starter map's category for a merchant, or None: the longest pattern whose words all
    appear, in order and whole, in the merchant's."""
    if patterns is None:
        try:
            patterns = json.load(open(STARTER, encoding="utf-8")).get("patterns", [])
        except (OSError, ValueError):
            patterns = []
    w = _words(key)
    hits = [p for p in patterns if _words(p["match"]) in w]
    return max(hits, key=lambda p: len(p["match"]))["category"] if hits else None


def iso_to_date(s):
    return datetime.date.fromisoformat(s)


def short(d):
    return f"{MONTHS[d.month - 1]} {d.day}"


def stamp(d):
    return d.strftime("%Y%m%d")


def name_date(path):
    """The statement date a filename carries ("…2026-09-25.pdf", "October 5, 2026.pdf"); a name
    with no date sorts last. Only a fallback for a file whose own period cannot be read
    (`statement_order`). A name archive/ gave it starts with the day it was filed away
    (`20260812_<tag>_April 2, 2026.pdf`), so the date after that comes first."""
    n = os.path.basename(path)
    filed = re.match(r"(\d{8})_(.+)$", n)
    for s in ((filed.group(2), n) if filed else (n,)):
        m = re.search(r"((?:19|20)\d{2})-?(0[1-9]|1[0-2])-?(0[1-9]|[12]\d|3[01])", s)
        if m:
            return "".join(m.groups())
        m = re.search(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})", s)
        if m and m.group(1) in LONG:
            return f"{m.group(3)}{LONG.index(m.group(1)) + 1:02d}{int(m.group(2)):02d}"
    return "99999999"


# One reading of each file: identify.py names it by that reading, the batch is put in order by
# what the statements print, and the same reading is then filed, so a PDF is not read twice.
parse_once = identify.parse_once


def statement_order(plan, path, doc):
    """Where a file goes in the batch: by the last day of the period the statement itself prints,
    so the months of one account are filed oldest first whatever the files are called
    (2026-12-04: seven statements of one chequing account, renamed by an earlier archive to
    `20260812_<tag>_<Month D, YYYY>.pdf`, all carried the day they were filed away and went
    in alphabetically — April first — and the run stopped on "a statement in between is
    missing"). A file no parser reads falls back to its transcription, then to its name."""
    name = os.path.basename(path)
    end = None
    if doc.get("parser"):
        try:
            res = parse_once(path, doc["parser"], doc.get("csv"))
            end = (res.get("accounts") or [res])[0]["period"]["to"]
        except Exception:                     # unreadable here is said where it is filed, not here
            end = None
    if end is None and name in plan.hand:
        end = (plan.hand[name].get("period") or {}).get("to")
    try:
        return stamp(iso_to_date(end)), name_date(path)
    except (TypeError, ValueError):
        return name_date(path), name_date(path)


def money(v):
    return f"${v:,.0f}"


def digits(s):
    return re.sub(r"\D", "", s or "")


jload = layout.read_json


def jsave(p, obj):
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(p, "a", encoding="utf-8").write("\n")


def csv_rows(p):
    return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if os.path.exists(p) else []


# ---------------------------------------------------------------- the workspace as the run sees it
class Workspace:
    def __init__(self, root, reg=None):
        """`reg`, when given, is the register as this import will write it (broker_accounts)."""
        self.root = root
        fd = lambda n: layout.path(root, n)
        self.fd = fd
        self.reg = reg if reg is not None else jload(fd("accounts.json"))
        if not self.reg:
            raise SystemExit("no findata/register/accounts.json — the setup skill writes it")
        self.accounts = self.reg["accounts"]
        self.by_key = {a["key"]: a for a in self.accounts}
        self.docs = self.reg.get("documents", [])
        self.profile = jload(fd("profile.json"), {})
        self.funds = jload(fd("funds.json"), {"plan": {"flows": []}, "funds": []})
        self.banks = jload(fd("banks.json"), {"assets": [], "debts": []})
        self.merchants = jload(fd("merchants.json"), {"merchants": []})
        self.filings = jload(fd("filings.json"), {"filed": {}})
        self.decisions = jload(fd("decisions.json"), {"decisions": []})
        self.imports = jload(fd("imports.json"), {"imports": []})
        self.today = datetime.date.today()
        self.user = (self.profile.get("user") or "").upper()
        self.broker = next((a["inst"] for a in self.accounts if a.get("role") == "grow" and a.get("value") == "export"), "")
        # every broker an account is read from, each export's institution once (2026-12-14: two)
        self.brokers = list(dict.fromkeys(a["inst"] for a in self.accounts if a.get("value") == "export" and a.get("inst")))
        cp_doc = next((d for d in self.docs if d.get("counterparty")), None)
        self.cp = cp_doc["counterparty"] if cp_doc else None
        self.cp_rows = csv_rows(fd(cp_doc["into"])) if cp_doc and cp_doc.get("into") else []
        self.loans = [a for a in self.accounts if loans.is_loan(a)]
        # who sends money and what it is, answered once (register/senders.json): the rule the
        # user used to keep in prose, as data both doors read (2026-11-07)
        self.senders = [s for s in (jload(fd("senders.json"), {}) or {}).get("senders", [])
                        if s.get("match") and s.get("type") in SENDER_LABEL]
        # accounts elsewhere the user has said are their own, by the number a statement prints
        # for them: a transfer to or from one is typed and not asked again (2026-11-12)
        self.own_elsewhere = {str(x.get("match")) for x in (jload(fd("senders.json"), {}) or {}).get("ownAccounts", [])
                              if x.get("match")}
        flows = self.funds.get("plan", {}).get("flows", [])
        self.rent = [f["amount"] for f in flows if f.get("kind") == "committed"]
        self.cards = [a for a in self.accounts if a.get("kind") == "Credit card"]
        # What spending.csv already says about a merchant merchants.json has no row for: the
        # rows were filed under one category, so a new row of the same merchant follows them.
        self.row_cats = collections.defaultdict(set)
        for r in csv_rows(fd("spending.csv")):
            self.row_cats[merchant_key(r["note"])].add(r["category"])
        self.bank_accts = [a for a in self.accounts if a.get("src") == "banks.json"]

    def account_for(self, doc, parsed_digits):
        """The register row a parsed account belongs to: the statement's own digits decide,
        never the filename. The document's `covers` is tried first, then every account at the
        same institution (one BMO PDF can carry two accounts)."""
        cands = [self.by_key[k] for k in doc.get("covers", []) if k in self.by_key]
        cands += [a for a in self.accounts if a.get("inst") == doc.get("ep") and a not in cands]
        # an OFX download names each account by the bank's own id, which setup keeps as ofxId
        exact = [a for a in cands if parsed_digits and a.get("ofxId") == parsed_digits]
        if exact:
            return exact[0]
        # a broker's account keeps the broker's reference as its id; the number its own download
        # prints is `downloadId` (add_account.py, 2026-12-14)
        printed = [a for a in cands if parsed_digits and digits(a.get("downloadId"))
                   and digits(a.get("downloadId")).endswith(parsed_digits[-4:])]
        if printed:
            return printed[0]
        if doc.get("parser") == "ofx":
            # RBC's id ends in the account number the register already has; BMO's is its own and
            # needs ofxId. One account whose number the id ends with is that account, never more.
            tail = [a for a in cands if digits(a.get("id")) and parsed_digits.endswith(digits(a.get("id"))[-4:])]
            return tail[0] if len(tail) == 1 else None
        if parsed_digits:
            for a in cands:
                if digits(a.get("id")) and digits(a.get("id")).endswith(parsed_digits[-4:]):
                    return a
        return cands[0] if len(cands) == 1 or not parsed_digits else None

    def doc_for_account(self, key):
        return next((d for d in self.docs if key in d.get("covers", []) and d.get("parser")), None)

    def doc_name(self, doc):
        """What the report and the questions call a document: a statement of one account is
        that account ("Primary Chequing ·4471", names.py); any other, its key less a number."""
        if len(doc.get("covers") or []) == 1 and doc["covers"][0] in self.by_key:
            return naming.document(doc, self.accounts)
        return re.sub(r"\s*\d+$", "", doc["key"])


# ---------------------------------------------------------------- what a ledger row is
def merchant_of_debit(desc):
    """'Contactless Interac purchase - 1111 FARM BOY #17 OTTAWA ON' -> 'FARM BOY #17 OTTAWA ON';
    'Debit Card Purchase, FORTINOS' -> 'FORTINOS' (BMO's wording, in its PDF and its OFX alike:
    until 2026-11-04 the words stayed on the merchant, so every BMO debit merchant read as new)."""
    m = re.search(r"interac\s+purchase[\s,\-]*(?:\d{3,}\s*)?(.*)$", desc, re.I) \
        or re.search(r"(?:debit\s*card|point\s+of\s+sale|pos)\s*purchase[\s,\-]*(?:\d{3,}\s*)?(.*)$", desc, re.I) \
        or re.search(r"^(?:spend\s+prepaid|prepaid\s+card\s+purchase)\s*(.*)$", desc, re.I)
    return (m.group(1) if m else desc).strip(" ,-")


SENDER_NOISE = re.compile(r"\b(?:INTERACE?|E-?TRANSFERS?|ETRANSFER|E-?TRF|AUTODEPOSIT|AUTO-DEPOSIT|RECEIVED|RECD|SENT|FROM|TO|"
                          r"REQUEST|FULFILLED|ONLINE|BANKING|TRANSFER|REF|MEMO)\b", re.I)


def sender_of(desc):
    """'e-Transfer received ALEX NG' → 'ALEX NG': the person on the other side of an e-Transfer,
    the bank's own words for the transfer and every reference number taken off. Empty when the
    statement prints no name (BMO)."""
    s = re.sub(r"\S*\d\S*", " ", desc or "")          # reference numbers, dates, anything with a digit
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)         # 'InteracE-TransferReceived' → words
    s = SENDER_NOISE.sub(" ", s)
    s = re.sub(r"[^A-Za-z' ]", " ", s)
    return re.sub(r"\s+", " ", s).strip().upper()


def sender_key(name):
    return re.sub(r"[^A-Z0-9]", "", (name or "").upper())


# how a sender's rule types the row (senders.json `type` → the ledger's type and label; the same
# words confirm.py writes when the user answers the question)
SENDER_LABEL = {"Payroll": "Pay (e-Transfer)", "Gift": "e-Transfer received (family or gift)", "Other": "e-Transfer received",
                "Transfer": "e-Transfer between your own accounts", "Repayment": "Paid back (e-Transfer)"}


def payee_of(desc):
    """'Pre-AuthorizedPayment,HYDRO OTTAWA' -> 'HYDRO OTTAWA': who a chequing payment went to, the
    bank's own words for how it was paid taken off."""
    s = re.sub(r"^\s*(?:pre-?authori[sz]ed\s*(?:payment|debit)?|bill\s*p(?:ay)?m(?:en)?t|misc\.?\s*payment|"
               r"\bpap\b)[\s,\-:]*", "", desc, flags=re.I)
    return s.strip(" ,-") or desc.strip()


# The chequing rows that are spending as well (FINANCE.md §3a): written to spending.csv too, so the
# chain still closes in the ledger and the money is counted once, where purchases are. A purchase
# at a till is categorised by its merchant; the rest by type, the payee first where there is one.
SPENT = {"Debit purchase": None, "Bill": "Bills", "Payment": "Other", "Rent": "Housing",
         "Cash": "Cash", "Fee": "Fees", "Interest": "Fees"}


# What a chequing statement says about a row a program can type without asking (2026-10-28:
# 64 rows were left untyped -- property tax, insurance, a phone plan, a government
# refund, a cash withdrawal, a transfer to a bank the register does not know). Recognition, not
# judgement: a row none of these matches is still left for the model, and a transfer to an
# account nobody registered is typed and asked.
# A bill is named by who is paid, never by how: a pre-authorized debit can as well be a gym.
BILL = re.compile(r"PROPERTY\s*TAX|\bTAXES\b|INSURANCE|ASSURANCE|\bINS\b|\bBELL\b|ROGERS|TELUS|"
                  r"KOODO|VIRGIN\s*PLUS|FREEDOM\s*MOBILE|\bSHAW\b|VIDEOTRON|HYDRO|ENBRIDGE|"
                  r"UTILIT|\bWATER\b")
# How a payment to someone outside the register leaves chequing. It is spending (FINANCE.md §3a);
# what it bought is the payee's, looked up like any merchant.
PAYMENT = re.compile(r"BILL\s*P(?:AY)?M(?:EN)?T|\bPAP\b|PRE-?AUTHORI[SZ]ED|MISC\.?\s*PAYMENT")
GOVERNMENT = re.compile(r"\bGST\b|\bHST\b|CANADA\s*(?:FED|PRO|CHILD|CARBON)|\bCRA\b|\bCCB\b|"
                        r"CLIMATE\s*ACTION|\bCAIP\b|TAX\s*REFUND|\bEI\b|EMPLOYMENT\s*INS|\bCPP\b|"
                        r"\bOAS\b|GOVERNMENT|\bGOVT?\b|PROV(?:INCE)?\s*OF|TRILLIUM")
CASH = re.compile(r"\bATM\b|\bABM\b|CASH\s*WITHDRAWAL|\bW/D\b")
OTHER_ACCOUNT = re.compile(r"TRANSFER|\bTFR\b|\bWIRE\b|\bDRAFT\b")


def other_account(desc, acc):
    """The number a statement prints for the account on the other side of a transfer, or None:
    the last run of three or more digits in the description that is not this account's own
    ("OnlineTransfer,TF0006#4471-9032" seen from …471 → 9032; "Online Banking transfer - 6100"
    → 6100). What a transfer to an account outside the register is known by."""
    own = digits((acc or {}).get("id"))
    runs = [g for g in re.findall(r"\d{3,}", desc or "") if not (own and (own in g or g in own))]
    return runs[-1] if runs else None


def type_row(ws, acc, desc, amt, when, holder=None):
    """(type, label, ask) for one ledger row. `ask` is a decisions.json item when the row was
    typed by default rather than by evidence; None otherwise. Blank type means: a program cannot
    tell, the model will.

    `holder` is the account holder the statement itself prints. The user's name in profile.json
    is the one they go by, and a bank shows the legal one (2026-10: the two differed, and every
    e-Transfer between the user's own banks was typed as income), so an e-Transfer naming
    either is the user's own money moving."""
    d = desc.upper()
    dn = re.sub(r"[^A-Z0-9]", "", d)
    owns = {n for n in (re.sub(r"[^A-Z0-9]", "", x.upper()) for x in (ws.user, holder or "")) if n}
    cp_first = (ws.cp or "").split()[0].upper() if ws.cp else None

    if "INTERACPURCHASE" in dn or "CONTACTLESS" in dn or "POSPURCHASE" in dn or "DEBITCARDPURCHASE" in dn \
            or dn.startswith(("SPENDPREPAID", "PREPAIDCARDPURCHASE")):
        return "Debit purchase", "Debit purchase — " + merchant_key(merchant_of_debit(desc)).title(), None
    # A broker's cash account says what each row is in its own words (csv_bank, wealthsimple_cash):
    # money between the user's accounts at the broker, and the transfer they set up from their bank
    # to arrive every two weeks. A one-off EFT in is left alone: it could as well be pay.
    if dn.startswith("INTERNALTRANSFER"):
        return "Transfer", f"Transfer {'to' if amt < 0 else 'from'} another {ws.broker or 'broker'} account", None
    if dn.startswith("DEPOSITEFTRECURRING") and amt > 0:
        return "Transfer", "Recurring deposit from your bank", None
    # An e-Transfer says so with its hyphen; "OnlineTransfer" contains the letters ETRANSFER and
    # is a bank's own transfer (the first run typed a card payment as one, 2026-09-14).
    if "INTERAC" in dn or re.search(r"E-TRANSFER", d):
        received = amt > 0
        if any(n in dn for n in owns):
            return "Transfer", "e-Transfer between your own accounts", None
        # Someone the user has lent to, under any name the register knows them by: money back
        # is a repayment, money out is more lending — neither is income or spending (loans.py).
        for ln in ws.loans:
            if loans.named_in(ln, desc):
                return ("Repayment", f"Repayment from {ln['name']}", None) if received \
                    else ("Lent", f"Lent to {ln['name']}", None)
        if received and ws.cp_rows:
            for r in ws.cp_rows:
                if (r.get("direction") == "in" and abs(float(r.get("amount") or 0) - amt) < 0.01
                        and (r.get("date") or "")[:7] == when[:7]):
                    return "Repayment", f"e-Transfer from {ws.cp} (repayment)", None
        if cp_first and cp_first in dn:
            return ("Repayment", f"e-Transfer from {ws.cp} (repayment)", None) if received \
                else ("Lent", f"e-Transfer to {ws.cp} (loan)", None)
        if not received and any(abs(-amt - r) < 0.01 for r in ws.rent):
            return "Rent", "Rent (e-Transfer)", None
        # a sender the user has answered for before: the rule, not the question
        if received:
            for s_ in getattr(ws, "senders", []):
                if sender_key(s_["match"]) and sender_key(s_["match"]) in dn:
                    return s_["type"], SENDER_LABEL[s_["type"]] + (f" — {s_['match'].title()}" if s_["type"] != "Transfer" else ""), None
        if received:
            who = sender_of(desc)
            return "Other", "e-Transfer received", {
                "kind": "transfer", "what": (f"A {money(amt)} e-Transfer received on {short(iso_to_date(when))} from {who.title()} — what is it?"
                                              if who else f"A {money(amt)} e-Transfer received on {short(iso_to_date(when))} carries no sender you have named."),
                "default": "Other income", **({"sender": who} if who else {}),
                "facts": {"kind": "credit", "amount": amt, "date": when, "sender": who or None}}
        return "Transfer", "e-Transfer sent", {
            "kind": "transfer", "what": f"A {money(-amt)} e-Transfer sent on {short(iso_to_date(when))} went to someone you have not named.",
            "default": "Transfer", "facts": {"kind": "sent", "amount": -amt, "date": when, "to": sender_of(desc) or None}}
    # Money to or from a broker is moved, not spent. A broker the statement names is enough, even
    # before its own export is in the register: a first setup from bank statements alone used to
    # file a twice-monthly deposit as a purchase, and then as a subscription (2026-11-15).
    to = next((inst for inst in list(getattr(ws, "brokers", [])) + [i for i in BROKER_WORDS if i not in getattr(ws, "brokers", [])]
               if any(w in dn for w in BROKER_WORDS.get(inst, ()) + (re.sub(r"[^A-Z0-9]", "", inst.upper()),))), None)
    if to:
        return "Transfer", f"Transfer {'to' if amt < 0 else 'from'} {to}", None
    if amt > 0 and ("PAYROLL" in dn or ("PAY" in dn and "DEPOSIT" in dn)):
        return "Payroll", "Payroll deposit", None
    for card in ws.cards:
        cd = digits(card.get("id"))
        if cd and cd in dn and amt < 0:
            return "CC payment", f"{card['name']} payment", None
    if "AUTOPAY" in dn or (("VISA" in dn or "MASTERCARD" in dn) and "PAYMENT" in dn):
        return "CC payment", "Card payment", None
    if "TRANSFER" in dn:
        for other in ws.bank_accts:
            od = digits(other.get("id"))
            if other is not acc and od and od in dn:
                return "Transfer", f"Transfer {'to' if amt < 0 else 'from'} {other['name'].lower()}", None
    if amt < 0 and ("RENT" in dn or any(abs(-amt - r) < 0.01 for r in ws.rent)):
        return "Rent", "Rent", None
    if amt > 0 and GOVERNMENT.search(d):
        return "Government", "From the government", None
    if amt < 0 and CASH.search(d):
        return "Cash", "Cash withdrawal", None
    if amt < 0 and BILL.search(d):
        return "Bill", "Bill — " + payee_of(desc).title(), None
    if OTHER_ACCOUNT.search(d) and not (("INTEREST" in dn or "FEE" in dn)):
        # Money to or from an account the register does not have: the user's own elsewhere,
        # most likely, but only they can say -- a large one could as well be pay or a gift.
        way = "to" if amt < 0 else "from"
        other = other_account(desc, acc)
        if other and other in getattr(ws, "own_elsewhere", ()):
            # an account the user has already said is their own: the rule, not the question
            return "Transfer", f"Transfer {way} your own account …{other[-4:]}", None
        return "Transfer", f"Transfer {way} an account you haven't added", {
            "kind": "transfer",
            "what": f"A {money(abs(amt))} transfer {way} an account you haven't added, on "
                    f"{short(iso_to_date(when))} ({desc.strip()[:60]}).",
            "default": "Transfer", "facts": {"kind": "account", "amount": abs(amt), "date": when, "way": way,
                                             "desc": desc.strip()[:60], "other": other}}
    if amt < 0 and PAYMENT.search(d):
        return "Payment", "Payment — " + payee_of(desc).title(), None
    if "FEE" in dn:
        return "Fee", "", None
    if "INTEREST" in dn:
        return "Interest", "", None
    return "", "", None


# ---------------------------------------------------------------- categorising a purchase
def categorise(ws, merchant, table):
    """(category, how): 'hit' reuses merchants.json, 'brand' reuses the one category every entry
    of the same first word carries, 'starter' is the starter map's suggestion for a chain it
    knows, 'new' is a merchant nobody has decided — Other meanwhile. 'starter' and 'new' are
    both asked."""
    key = merchant_key(merchant)
    if key in table:
        return table[key]["category"], "hit", key
    if len(ws.row_cats.get(key, ())) == 1:
        return next(iter(ws.row_cats[key])), "rows", key
    first = key.split()[0] if key else ""
    kin = {e["category"] for k, e in table.items() if first and k.split()[0] == first}
    if len(kin) == 1:
        return kin.pop(), "brand", key
    cat = starter_category(key)
    if cat:
        return cat, "starter", key
    if categories.bank_charge(key):
        return "Fees", "rules", key      # a bank's own charge says what it is (categories.BANK_CHARGE)
    return NEW_MERCHANT_CATEGORY, "new", key


# ---------------------------------------------------------------- the plan
class Plan:
    def __init__(self):
        self.ledger = collections.defaultdict(list)     # ledger file -> rows to append
        self.spend = []                                 # spending.csv rows to append
        self.bank = {}                                  # register name -> (balance, asof, is_debt)
        self.filed = collections.defaultdict(set)       # doc key -> months
        self.archive = []                               # (src, dst)
        self.stubs = []                                 # what each pay stub filed this run says (plan_paystub)
        self.moves = []                                 # rows moving money between accounts, for seen_accounts
        self.delete = []                                # true duplicates
        self.merchant_seen = collections.Counter()      # key -> count
        self.merchant_dates = {}                        # key -> (first, last)
        self.new_merchants = collections.OrderedDict()  # key -> (category, source)
        self.cat_used = {}                              # key -> the category its rows got
        self.decisions = []
        self.ai_ask = []                                # (merchant, its question, filed as) for AI assist
        self.judged = []
        self.by_hand = []
        self.stopped = []
        self.stopped_t = {}                             # the same, as a key and its values (strings.py)
        # A file kept back in inbox/ while everything else is written (1.4.0, R5): a statement
        # that does not meet its neighbour, overlaps one already filed, or was transcribed and
        # does not add up. (name, the English sentence); held_t the key and values by position.
        self.held = []
        self.held_t = {}
        self.needs = []                                 # the balances the file being read needs (csv_fit)
        self.per = collections.OrderedDict()            # file -> what it adds (read_file)
        self.statements = []                            # statements.csv rows this run files
        self.booked = []                                # (account, document, part, closing day) the last file recorded
        self.gaps = []                                  # the gaps as the books will stand
        self.gaps_closed = []                           # open gap questions a late statement answered
        self.gaps_again = []                            # answered "download it", still missing: asked anew
        self.unknown = []
        self.only = None                                # the look's content hashes, for the app's write
        self.later = []                                 # files that came after the look (only=)
        self.copies = []                                # (name, the file it is a second copy of): not imported
        self.twins = 0                                  # those of them that go to archive/
        self.taken = {}                                 # (account, statement): the file this run records it from
        self.seen = []                                  # the content hashes this run read
        self.untyped = []
        self.credits = []
        self.rewards = []                               # rewards.csv rows: cash back a card paid
        self.interest = []                              # card_interest.csv rows: what a statement charged
        self.files = []                                 # sentences, the way the user knows them
        # The same sentences as a key and its values, by position in judged / files, so the
        # dashboard can say them in either language (2026-11-25); the English stays for the chat
        # and for every older reader.
        self.judged_t = {}
        self.files_t = {}
        self.reach = ""                                 # the newest statement's closing day read
        self.holdings = []                              # (rows, the accounts they replace, asof), a file each
        self.activities = []                            # broker_activities.csv rows, every file's
        self.friend = None
        self.added = []                                 # register keys of broker accounts this import adds
        self.counts = collections.Counter()

    def judge(self, text, t, **v):
        """Something decided without asking: the English sentence, and its key with the values."""
        self.judged_t[len(self.judged)] = dict(t=t, **v)
        self.judged.append(text)

    def stop(self, text, t, **v):
        """Something that stops the whole run: the English sentence for the chat and the log,
        and its key (local-app strings.py) with the values, for the panel in either language."""
        self.stopped_t[len(self.stopped)] = dict(t=t, **v)
        self.stopped.append(text)

    def hold(self, name, text, t, **v):
        """One file kept in inbox/, and why: nothing of it is written, everything else is."""
        if any(n == name for n, _ in self.held):
            return
        self.held_t[len(self.held)] = dict(t=t, file=name, **v)
        self.held.append((name, text))

    def file(self, text, t, **v):
        """A file that came in, the way the user knows it, and its key with the values."""
        self.files_t[len(self.files)] = dict(t=t, **v)
        self.files.append(text)


def keyed(line, t, **v):
    """A changed or noticed line with the key (strings.json) the dashboard says it by, and the
    values that fill it: amounts already formatted, dates and months as ISO for the page to write."""
    line.update(t=t, **v)
    return line


def broker_accounts(root, reg, plan):
    """Every account a broker's file in inbox/ lists that the register does not have, added to
    `reg` as a long-term investment and said (2026-12-14, the maintainer: not asked — a broker
    account is nearly always invested, and set_role.py, the Accounts page's *Change what it is
    for*, changes it afterwards). The first IBKR statement brings its document with it. In
    memory: the register is written with the rest of the import, so a look writes nothing.
    Until then the import stopped on such an account and the panel asked what the money was for.

    One that may be an account typed by hand is asked about (2026-12-27: it was added beside the
    typed one, and the money counted twice). Its files are held until the user says; then the
    typed row is the broker's from here on, or a new one is added (add_account.broker_new)."""
    added, new = [], add_account.broker_new(root, reg)
    for x in new:
        for f in x["held"] if x["ask"] else ():
            typed = " or ".join(f"{naming.account(r)} (key {r['key']})" for r in x["ask"])
            plan.hold(f, f"{f} lists {x['name']} (number {x['id']}), which may be an account typed by hand: {typed}. "
                         f"Ask the user, then add_account.py --same {x['id']}=KEY, or --same {x['id']}=new.",
                      "h_same_account", acct=x["name"])
    for x in new:
        if x["ask"] or not x["now"]:
            continue                          # waits with its files
        x["exports"] = x["now"]
        if x["as_"]:
            row = x["as_"]
            typed_row_read(plan, row, x, add_account.take_over(root, reg, x, row))
            added.append(row["key"])
            continue
        row = add_account.export_row(root, reg, x)
        name = naming.account(row)
        plan.judge(f"{name} ({x['inst']}) is not in the register yet: added as a long-term investment. "
                   f"What it is for can be changed on the Accounts page.", "upd.rec.j_broker_added", acct=name, inst=x["inst"])
        added.append(row["key"])
    # an account matched when only an activities export named it: its first holdings value it
    held = {n for n, _ in plan.held}
    typed = {a["id"]: a for a in reg["accounts"] if a.get("src") == "none" and a.get("kind") in add_account.S.INVEST_KINDS
             and a.get("id") not in (None, "", "—") and not live.is_closed(a)}
    for x in add_account.export_listed(root, reg) if typed else ():
        x["exports"] = [k for f, k in x["seen"].items() if f not in held]
        row = typed.get(x["id"])
        if row and row["key"] not in added and add_account.valued(root, x, row):
            typed_row_read(plan, row, x, True)
            added.append(row["key"])
    return added


def typed_row_read(plan, row, x, valued):
    """What the import says of an account typed by hand that a broker's file turned out to be."""
    name = naming.account(row)
    if valued:
        plan.judge(f"{name} is read from {x['inst']} files from now on; the balance typed by hand is replaced.",
                   "upd.rec.j_broker_same", acct=name, inst=x["inst"])
    else:
        plan.judge(f"{name} is matched to its {x['inst']} files; none of them gives its value yet, so the balance "
                   f"typed by hand stays.", "upd.rec.j_broker_same_na", acct=name, inst=x["inst"])


def classify_inbox(ws, plan):
    """[(path, document)]: every file in inbox/ to be filed, named by what it says (identify.py,
    1.5.0 — never by its name alone). A byte-identical copy of another is deleted, and said
    (plan.copies). What nothing
    names stops the chat's run (plan.unknown), a picture among them: nothing files one (2026-12-18)."""
    named, seen, no_pdf = [], {}, None
    # a broker's file first named against the register this import writes (broker_accounts)
    for r in identify.inbox(ws.root, reg=ws.reg if plan.added else None):
        name, base = r["name"], os.path.basename(r["name"])
        # the app's import takes the files its look read, and only those: one added since was
        # never shown to the user, and is left for the next look (2026-12-16, testing 1.11.2: it
        # was read in the write, and the card said no program could read it)
        if plan.only is not None and r["sha"] not in plan.only:
            plan.later.append(name)
            continue
        plan.seen.append(r["sha"])
        if r["sha"] in seen:
            plan.delete.append(r["path"])
            plan.copies.append((name, seen[r["sha"]]))
            continue
        seen[r["sha"]] = name
        if any(n == name for n, _ in plan.held):
            continue                          # an account in it is still to be said (broker_accounts)
        doc = r["doc"]
        if doc is None and base in plan.hand:
            key = plan.hand[base].get("doc")
            doc = next((d for d in ws.docs if d.get("key") == key), None)
            if doc is None:
                plan.hold(base, f"the transcription names document {key!r}, which is not in the register",
                          "h_hand_doc", doc=str(key))
                continue
        if doc is None:
            if r["code"] == "pypdf":
                no_pdf = no_pdf or r["why"]
            why = r["why"] or "nothing in it names an account"
            # an account typed at setup has no document yet, so its first statement is a file
            # nothing can name: said here, and attached only on the user's word (add_account.py,
            # the monthly panel) — never here (2026-11-29)
            if r["code"] == "new_account" and typed_waiting(ws):
                why += "; it may be the first statement of an account typed by hand — the monthly panel (or add_account.py) attaches it"
            plan.unknown.append((name, why))
            continue
        named.append((r["path"], doc))
    if no_pdf:
        raise ParserUnavailable(no_pdf)
    return named


def typed_waiting(ws):
    """Accounts typed by hand that no document covers yet (`value` stated): what a statement could
    be attached to. A home has no statement, and money lent is derived."""
    covered = {c for d in ws.docs for c in d.get("covers") or []}
    return [a for a in ws.accounts if a.get("value") == "stated" and a.get("key") not in covered
            and a.get("src") in ("banks.json", "none", None) and a.get("kind") != "Property"
            and a.get("role") != "owed" and not a.get("agreed")]


def statement_record(ws, acc, doc, part):
    """The statements.csv row a parsed statement makes, or None for a statement with no period.
    A ledger's balances are the ones it prints, else its first row's balance before its amount
    and its last row's balance; a card's are its previous and new balance, owed positive, as
    printed. An account that keeps no rows (statements.balance_only) has one too, under the tag
    its file is archived by (schema 30).

    A bank's download into a ledger is recorded too, for the rows it adds (csv_fit has dropped
    the ones already in the books): from its first new row to its last, the balance before the
    first and after the last. Its rows carry the ledger's statement tag like a statement's, and
    a statement → download → statement run is continuous only if the download is there to be
    compared (review of #57: left out, the stretch it covered read as a gap, and every download
    warned under D32). A card's download is not: it prints no balance that belongs to a day."""
    if doc.get("parser") in ("csv", "ofx"):
        return download_record(acc, doc, part)
    try:
        frm, to = part["period"]["from"], part["period"]["to"]
        iso_to_date(frm); p_end = iso_to_date(to)
    except (KeyError, TypeError, ValueError):
        return None
    pdoc = ws.doc_for_account(acc["key"]) or doc
    rows = part.get("rows") or []
    if statements.balance_only(acc):
        tag = (doc.get("tags") or [None])[0]
        if not tag:
            return None
    elif pdoc.get("into") == "spending.csv" or acc.get("side") == "liability":
        if not acc.get("spendTag"):
            return None
        return statements.record(acc["key"], f"{acc['spendTag']}/{stamp(p_end)}", frm, to, part.get("opening"), part.get("closing"))
    elif acc.get("ledger") and acc.get("stmtTag"):
        tag = acc["stmtTag"]
    else:
        return None
    opening, closing = part.get("opening"), part.get("closing")
    if opening is None and rows and rows[0].get("balance") is not None:
        opening = round(float(rows[0]["balance"]) - float(rows[0]["amount"]), 2)
    if closing is None and rows and rows[-1].get("balance") is not None:
        closing = rows[-1]["balance"]
    return statements.record(acc["key"], f"{tag}/{stamp(p_end)}", frm, to, opening, closing)


def download_record(acc, doc, part):
    rows = part.get("rows") or []
    tag = (doc.get("tags") or [None])[0] if statements.balance_only(acc) else acc.get("ledger") and acc.get("stmtTag")
    if not rows or acc.get("side") == "liability" or not tag:
        return None
    try:
        to = part["period"]["to"]
        p_end = iso_to_date(to)
    except (KeyError, TypeError, ValueError):
        return None
    # from the first row to the last, not to the last day the download covers: the next statement may
    # begin before that day, and would be refused as covering the same days with no row in both
    frm, to = min(r["date"] for r in rows), max(r["date"] for r in rows)
    closing = rows[-1].get("balance")
    if closing is None:
        closing = part.get("closing")
    if rows[0].get("balance") is not None:
        opening = round(float(rows[0]["balance"]) - float(rows[0]["amount"]), 2)
    elif closing is not None:
        opening = round(float(closing) - sum(float(r["amount"]) for r in rows), 2)
    else:
        opening = None
    return statements.record(acc["key"], f"{tag}/{stamp(p_end)}", frm, to, opening, closing)


def unrecorded(ws, plan, acc):
    """Records for a ledger's statements that are in the books with no statements.csv row — rows
    a migration could not account for, say — worked out from the rows the way the migration does
    (statements.from_ledger). Added before a statement is compared with its neighbours, so a
    neighbour with no row still counts (review of #57: a PDF after an unrecorded download was
    filed with its balance not meeting the ledger's, and nothing said so)."""
    if not (acc.get("ledger") and acc.get("stmtTag")):
        return []
    done = plan.__dict__.setdefault("_healed", set())
    if acc["key"] in done:
        return []
    done.add(acc["key"])
    rows = [r for r in csv_rows(ws.fd(acc["ledger"])) + [dict(zip(LEDGER_COLS, x)) for x in plan.ledger.get(acc["ledger"], [])]
            if (r.get("statement") or "").startswith(acc["stmtTag"] + "/")]
    rows = [r for _, r in sorted(enumerate(rows), key=lambda ir: row_order(ir[1], ir[0]))]
    have = {r["statement"] for r in statements_now(ws, plan) if r["account"] == acc["key"]}
    return [r for r in statements.from_ledger(rows, acc["key"]) if r["statement"] not in have]


def statements_now(ws, plan):
    """statements.csv as it will stand: what is on disk, then what this run files."""
    if not hasattr(plan, "_disk_statements"):
        plan._disk_statements = statements.load(ws.root)
    out = list(plan._disk_statements)
    for r in plan.statements:
        out = statements.upsert(out, r)
    return out


def ledger_overlap(ws, plan, acc, rec):
    """('overlap', span) when a ledger already has rows inside this statement's period that no
    statement on record accounts for — a bank's download filed before, say — else None: those
    rows would be in the books twice."""
    if not acc.get("ledger"):
        return None
    known = {r["statement"] for r in statements_now(ws, plan) if r["account"] == acc["key"]} | {rec["statement"]}
    inside = [r["date"] for r in csv_rows(ws.fd(acc["ledger"]))
              if r.get("statement") not in known and rec["from"] <= r["date"] <= rec["to"]]
    if not inside:
        return None
    return "overlap", {"from": min(inside), "to": max(inside)}


def plan_gaps(ws, plan):
    """The gaps as the books will stand once this run is written (statements.py), each asked
    about at every import until its statement arrives or the user says it cannot be had
    (2026-12-30, the maintainer; until then once, so a card skipped was never asked again). The
    new question takes the place of the one answered "download it". A question whose gap a late
    statement closed, shrank or split is answered by the statement itself, and a gap that
    changed shape is asked about anew."""
    plan.gaps = statements.gaps(statements_now(ws, plan))
    ids = {g["id"] for g in plan.gaps}
    asked = set()
    for d in ws.decisions.get("decisions", []):
        if d.get("kind") != "statement":
            continue
        gid = (d.get("gap") or {}).get("id")
        if d.get("status") == "open":
            asked.add(gid)
            if gid not in ids:
                plan.gaps_closed.append(d)
        elif d.get("answer") == "Unavailable":
            asked.add(gid)
        elif gid in ids:
            plan.gaps_again.append(d)
    for g in plan.gaps:
        if g["id"] in asked:
            continue
        acc = ws.by_key.get(g["account"], {})
        doc = ws.doc_for_account(g["account"])
        name = ws.doc_name(doc) if doc else acc.get("name", g["account"])
        plan.decisions.append({
            "kind": "statement", "default": "Download", "gap": g,
            "what": (f"The {name} statements from {short(iso_to_date(g['from']))} to {short(iso_to_date(g['to']))} "
                     f"({g['from'][:4]}) are missing: {money(abs(g['diff']))} moved with no rows to show for it. "
                     f"Download them, or say they cannot be had."),
            "source": f"{name}, {g['from']} to {g['to']}",
            "facts": {"kind": "statement", "doc": name, "from": g["from"], "to": g["to"], "diff": g["diff"]}})


def held_closed(plan, name, acc, upto, what="statement"):
    """A file that shows a closed account at work after its closing day is not history: it says
    the account is in use after all. The file is held and the user is asked: reopen the account,
    or leave the file out (live.py, FINANCE.md §8a). Nothing is reopened without a word, and
    nothing is dropped without one."""
    plan.hold(name, f"{acc['name']} was closed on {acc['closed']}, and this {what} runs to "
                    f"{str(upto)[:10]}. Reopen the account (close_account.py --reopen), or leave the file out.",
              "h_closed", acct=acc["name"], key=acc["key"], closed_on=acc["closed"], upto=str(upto)[:10])


# ---------------------------------------------------------------- one statement, counted once
# A statement is one account's one period (`<tag>/<closing day>`), and its rows are in the books
# once. Whether they already are is decided here, for a ledger and a card alike, before a row is
# planned, against what is on disk and what this same run has planned. The ledgers had their own
# check and the cards another, which looked at the disk alone: two copies of one card statement
# in a first import were both recorded (2026-12-30, issue 268).
cents = lambda v: round(float(v) * 100)


def statement_amounts(acc, part):
    """The amounts a statement puts in the books, in cents: every row of a ledger; of a card, its
    charges and the rewards it paid. A card's payment is in no book, and a refund is there only
    once it is matched to its purchase."""
    if acc.get("ledger"):
        return sorted(cents(r["amount"]) for r in part["rows"]) if acc.get("stmtTag") else []
    if not acc.get("spendTag"):
        return []
    return sorted(cents(r["amount"]) for r in part["rows"]
                  if float(r["amount"]) < 0 or REWARD.search(r["description"]))


def booked_amounts(ws, plan, acc, end):
    """The same amounts as the books hold them for the statement closing on `end`: on disk, then
    planned in this run."""
    if acc.get("ledger"):
        tag = f"{acc.get('stmtTag')}/{stamp(end)}"
        rows = csv_rows(ws.fd(acc["ledger"])) + [dict(zip(LEDGER_COLS, r)) for r in plan.ledger.get(acc["ledger"], [])]
        return sorted(cents(r["amount"]) for r in rows if r.get("statement") == tag)
    if not acc.get("spendTag"):
        return []
    tagend = f"[{acc['spendTag']}/{stamp(end)}]"
    mine = lambda rows: [r for r in rows if r["note"].rstrip().endswith(tagend)]
    spent = csv_rows(ws.fd("spending.csv")) + [dict(zip(SPEND_COLS, r)) for r in plan.spend]
    paid = csv_rows(ws.fd("rewards.csv")) + [dict(zip(REWARD_COLS, r)) for r in plan.rewards]
    return sorted([-cents(r["amount"]) for r in mine(spent) if float(r["amount"]) > 0] + [cents(r["amount"]) for r in mine(paid)])


def in_books(ws, plan, acc, doc, part, rec, end):
    """'new', 'same' or 'differs': what the books already hold of this statement. One whose rows
    are all gone is new, and is recorded again. Amounts are compared, never names: a parser that
    learns to spell a merchant better has not read another statement. The closing balance is
    compared as well, for an account that keeps no rows and for a card's credits."""
    want, have = statement_amounts(acc, part), booked_amounts(ws, plan, acc, end)
    if doc.get("parser") in ("csv", "ofx"):
        # a download has no period of its own: csv_fit has compared it row by row
        return "same" if have else "new"
    known = next((r for r in statements_now(ws, plan) if rec and (r["account"], r["statement"]) == (rec["account"], rec["statement"])), None)
    if want and not have or not known and not have:
        return "new"
    off = known and None not in (known["closing"], rec["closing"]) and cents(known["closing"]) != cents(rec["closing"])
    return "differs" if want != have or off else "same"


def hold_conflicts(ws, plan, named):
    """Two files in one import that are the same statement and do not say the same: neither is
    recorded until the user takes one out. Two that do say the same are one statement. The
    reason says where they differ, by what the bank's website shows too (2026-12-30: "their
    entries differ" left the user to open both files and compare)."""
    said = collections.defaultdict(lambda: collections.defaultdict(list))
    for path, doc in named:
        if doc.get("parser") in (None, "csv", "ofx", "paystub"):
            continue
        try:
            res = parse_once(path, doc["parser"], doc.get("csv"))
        except Exception:                     # unreadable is said where it is filed, not here
            continue
        for part in (res.get("accounts") or [res]) if res["reconcile"]["ok"] else []:
            acc = ws.account_for(doc, part.get("account"))
            rec = statement_record(ws, acc, doc, part) if acc else None
            if rec:
                what = (rec["closing"], tuple(sorted((r["date"], r["description"], cents(r["amount"])) for r in part["rows"])))
                said[rec["account"], rec["statement"]][what].append((os.path.basename(path), doc, rec["to"]))
    for (key, _), versions in said.items():
        if len(versions) < 2:
            continue
        told = version_lines(ws.by_key[key], versions)
        lines = "; ".join(f"{v['file']} has {v['n']} entries and closes at {v['closing']}" if v["t"] == "h_version"
                          else f"{v['file']} has {v['what']} {v['amount']} on {v['on']}" for v in told)
        first = None
        for name, doc, upto in [f for v in versions.values() for f in v]:
            if first:                 # said once, under the first of them (issue 293)
                plan.hold(name, f"another version of {first}", "h_conflict_more", first=first, versions=told)
                continue
            first = name
            plan.hold(name, f"the {ws.doc_name(doc)} statement to {short(iso_to_date(upto))} came in {len(told)} versions: {lines}. "
                            f"Check them against the bank's website, remove the wrong file, then import again",
                      "h_conflict", doc=ws.doc_name(doc), upto=upto, k=len(told), versions=told)


def version_lines(acc, versions):
    """What tells the versions of one statement apart, one line each (local-app strings.py
    h_version*): how many entries it has and the balance it closes at; or, where those are the
    same, the first entry of it another version does not have. Amounts as the statement prints
    them: what a card charged is positive."""
    show = lambda c: "—" if c is None else f"{'−' if c < 0 else ''}${abs(c) / 100:,.2f}"
    printed = -1 if acc.get("side") == "liability" else 1
    alike = len({(closing, len(rows)) for closing, rows in versions}) == 1
    out = []
    for (closing, rows), files in versions.items():
        names = [n for n, _, _ in files]
        line = {"file": ", ".join(names), "files": names}
        if alike:
            on, what, amount = next(r for _, other in versions if other != rows
                                    for r in sorted((collections.Counter(rows) - collections.Counter(other)).elements()))
            line.update(t="h_version_row", on=on, what=what, amount=show(printed * amount))
        else:
            line.update(t="h_version", n=len(rows), closing=show(None if closing is None else cents(closing)))
        out.append(line)
    return out


def plan_checked(ws, plan, path, doc):
    """plan_statement on a copy of the plan, kept only when the books would then hold exactly the
    rows the statement has. Its rows add up to the totals it prints (each parser reconciles
    them), so the books do too. A file that comes out otherwise is held, and nothing of it stays."""
    trial = copy.deepcopy(plan)
    trial.booked = []
    plan_statement(ws, trial, path, doc)
    for acc, pdoc, part, end in trial.booked:
        want, got = statement_amounts(acc, part), booked_amounts(ws, trial, acc, end)
        if want != got:
            name = os.path.basename(path)
            plan.hold(name, f"the {ws.doc_name(pdoc)} statement to {short(end)} has {len(want)} entries adding up to {sum(want) / 100:,.2f}, "
                            f"and {len(got)} adding up to {sum(got) / 100:,.2f} would be recorded; {name} was not imported",
                      "h_total", doc=ws.doc_name(pdoc), upto=end.isoformat(), n=len(want), total=f"{abs(sum(want)) / 100:,.2f}",
                      m=len(got), got=f"{abs(sum(got)) / 100:,.2f}")
            return
    plan.__dict__.update(trial.__dict__)


def plan_statement(ws, plan, path, doc):
    name = os.path.basename(path)
    res = None
    if doc.get("parser"):
        try:
            res = parse_once(path, doc["parser"], doc.get("csv"))
        except ParserUnavailable:
            raise
        except ParseError as e:
            if name not in plan.hand:
                plan.by_hand.append((name, f"{doc['parser']}: {e}"))
                return
        if res is not None and doc["parser"] in ("csv", "ofx"):
            res = csv_fit(ws, plan, doc, res, name)
            if res is None:
                return
        if res is not None and not res["reconcile"]["ok"] and name not in plan.hand:
            plan.by_hand.append((name, "does not reconcile: " + res["reconcile"]["detail"]))
            return
    if res is None or not res["reconcile"]["ok"]:
        if name not in plan.hand:
            plan.by_hand.append((name, f"no parser reads a {ws.doc_name(doc)} statement; transcribe it and hand the rows back with --hand"))
            return
        res = hand_result(ws, plan, doc, plan.hand[name])
        if res is None:
            return
        plan.judge(f"The {ws.doc_name(doc)} statement to {short(iso_to_date(res['period']['to']))} was read by eye and transcribed; "
                   f"the rows add up to what it prints.", "upd.rec.j_by_eye",
                   doc=ws.doc_name(doc), upto=iso_to_date(res['period']['to']).isoformat())
    parts = res.get("accounts") or [res]
    end = iso_to_date(parts[0]["period"]["to"])
    tag = doc["tags"][0]
    # Does each statement meet the ones beside it (statements.py, FINANCE.md §4a)? One that
    # does not is held with its reason, alone: its account's other statements, every other
    # account and every other file go on (1.4.0, R2 and R5). Decided before any row of it is
    # planned, so a held file leaves nothing behind.
    recs, before, state = {}, set(), {}            # before: the parts statements.csv already has
    keys = {}                                      # each part's (account, statement)
    for part in parts:
        acc = ws.account_for(doc, part.get("account"))
        # A statement that runs past the day its account was closed is held (held_closed). One
        # that ends on or before that day is the account's last statement arriving late, and is
        # read as any other.
        if acc and live.after_close(acc, part["period"]["to"]):
            held_closed(plan, name, acc, part["period"]["to"])
            return
        rec = statement_record(ws, acc, doc, part) if acc else None
        if acc:
            p_end = iso_to_date(part["period"]["to"])
            state[id(part)] = in_books(ws, plan, acc, doc, part, rec, p_end)
            if state[id(part)] == "differs":
                plan.hold(name, f"the {ws.doc_name(doc)} statement to {short(p_end)} is already recorded, and {name} does not match "
                                f"the recorded entries; nothing was changed. Remove {name} to keep what is recorded",
                          "h_differs", doc=ws.doc_name(doc), upto=p_end.isoformat())
                return
        if rec is None:
            continue
        keys[id(part)] = rec["account"], rec["statement"]
        plan.statements.extend(unrecorded(ws, plan, acc))
        books = statements_now(ws, plan)
        if any(r["account"] == rec["account"] and r["statement"] == rec["statement"] for r in books):
            before.add(id(part))
            continue                               # the same statement again: filed as "already", its row kept
        # an account that keeps no rows holds nothing back: nothing could be counted twice
        bad = None if statements.balance_only(acc) else statements.fits(books, rec) or ledger_overlap(ws, plan, acc, rec)
        if bad:
            why, other = bad
            p_end = iso_to_date(rec["to"])
            if why == "mismatch":
                prev = other["to"] < rec["from"]
                a, b = (other, rec) if prev else (rec, other)
                plan.hold(name, f"the {ws.doc_name(doc)} statement to {short(p_end)} does not follow the one "
                                f"{'before' if prev else 'after'} it: {a['closing']:,.2f} on {a['to']}, then {b['opening']:,.2f} "
                                f"on {b['from']} — a misread or a wrong statement; fix it and drop it again",
                          "h_mismatch", doc=ws.doc_name(doc), upto=rec["to"], closed=f"{a['closing']:,.2f}", closed_on=a["to"],
                          opened=f"{b['opening']:,.2f}", opened_on=b["from"])
            else:
                plan.hold(name, f"the {ws.doc_name(doc)} statement to {short(p_end)} covers {rec['from']}..{rec['to']}, part of "
                                f"which is already filed ({other['from']}..{other['to']})",
                          "h_overlap", doc=ws.doc_name(doc), upto=rec["to"], **{"from": rec["from"], "to": rec["to"]},
                          other_from=other["from"], other_to=other["to"])
            return
        recs[id(part)] = rec
    # Another file of this import is the same statement, entry for entry (hold_conflicts, in_books):
    # this one is not imported (2026-12-30, the maintainer: it was listed and counted as a second
    # import). It goes to archive/ with the others, so nothing the user added is lost.
    twin = [plan.taken.get(keys.get(id(part))) for part in parts]
    if all(twin):
        plan.copies.append((name, twin[0]))
        plan.twins += 1
    dst = os.path.join(ws.root, "archive", f"{stamp(end)}_{tag}_{name}")
    redrop = os.path.exists(dst)
    if redrop:
        base, ext = os.path.splitext(dst)
        dst = f"{base} (redrop){ext}"
    plan.archive.append((path, dst))
    if all(twin):
        return
    filed_any = False
    for part in parts:
        acc = ws.account_for(doc, part.get("account"))
        if not acc:
            plan.by_hand.append((name, f"the statement says account …{part.get('account')}, which matches no account at {doc.get('ep')}"))
            continue
        pdoc = ws.doc_for_account(acc["key"]) or doc
        into = pdoc.get("into")
        if doc.get("parser") in ("csv", "ofx"):
            # A download is filed under itself, and each account in it goes where that account's
            # money goes: a card to spending, a ledger to its ledger, a balance-only one to banks.
            pdoc = doc
            into = "spending.csv" if acc.get("side") == "liability" else (acc.get("ledger") or "banks.json")
        p_end = iso_to_date(part["period"]["to"])
        month = p_end.strftime("%Y-%m")
        if into != "banks.json" and state[id(part)] == "same":
            plan.judge(f"The {ws.doc_name(pdoc)} statement to {short(p_end)} was already in the books; nothing was written twice.",
                       "upd.rec.j_already", doc=ws.doc_name(pdoc), upto=p_end.isoformat())
        elif into == "spending.csv":
            plan_card(ws, plan, acc, pdoc, part, p_end)
            charged = (part.get("totals") or {}).get("interest")
            if charged is not None:
                plan.interest.append([p_end.isoformat(), acc["key"], f"{acc.get('spendTag') or tag}/{stamp(p_end)}", f"{charged:.2f}"])
        elif into != "banks.json":
            plan_ledger(ws, plan, acc, pdoc, part, p_end)
        if state[id(part)] == "new" and into != "banks.json" and doc.get("parser") not in ("csv", "ofx"):
            plan.booked.append((acc, pdoc, part, p_end))
        if id(part) in recs:
            plan.statements.append(recs[id(part)])
        closing = part.get("closing")
        if closing is not None:
            plan.bank[acc["name"]] = (round(float(closing), 2), p_end.isoformat(), acc.get("side") == "liability")
        plan.filed[pdoc["key"]].add(month)
        filed_any = True
        plan.reach = max(plan.reach, p_end.isoformat())
        if plan.taken.get(keys.get(id(part))):
            continue                               # another file of this import has it: that file's line
        if id(part) in keys:
            plan.taken[keys[id(part)]] = name
        # a statement imported before is counted apart, so the look does not say it adds one
        # (2026-12-19: two dropped again were "2 statements" to add); one whose rows are gone from
        # the books comes back (in_books)
        again = redrop or id(part) in before or state[id(part)] == "same"
        plan.counts["statements_again" if again else "statements"] += 1
        plan.file(f"{ws.doc_name(pdoc)} statement to {short(p_end)}" + (" (again)" if again else ""),
                  "upd.rec.f_statement_again" if again else "upd.rec.f_statement", doc=ws.doc_name(pdoc), upto=p_end.isoformat())
    if not filed_any:
        plan.archive.pop()


def interest_backfill(ws, plan):
    """What each card statement already in archive/ charged, for the statements card_interest.csv
    does not have yet: the first run after 1.0.1 fills the past, every later one finds nothing to
    do. Read by the same parsers, so a statement that does not reconcile adds nothing."""
    have = {r["statement"] for r in csv_rows(ws.fd("card_interest.csv"))} if os.path.exists(ws.fd("card_interest.csv")) else set()
    have |= {r[2] for r in plan.interest}
    arch = os.path.join(ws.root, "archive")
    out = []
    if not os.path.isdir(arch):
        return out
    for doc in ws.docs:
        if doc.get("parser") not in CARD_PDF_PARSERS:
            continue
        for tag in doc.get("tags") or []:
            for f in sorted(os.listdir(arch)):
                if not (f.lower().endswith(".pdf") and re.match(r"\d{8}_" + re.escape(tag) + "_", f)):
                    continue
                try:
                    res = parse_file(os.path.join(arch, f), doc["parser"])
                except Exception:              # unreadable, not reconciled, or no PDF reader: nothing to add
                    continue
                if not res["reconcile"]["ok"] or (res.get("totals") or {}).get("interest") is None:
                    continue
                # A card reissued under a new number: its old statements carry the old one. The file
                # was filed under this document already, so a document for one card is that card.
                acc = ws.account_for(doc, res.get("account"))
                if not acc and len(doc.get("covers") or []) == 1:
                    acc = next((x for x in ws.reg["accounts"] if x["key"] == doc["covers"][0]), None)
                if not acc:
                    continue
                end = iso_to_date(res["period"]["to"])
                st = f"{acc.get('spendTag') or tag}/{stamp(end)}"
                if st not in have:
                    have.add(st)
                    out.append([end.isoformat(), acc["key"], st, f"{res['totals']['interest']:.2f}"])
    return out


def csv_fit(ws, plan, doc, res, name):
    """A bank's download covers the last 30 or 90 days, so it overlaps what is already in the
    books; and it prints no totals. Rows already filed are dropped (a ledger: up to the row the
    ledger ends on; a card: a purchase already in spending.csv). A file with no running balance is
    checked against the balance the user reads off the banking app (--balance): the last balance
    known plus every new row has to land on it. Nothing is guessed: without it, or with one the
    rows do not land on, the file is held, alone (2026-12-30; until then the whole run stopped).
    One download can carry several accounts (RBC's does); each is fitted on its own."""
    parts = res.get("accounts") or [res]
    fitted, plan.needs, said = [], [], len(plan.judged)
    for part in parts:
        acc = ws.account_for(doc, part.get("account"))
        if not acc:
            plan.by_hand.append((name, f"the {ws.doc_name(doc)} download has rows for …{part.get('account') or '?'}, "
                                       f"which matches no account in the register; say which"))
            return None
        # A download that runs past its account's closing day is held here, before anything is
        # asked of it: fitting a card's download stops the run for the balance the banking app
        # shows, and a closed account was asked for one first (2026-12-07).
        last = max((str(r.get("date") or "") for r in part.get("rows") or []), default="")
        if live.after_close(acc, last):
            held_closed(plan, name, acc, last, "download")
            return None
        fitted.append(csv_fit_part(ws, plan, doc, acc, part))
    off = [(a, p_["reconcile"]["detail"]) for a, p_ in zip((ws.account_for(doc, x.get("account")) for x in parts), fitted)
           if p_ is not None and "said" in p_["reconcile"] and not p_["reconcile"]["ok"]]
    if plan.needs or off:                         # every balance still needed is asked at once
        asks = plan.needs + [a for a, _ in off]
        # what was decided about its rows was decided about a file that stays
        for i in range(said, len(plan.judged)):
            plan.judged_t.pop(i, None)
        del plan.judged[said:]
        keys = [{"key": a["key"], "acct": naming.account(a)} for a in asks]
        flags = " ".join(f'--balance "{a["key"]}=<amount>"' for a in asks)
        who = ", ".join(a["name"] for a in asks)
        if plan.needs:
            plan.hold(name, f"the {ws.doc_name(doc)} file has no running balance for {who}. Read the balance your banking app "
                            f"shows and run again with {flags}", "h_needs_balance", asks=keys, accts=[k["acct"] for k in keys])
        else:
            plan.hold(name, f"the balance given for {who} does not match the {ws.doc_name(doc)} file: "
                            + "; ".join(d for _, d in off) + f". Check it and run again with {flags}",
                      "h_balance_off", asks=keys, accts=[k["acct"] for k in keys])
        return None
    if not res.get("accounts"):
        return fitted[0]
    return dict(res, accounts=fitted,
                reconcile={"rule": "each account on its own", "ok": all(p_["reconcile"]["ok"] for p_ in fitted),
                           "detail": "; ".join(f"…{p_['account']}: {p_['reconcile']['detail']}" for p_ in fitted)})


def csv_fit_part(ws, plan, doc, acc, res):
    rows = res["rows"]
    if acc.get("spendTag") and (acc.get("side") == "liability" or doc.get("into") == "spending.csv"):
        tag = f"[{acc.get('spendTag')}/"
        # what the books hold and what an earlier download in this import adds; each row answers
        # for one, so two alike purchases with one of them recorded leave the other to record
        seen = collections.Counter(
            (r["date"], cents(r["amount"]), r["note"].rsplit(" [", 1)[0].strip())
            for r in csv_rows(ws.fd("spending.csv")) + [dict(zip(SPEND_COLS, x)) for x in plan.spend] if tag in r.get("note", ""))
        # cash back is in rewards.csv, money in where a purchase is money out
        seen.update((r["date"], -cents(r["amount"]), r["note"].rsplit(" [", 1)[0].strip())
                    for r in csv_rows(ws.fd("rewards.csv")) + [dict(zip(REWARD_COLS, x)) for x in plan.rewards] if tag in r.get("note", ""))
        keep = []
        for r in rows:
            k = (r["date"], -cents(r["amount"]), r["description"].strip())
            if seen[k] > 0:
                seen[k] -= 1
            else:
                keep.append(r)
    elif not acc.get("ledger"):
        # A balance-only account keeps no rows: what it holds as of its date already counts every
        # row up to then, so only what came after can move it.
        keep = [r for r in rows if r["date"] > (acc.get("asof") or "")]
    else:
        existing = csv_rows(ws.fd(acc["ledger"])) + [dict(zip(LEDGER_COLS, x)) for x in plan.ledger.get(acc["ledger"], [])]
        keep = rows
        if existing:
            last = ledger_last(existing)
            same = lambda r: (r["date"] == last["date"] and abs(r["amount"] - float(last["amount"])) < 0.005
                              and (r.get("balance") is None or abs(r["balance"] - float(last["balance"])) < 0.005))
            hit = max((i for i, r in enumerate(rows) if same(r)), default=None)
            if hit is not None:
                keep = rows[hit + 1:]
            else:
                on_last = {(x["date"], f"{float(x['amount']):.2f}") for x in existing if x["date"] == last["date"]}
                keep = [r for r in rows if r["date"] > last["date"]
                        or (r["date"] == last["date"] and (r["date"], f"{r['amount']:.2f}") not in on_last)]
    dropped = len(rows) - len(keep)
    if dropped:
        plan.judge(f"The {acc['name']} rows of the {ws.doc_name(doc)} file repeated {dropped} already in the books; "
                   f"they were left out.", "upd.rec.j_repeated", acct=acc['name'], doc=ws.doc_name(doc), n=dropped)
    res = dict(res, rows=keep)
    if keep:
        # an OFX says the days it covers, whether or not something happened on the last of them; an
        # account closed since then has no day after that
        end = res["period"]["to"] if res["reconcile"].get("bank_balance") else keep[-1]["date"]
        res["period"] = {"from": keep[0]["date"], "to": max(keep[-1]["date"], min(end, live.closed_on(acc) or end))}
    since = acc.get("asof") or ""
    moving = [r for r in keep if r["date"] > since]
    if res["reconcile"].get("bank_balance") and not acc.get("ledger"):
        # OFX: the bank says what the account holds now. What the books held as of their date,
        # plus every row since, has to be that, or a row is missing (a ledger is held to it by the
        # opening balance instead, in plan_ledger).
        before = float(acc.get("balance") or 0.0)
        expect = round(before + sum(r["amount"] for r in moving), 2)
        ok = abs(expect - res["closing"]) < 0.01
        res["reconcile"] = dict(res["reconcile"], ok=ok,
                                detail=f"{before:,.2f} as of {since} and {len(moving)} row(s) since make {expect:,.2f}; "
                                       f"the bank says {res['closing']:,.2f}" + ("" if ok else " — a row is missing or counted twice"))
    if res["reconcile"].get("bank_balance") and acc.get("side") == "liability":
        res["closing"] = -res["closing"]       # a card's balance as a statement prints it: owed is positive
    if res["reconcile"].get("needs_balance") and not moving:
        # nothing after the balance on hand: it stands, and there is nothing to ask
        res["closing"] = None
        res["reconcile"] = {"rule": "nothing new since the balance on hand", "ok": True,
                            "detail": f"no row after {since}; the balance stays as it was"}
    elif res["reconcile"].get("needs_balance"):
        said = plan.stated.get(acc["key"], plan.stated.get(doc["key"]))
        if said is None:
            plan.needs.append(acc)
            return None
        liability = acc.get("side") == "liability"
        if acc.get("ledger") and not liability and acc.get("balance") is None and not ledger_has_rows(ws, plan, acc):
            # The account's first download, and no balance was ever known for it: there is
            # nothing to check its rows against. The balance the app shows is where they end,
            # so where they start follows, and the books begin there (2026-12-14, a broker's cash
            # account whose download starts months after the account opened).
            res["opening"] = round(said - sum(r["amount"] for r in keep), 2)
            res["closing"] = said
            res["reconcile"] = {"rule": "a first download starts the books at the balance the app shows", "ok": True,
                                "detail": f"{len(keep)} row(s) end at {said:,.2f}, the balance the app shows, so they start "
                                          f"at {res['opening']:,.2f}"}
            plan.judge(f"{acc['name']} had no balance in the books before this download; its rows start at "
                       f"{res['opening']:,.2f}, worked back from the {said:,.2f} the app shows.",
                       "upd.rec.j_first_download", acct=acc["name"], opening=f"{res['opening']:,.2f}", said=f"{said:,.2f}")
            return res
        before = float(acc.get("balance") or 0.0)
        # The balance known is as of its date: only rows after it move it (a card's purchases
        # before that day are new to spending.csv but already in what the statement said was owed).
        # A card's balance is said the way the app shows it: owed is positive, in credit negative;
        # the register keeps it the other way round.
        expect = round(before + sum(r["amount"] for r in moving), 2)
        target = -said if liability else said
        ok = abs(expect - target) < 0.01
        res["closing"] = said
        res["reconcile"] = {"rule": "the last balance plus every new row lands on the balance the app shows", "ok": ok, "said": said,
                            "detail": f"{before:,.2f} and {len(keep)} new row(s) make {expect:,.2f}; the app shows {target:,.2f}"
                                      + ("" if ok else " — a row is missing or one is counted twice")}
    return res


def hand_result(ws, plan, doc, h):
    """A statement the model transcribed, held to the same reconciliation a parser is: the
    balance chain has to run from the printed opening to the printed closing, and the debits and
    credits have to add up to whatever totals the statement prints. What does not add up is not
    written — it is a transcription error, and the model is told which."""
    try:
        rows = [{"date": r["date"], "description": str(r["description"]).strip(),
                 "amount": round(float(r["amount"]), 2),
                 "balance": (round(float(r["balance"]), 2) if r.get("balance") is not None else None)}
                for r in h["rows"]]
        period = {"from": h["period"]["from"], "to": h["period"]["to"]}
        iso_to_date(period["from"]); iso_to_date(period["to"])
        for r in rows:
            iso_to_date(r["date"])
    except (KeyError, TypeError, ValueError) as e:
        plan.hold(os.path.basename(str(h.get('file'))), f"the transcription is not in the shape update.py reads ({e})",
                  "h_hand_shape", why=str(e))
        return None
    opening = h.get("opening"); closing = h.get("closing")
    totals = h.get("totals") or {}
    problems = []
    bad_dates = [r["date"] for r in rows if not (period["from"] <= r["date"] <= period["to"])]
    if bad_dates:
        problems.append(f"{len(bad_dates)} row(s) dated outside {period['from']}..{period['to']}")
    if doc.get("into") not in ("spending.csv",) and opening is not None:
        bal = round(float(opening), 2)
        for r in rows:
            if r["balance"] is None:
                r["balance"] = round(bal + r["amount"], 2)
            elif abs(r["balance"] - (bal + r["amount"])) > 0.005:
                problems.append(f"{r['date']} {r['description'][:30]!r}: balance {r['balance']:,.2f} is not {bal:,.2f} {r['amount']:+,.2f}")
                break
            bal = r["balance"]
        if closing is not None and abs(bal - float(closing)) > 0.005 and not problems:
            problems.append(f"the rows end at {bal:,.2f} but the statement closes at {float(closing):,.2f}")
    debits = round(-sum(r["amount"] for r in rows if r["amount"] < 0), 2)
    credits = round(sum(r["amount"] for r in rows if r["amount"] > 0), 2)
    for k, v in ((("deducted", "purchases", "withdrawals"), debits), (("added", "credits", "deposits"), credits)):
        printed = next((totals[x] for x in k if totals.get(x) is not None), None)
        if printed is not None and abs(abs(float(printed)) - v) > 0.005:
            problems.append(f"the rows' {k[0]} come to {v:,.2f} but the statement prints {abs(float(printed)):,.2f}")
    ok = not problems
    detail = "; ".join(problems) if problems else f"{len(rows)} rows transcribed; chain and totals agree"
    if not ok:
        plan.hold(os.path.basename(str(h.get('file'))), f"{ws.doc_name(doc)}: the transcription does not add up — {detail}",
                  "h_hand_sum", doc=ws.doc_name(doc), why=detail)
        return None
    return {"parser": "hand", "file": h.get("file"), "account": str(h.get("account") or "")[-4:] or None,
            "period": period, "opening": opening, "closing": closing, "rows": rows, "totals": totals,
            "reconcile": {"rule": "transcribed by eye; chain and printed totals must agree", "ok": True, "detail": detail}}


def ledger_has_rows(ws, plan, acc):
    """Whether the account's ledger holds a row yet, on disk or planned in this run."""
    led = acc.get("ledger")
    return bool(led and (plan.ledger.get(led) or (os.path.exists(ws.fd(led)) and csv_rows(ws.fd(led)))))


def plan_ledger(ws, plan, acc, doc, part, end):
    ledger = acc.get("ledger")
    if not ledger:
        return 0
    # the ledger as it will stand: what is on disk, then what an earlier statement in this batch adds
    existing = csv_rows(ws.fd(ledger)) + [dict(zip(LEDGER_COLS, r)) for r in plan.ledger.get(ledger, [])]
    tag = f"{acc['stmtTag']}/{stamp(end)}"
    rows = part["rows"]
    if not rows:
        return 0
    # Whether this statement meets its neighbours was settled before (plan_statement, through
    # statements.py): a statement that does not is held, one after a gap is filed, and one that
    # arrives late goes in by its date (write_plan puts the ledger back in order). A row without a
    # balance of its own runs on from the statement's printed opening, else from what the
    # statement before it closed at.
    if part.get("opening") is not None:
        bal = float(part["opening"])
    else:
        rec = statement_record(ws, acc, doc, part)
        prev = statements.place(statements_now(ws, plan), rec)[0] if rec else None
        bal = prev["closing"] if prev and prev.get("closing") is not None else (
            float(ledger_last(existing)["balance"]) if existing else 0.0)
    table = {e["match"]: e for e in ws.merchants.get("merchants", [])}
    src = f"{ws.doc_name(doc)} statement to {short(end)}"
    for r in rows:
        amt = round(float(r["amount"]), 2)
        bal = round(float(r["balance"]), 2) if r.get("balance") is not None else round(bal + amt, 2)
        t, label, ask = type_row(ws, acc, r["description"], amt, r["date"], part.get("holder"))
        if not t and not ask and amt < 0 and doc.get("parser") in ("ofx", "csv"):
            # A bank's download names a purchase by its payee alone ("CORNER BAKERY", where its PDF
            # says "Debit Card Purchase, ..."): money out nothing else here names — not a transfer,
            # a bill, rent or cash, which type_row has looked for — is a purchase from that payee,
            # filed as a card's is: a new merchant asked on its card, a known one filed by its
            # category. It was left untyped, out of spending, and in the app nothing asked
            # (2026-12-16, testing 1.11.3: an OFX for an account whose statements were PDFs).
            t, label = "Debit purchase", "Debit purchase — " + merchant_key(merchant_of_debit(r["description"])).title()
        if ask:
            # the account by its key, beside the words: a name can come to be shared (2026-12-16,
            # testing 1.11.2: an old "Chequing statement" named the Wealthsimple Chequing once
            # it was attached)
            ask.update(source=f"{src}, {short(iso_to_date(r['date']))}", account=acc.get("key"))
            if ask.get("kind") == "transfer" and amt < 0 and acc.get("spendTag"):
                # where the answer lands if the user says it was spent (money to family, say)
                ask["row"] = {"date": r["date"], "amount": -amt, "cur": acc.get("cur", "CAD"),
                              "note": f"{r['description'].strip()} (chequing) [{acc['spendTag']}/{stamp(end)}]",
                              "ledger": ledger, "statement": tag}
            if ask.get("kind") == "transfer" and amt > 0:
                # where the answer lands: the ledger row's type (pay, other income, a transfer)
                ask["credit"] = {"ledger": ledger, "statement": tag, "date": r["date"],
                                 "amount": amt, "description": r["description"].strip()}
                # The same amount from no named sender in earlier months is most likely pay: an
                # employer paying by e-Transfer (2026-10-28: pay stopped in May, and
                # every month since a same-size e-Transfer waited as Other income).
                months = {x["date"][:7] for x in existing if x.get("type") in ("Other", "Payroll")
                          and re.search(r"INTERAC|E-TRANSFER", (x.get("description") or "").upper())
                          and abs(float(x["amount"]) - amt) < 0.01} - {r["date"][:7]}
                if len(months) >= 2:
                    ask["suggest"] = "Payroll"
                    ask["what"] += f" The same amount came in {len(months)} earlier months, so it may be pay."
            plan.decisions.append(ask)
        if not t:
            plan.untyped.append((ledger, r["date"], r["description"], amt))
        plan.ledger[ledger].append([r["date"], r["description"], f"{amt:.2f}", f"{bal:.2f}", tag, t, label])
        plan.moves.append({"description": r["description"], "amount": amt})
        # a fee given back is a refund of the fee: a negative Fees row (FINANCE.md §3c)
        if t in SPENT and (amt < 0 or t == "Fee") and acc.get("spendTag"):
            merchant, cat = spent_of(ws, plan, table, t, r["description"], r["date"], src)
            plan.spend.append([r["date"], f"{-amt:.2f}", acc.get("cur", "CAD"), cat,
                               f"{merchant} ({'debit' if t == 'Debit purchase' else 'chequing'}) "
                               f"[{acc['spendTag']}/{stamp(end)}]"])
    plan.counts["ledger rows"] += len(rows)
    return len(rows)


def spent_of(ws, plan, table, t, desc, when, src):
    """(merchant, category) of a chequing row that is spending. A till purchase and a payment to
    a payee are merchants like any card's; rent, cash and a bank's own charge are what they are."""
    if t == "Debit purchase":
        merchant = merchant_of_debit(desc)
    elif t in ("Bill", "Payment"):
        merchant = payee_of(desc)
    else:
        # decided by its type, and kept in merchants.json like any merchant, so D6 finds it
        merchant = payee_of(desc)
        key = merchant_key(merchant)
        cat = table[key]["category"] if key in table else SPENT[t]
        note_merchant(plan, key, cat, "type", when, src, ws.root)
        return merchant, cat
    cat, how, key = categorise(ws, merchant, table)
    if how == "new" and t == "Bill":
        # the payee says what it is: a tax is the home's, the rest is a bill. Still asked.
        cat = "Housing" if re.search(r"TAX", merchant, re.I) else SPENT[t]
    note_merchant(plan, key, cat, how, when, src, ws.root)
    return merchant, cat


def plan_card(ws, plan, acc, doc, part, end):
    existing = csv_rows(ws.fd("spending.csv"))
    tagend = f"[{acc['spendTag']}/{stamp(end)}]"
    table = {e["match"]: e for e in ws.merchants.get("merchants", [])}
    src = f"{ws.doc_name(doc)} statement to {short(end)}"
    n = 0
    for r in part["rows"]:
        amt = round(float(r["amount"]), 2)
        desc = r["description"].strip()
        if amt >= 0:
            if REWARD.search(desc):
                # cash back is income the card paid, not a refund and not a stranger's credit
                plan.rewards.append([r["date"], f"{amt:.2f}", acc.get("cur", "CAD"), f"{desc} {tagend}"])
                plan.judge(f"Filed the {money(amt)} {desc[:40]!r} ({src}, {short(iso_to_date(r['date']))}) as a reward: income, not pay.",
                           "upd.rec.j_reward", amount=money(amt), desc=desc[:40], doc=ws.doc_name(doc), upto=end.isoformat(),
                           on=r['date'])
                continue
            if re.search(r"PAYMENT|THANK YOU|AUTOPAY|TRSF FROM|TRANSFER FROM", desc, re.I):   # a card payment, not a refund
                plan.moves.append({"description": desc, "amount": amt})
                continue
            if not plan_refund(plan, existing, acc, desc, amt, r["date"], src, tagend,
                               srcv=dict(doc=ws.doc_name(doc), upto=end.isoformat())):
                plan.credits.append((src, r["date"], desc, amt))
            continue
        cat, how, key = categorise(ws, desc, table)
        note_merchant(plan, key, cat, how, r["date"], src, ws.root)
        plan.spend.append([r["date"], f"{-amt:.2f}", acc.get("cur", "CAD"), cat, f"{desc} {tagend}"])
        n += 1
    plan.counts["purchases"] += n
    return n


def plan_refund(plan, existing, acc, desc, amt, when, src, tagend, srcv=None):
    """A credit on a card that gives back a purchase is a negative spending row in that
    purchase's category, so every total on the page is net of it (FINANCE.md §3c). It has to
    point at something: an earlier purchase at the same merchant on the same card — or, for a fee
    or interest credit, a charge the card made — with at least this much not yet refunded. What
    points at nothing (cash back, a stranger's refund) stays a credit for a person to read."""
    card = acc["spendTag"]
    rows = existing + [dict(zip(("date", "amount", "currency", "category", "note"), x)) for x in plan.spend]
    pool = refund_pool(rows, card, f"{desc} {tagend}", when)
    bought = [x for x in pool if float(x["amount"]) > 0]
    if not bought or sum(float(x["amount"]) for x in pool) < amt - 0.005:
        return False
    last = max(bought, key=lambda x: x["date"])
    plan.spend.append([when, f"{-amt:.2f}", acc.get("cur", "CAD"), last["category"], f"{desc} {tagend}"])
    plan.counts["refunds"] += 1
    plan.judge(f"Took the {amt:,.2f} {merchant_key(desc).title()} refund ({src}, {short(iso_to_date(when))}) "
               f"off {last['category']}, where its purchase of {short(iso_to_date(last['date']))} was.", "upd.rec.j_refund",
               amount=f"${amt:,.2f}", merchant=merchant_key(desc).title(), on=when, cat=last['category'],
               **(srcv or {"doc": src, "upto": ""}),
               bought=last['date'])
    return True


def note_merchant(plan, key, cat, how, when, src, root=None):
    plan.merchant_seen[key] += 1
    plan.cat_used[key] = cat
    f, l = plan.merchant_dates.get(key, (when, when))
    plan.merchant_dates[key] = (min(f, when), max(l, when))
    if how == "starter" and key not in plan.new_merchants:
        # a chain the starter map knows is filed, said once, and not asked: a first setup that
        # ended with 27 questions had 13 of these in it, each already answered (2026-11-12, user
        # 001). The user changes one from the merchant list, like any other.
        plan.new_merchants[key] = (cat, src)
        plan.judge(f"Filed {key} as {cat}, a common chain.", "upd.rec.j_chain", merchant=key, cat=cat)
    elif how == "new" and key not in plan.new_merchants:
        plan.new_merchants[key] = (cat, src)
        item = {"kind": "merchant", "match": key, "what": f"{key}, seen for the first time.",
                "default": cat, "source": f"{src}, {short(iso_to_date(when))}",
                "facts": {"kind": "merchant", "merchant": key, "starter": None, "date": when}}
        # AI assist, only where every map missed: kept here and asked once for the whole import,
        # just before it is written (ask_ai) — never while only looking.
        plan.ai_ask.append((key, item, cat))
        plan.decisions.append(item)
    elif how == "brand" and key not in plan.new_merchants:
        plan.new_merchants[key] = (cat, src)
        plan.judge(f"Filed {key} as {cat}, like the other {key.split()[0]} charges.", "upd.rec.j_brand",
                   merchant=key, cat=cat, brand=key.split()[0])
    elif how == "rows" and key not in plan.new_merchants:
        plan.new_merchants[key] = (cat, src)
        plan.judge(f"Filed {key} as {cat}, as its earlier charges were.", "upd.rec.j_rows", merchant=key, cat=cat)


def ask_ai(root, plan, say):
    """AI assist, when the user turned it on: every merchant this import asks about, in one
    request (ai.suggest_many). Its answer is the question's suggestion, never the category — Other
    stays until the user says. Returns what happened, for the panel; None when it is off."""
    if not plan.ai_ask or not ai.enabled(root):
        return None
    found, info = ai.suggest_many(root, [k for k, _item, _cat in plan.ai_ask])
    n = 0
    for key, item, cat in plan.ai_ask:
        sug = found.get(key)
        if sug and sug != cat:
            item["suggest"], item["suggestBy"] = sug, "model"
            item["what"] += f" AI assist suggests {sug}."
            say(f"  ? {key}: AI assist suggests {sug}")
            n += 1
    if info.get("error"):
        # why, and what the user can do about it (a refused key, no credit, no connection)
        say(f"  AI assist: {ai.why_text(info['error'], info['label'])} The merchants are asked without a suggestion.")
    else:
        say(f"  AI assist: {info['sent']} merchant(s) sent to {info['label']} in {info['requests']} request(s); {n} suggestion(s).")
        if info.get("cut"):
            say(f"  AI assist: {ai.why_text('cut', info['label'])}")
    if info.get("left"):
        say(f"  AI assist: {info['left']} more merchant(s) were not sent (at most {ai.MAX_PER_IMPORT} an import).")
    info["withSuggestion"] = n
    return info


def plan_paystub(ws, plan, path, doc):
    """A pay stub (schema 25): filed in archive/ under its pay date, like a statement, and no
    row written — what it says is the plan's, kept on the income flow (pay.py). One that does not
    add up is not filed: it stays for the user to take out, and they type the figures instead."""
    name = os.path.basename(path)
    try:
        res = parse_once(path, "paystub")
    except ParserUnavailable:
        raise
    except ParseError as e:
        plan.by_hand.append((name, f"paystub: {e}"))
        return
    paid = res["stub"]["date"]
    dst = os.path.join(ws.root, "archive", f"{paid.replace('-', '')}_{doc['tags'][0]}_{name}")
    if os.path.exists(dst):
        base, ext = os.path.splitext(dst)
        dst = f"{base} (redrop){ext}"
    plan.archive.append((path, dst))
    plan.filed[doc["key"]].add(paid[:7])
    plan.stubs.append(dict(res["stub"], **{"from": os.path.basename(dst)}))
    plan.file(f"Pay stub of {short(iso_to_date(paid))}", "upd.rec.f_paystub", on=paid)
    # kept where a payer's pay is; with nowhere to keep them the record says the parts are not
    # used, instead of filing the stub as if they were (issue 129)
    flow, net = income_flow(ws.funds), f"${res['stub']['net']:,.2f}"
    if not flow:
        plan.judge(f"The pay stub of {short(iso_to_date(paid))} is filed, and its gross pay and deductions are not used: "
                   f"your take-home pay is one figure a month, not each payer's deposit.", "upd.rec.j_stub_one_figure", on=paid)
    elif not any(pay.stub_is(e, res["stub"]) for e in flow["pay"]):
        plan.judge(f"The pay stub of {short(iso_to_date(paid))} is filed, and its gross pay and deductions are not used: "
                   f"its net pay, {net}, is not the deposit of any payer in your plan.", "upd.rec.j_stub_no_payer", on=paid, net=net)


def income_flow(funds):
    """The income flow that carries each payer's pay (schema 25), or None."""
    return next((f for f in (funds.get("plan") or {}).get("flows") or [] if f.get("kind") == "income" and f.get("pay")), None)


PAY_SAID = {
    "changed": lambda q: (f"Pay from {q['payer']} went from {money(q['old'])} to {money(q['new'])} in the last two deposits. "
                          f"Has it changed? Put in a new pay stub, type the new figures, or say it was only this once."),
    "new": lambda q: (f"{q['payer']} paid {money(q['new'])} more than once, and is not in your plan. Is it another pay? "
                      f"Put in a pay stub, type the figures, say it was only this once, or that it is not pay."),
    "stopped": lambda q: f"No pay from {q['payer']} since {short(iso_to_date(q['last']))}. Has it stopped?",
}


def plan_pay(ws, plan):
    """The month's pay held to the plan's (pay.drift): a question for a payer whose pay changed,
    one the plan does not have, or one that stopped — each once. Only a plan that carries each
    payer's pay is held to anything: take-home typed as one figure says nothing per payer."""
    flow = income_flow(ws.funds)
    if not flow:
        return
    rows, fresh = [], []
    for a in ws.accounts:
        if a.get("side") != "asset" or not a.get("ledger") or live.is_closed(a):
            continue
        rows += [{"date": r["date"], "amount": float(r["amount"]), "description": r["description"]}
                 for r in csv_rows(ws.fd(a["ledger"])) if r.get("amount")]
        new = [{"date": r[0], "amount": float(r[2]), "description": r[1]} for r in plan.ledger.get(a["ledger"], [])]
        rows += new
        fresh += new
    asked = set()
    for d in ws.decisions.get("decisions", []):
        f = d.get("facts") or {}
        if d.get("kind") != "pay" or not f.get("key"):
            continue
        asked.add(f["key"])
        k = pay.key_of(f.get("payer"))
        if d.get("status") == "open":
            asked.add(f"{f['ask']}|{k}")
        if d.get("answer") == "NotPay":
            asked.add(f"new|{k}")
    for q in pay.drift(flow["pay"], rows, fresh, asked):
        plan.decisions.append({"kind": "pay", "default": pay.DEFAULT[q["ask"]], "what": PAY_SAID[q["ask"]](q),
                               "facts": dict(q, kind="pay")})


def plan_export(ws, plan, path, doc):
    name = os.path.basename(path)
    into = doc.get("into")
    kind = identify.export_of(doc)
    m = re.search(r"(\d{4}-\d{2}-\d{2})", name)
    asof = m.group(1) if m else datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()
    got = None
    if kind:
        try:
            got = broker.read(path, kind, rate=currency.load(ws.root).rate)
        except ParseError as e:
            plan.by_hand.append((name, f"{kind}: {e}"))
            return
        asof = got["asof"] or asof                 # a statement prints its own last day
    dst = os.path.join(ws.root, "archive", f"{asof.replace('-', '')}_{doc['tags'][0]}_{name}")
    if os.path.exists(dst):
        base, ext = os.path.splitext(dst)
        dst = f"{base} (redrop){ext}"
    if got:
        # Every account the file lists was added before the files were read (broker_accounts):
        # one still unknown here is one export_unknown did not see, and is never counted unsaid.
        known = {a.get("id") for a in ws.accounts} | {x["id"] for x in ws.reg.get("notOwned", [])}
        seen = collections.OrderedDict()
        for r in (got["holdings"] or []) + (got["activities"] or []):
            n = r.get("Account Number") or r.get("account_id")
            if n and n not in known:
                seen.setdefault(n, r.get("Account Name") or r.get("account_type") or "")
        for n in got["accounts"]:
            if n not in known:
                seen.setdefault(n, "")
        if seen:
            plan.stop(f"{name} carries {len(seen)} account(s) the register does not know: "
                      + ", ".join(f"{n} ({what})" if what else n for n, what in seen.items())
                      + ", and the import could not add them",
                      "s_export_accounts", file=name, n=len(seen), ids=", ".join(seen))
            return
        # A file dated after an account was closed that still shows it at work — a position
        # with a value, an activity after the closing day — is held like a statement that runs
        # past that day. Until 2026-12-07 such positions were left out of every total without a
        # word, and the activities were filed.
        shut = {a["id"]: a for a in ws.accounts if live.is_closed(a) and a.get("id")}
        late = {}
        for r in ((got["holdings"] or []) + (got["activities"] or [])) if shut else []:
            acc = shut.get(r.get("Account Number") or r.get("account_id"))
            if acc is None:
                continue
            if "Market Value" in r:
                try:
                    worth = abs(float(str(r.get("Market Value") or 0).replace(",", "")))
                except ValueError:
                    worth = 0.0
                day = asof if worth > 0.005 else ""
            else:
                day = str(r.get("effective_date") or "")[:10]
            if live.after_close(acc, day):
                late[acc["key"]] = (acc, max(day, late.get(acc["key"], (acc, ""))[1]))
        if late:
            acc, day = sorted(late.values(), key=lambda x: x[0]["key"])[0]
            held_closed(plan, name, acc, day, "export")
            return
    plan.archive.append((path, dst))
    plan.filed[doc["key"]].add(asof[:7])
    if got:
        if got["holdings"] is not None:
            # The file speaks for every account it names and, for an export of the whole broker,
            # every account its document covers: one sold down to nothing is not in the file.
            ids = {a["key"]: a.get("id") for a in ws.accounts}
            speaks = set(got["accounts"]) | ({ids.get(k) for k in doc.get("covers") or []} - {None}
                                             if kind == "holdings" else set())
            plan.holdings.append((got["holdings"], speaks, asof))
        if got["activities"] is not None:
            extra = broker.new_columns(ws.root, got["activities"])
            if extra:
                # A column the broker adds is kept: the ledger grows by it and the rows already there
                # stay blank in it (2026-12-14: Wealthsimple added account_name, and the import stopped).
                plan.judge(f"The activities export has {len(extra)} new column(s), {', '.join(extra)}; they are kept, "
                           f"blank in the rows already in the books.", "upd.rec.j_new_columns", cols=", ".join(extra))
            plan.activities.extend(got["activities"])
        if kind == "ibkr":
            plan.file(f"IBKR statement to {short(iso_to_date(asof))}", "upd.rec.f_ibkr", on=asof[:10])
        elif kind == "holdings":
            plan.file(f"Holdings report of {short(iso_to_date(asof))}", "upd.rec.f_holdings", on=asof[:10])
        else:
            plan.file(f"Activities export of {short(iso_to_date(asof))}", "upd.rec.f_activities", on=asof[:10])
    elif doc.get("counterparty"):
        plan.friend = (path, asof)
        plan.file(f"{doc['counterparty']}'s ledger of {short(iso_to_date(asof))}", "upd.rec.f_ledger",
                  who=doc['counterparty'], on=asof[:10])
    else:
        plan.by_hand.append((name, f"lands in {into}, which nothing here knows how to write; transcribe it and hand the rows back with --hand"))
        plan.archive.pop()


# ---------------------------------------------------------------- writing it
def write_plan(ws, plan):
    fd = ws.fd
    layout.ensure(ws.root)
    for ledger, rows in plan.ledger.items():
        p = fd(ledger)
        new = not os.path.exists(p) or os.path.getsize(p) == 0
        if not new:
            # A ledger setup wrote before 2026-10-29 has a header without `type` and `label`
            # (layout.LEDGER_COLS): the rows below it carry them, so only the header is short.
            with open(p, encoding="utf-8-sig", newline="") as fh:
                body = list(csv.reader(fh))
            if body and body[0] != LEDGER_COLS and LEDGER_COLS[:len(body[0])] == body[0]:
                with open(p, "w", encoding="utf-8", newline="") as fh:
                    csv.writer(fh).writerows([LEDGER_COLS] + body[1:])
                plan.judge(f"{ledger}: its header now names the type and label columns its rows already carry.",
                           "upd.rec.j_header", ledger=ledger)
        with open(p, "a", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(LEDGER_COLS)
            w.writerows(rows)
        in_order(p)
    if plan.statements:
        recs = statements.load(ws.root)
        for r in plan.statements:
            recs = statements.upsert(recs, r)
        statements.save(ws.root, recs)
    if plan.spend:
        p = fd("spending.csv")
        new = not os.path.exists(p) or os.path.getsize(p) == 0
        with open(p, "a", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(SPEND_COLS)
            w.writerows(sorted(plan.spend, key=lambda r: (r[0], r[4])))
    if plan.interest:
        p = fd("card_interest.csv")
        have = {r["statement"] for r in csv_rows(p)} if os.path.exists(p) else set()
        rows = [r for r in sorted(plan.interest) if r[2] not in have]
        new = not os.path.exists(p) or os.path.getsize(p) == 0
        if rows:
            with open(p, "a", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                if new:
                    w.writerow(INTEREST_COLS)
                w.writerows(rows)
    if plan.rewards:
        p = fd("rewards.csv")
        new = not os.path.exists(p) or os.path.getsize(p) == 0
        with open(p, "a", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(REWARD_COLS)
            w.writerows(sorted(plan.rewards))
    # merchants.json: hits are counted, misses appended — the one place a category is decided.
    if plan.merchant_seen:
        table = {e["match"]: e for e in ws.merchants.setdefault("merchants", [])}
        for key, n in plan.merchant_seen.items():
            f, l = plan.merchant_dates[key]
            if key in table:
                e = table[key]
                e["seen"] = int(e.get("seen") or 0) + n
                e["first"] = min(e.get("first") or f, f)
                e["last"] = max(e.get("last") or l, l)
            else:
                ws.merchants["merchants"].append({"match": key, "category": plan.cat_used.get(key, NEW_MERCHANT_CATEGORY),
                                                  "seen": n, "first": f, "last": l})
        ws.merchants["merchants"].sort(key=lambda e: e["match"])
        jsave(fd("merchants.json"), ws.merchants)
    # banks.json and the register's copies of it
    # A statement prints a card's balance as what is owed; every file stores it signed from the
    # user's side (owed is negative, a card in credit positive), so it is turned once, here.
    for name, (bal, asof, is_debt) in plan.bank.items():
        signed = -bal if is_debt else bal
        # An account added after setup has no line in banks.json yet: its first statement makes
        # one. It used to be skipped, so net worth never moved and D14 reported a register row
        # nothing matched (2026-10-28).
        if not any(x.get("account") == name for side in ("assets", "debts") for x in ws.banks.get(side, [])):
            acc = next((a for a in ws.accounts if a.get("src") == "banks.json" and a.get("name") == name), {})
            ws.banks.setdefault("debts" if is_debt else "assets", []).append(
                {"inst": acc.get("inst", ""), "account": name, "balance": signed,
                 "currency": acc.get("cur", "CAD"), "asof": asof, **({"limit": None} if is_debt else {})})
        # A row is replaced by a balance as of the same day or later — or when it has none: the
        # setup writes a row with no balance and its own day, and a download's balance as of an
        # earlier day was skipped there and written into the register, so the two disagreed (D14)
        # and net worth went without it (2026-12-15, the 1.11.0 test: a cash download's USD part).
        # The register's row is a copy of banks.json's (D14), so it is copied from it, never
        # decided apart.
        rows = [x for side in ("assets", "debts") for x in ws.banks.get(side, []) if x.get("account") == name]
        for x in rows:
            if x.get("balance") is None or not x.get("asof") or x["asof"] <= asof:
                x["balance"], x["asof"] = signed, asof
        for a in ws.accounts:
            if a.get("src") == "banks.json" and a.get("name") == name and rows:
                a["balance"], a["asof"] = rows[0]["balance"], rows[0]["asof"]
    if plan.bank:
        jsave(fd("banks.json"), ws.banks)
    if plan.friend:
        shutil.copy2(plan.friend[0], fd(next(d["into"] for d in ws.docs if d.get("counterparty"))))
    if plan.activities:
        broker.merge_activities(ws.root, plan.activities)
    for rows, speaks, _ in plan.holdings:
        broker.merge_holdings(ws.root, rows, speaks)
    for _, speaks, asof in plan.holdings:
        refresh_holdings_copies(ws, asof, speaks)
    lent = refresh_loan_copies(ws) if plan.ledger else False
    if plan.bank or plan.holdings or lent or plan.added:
        jsave(fd("accounts.json"), ws.reg)
    for key, months in plan.filed.items():
        have = ws.filings.setdefault("filed", {}).setdefault(key, [])
        ws.filings["filed"][key] = sorted(set(have) | months)
    if plan.filed:
        jsave(fd("filings.json"), ws.filings)
    flow = income_flow(ws.funds)
    if flow and plan.stubs:
        for s in plan.stubs:
            flow["pay"] = pay.stub_for(flow["pay"], s)
        flow["amount"], flow["note"] = pay.month_of(flow["pay"])
        jsave(fd("funds.json"), ws.funds)
    if plan.gaps_again:
        ws.decisions["decisions"] = [d for d in ws.decisions["decisions"] if not any(d is x for x in plan.gaps_again)]
    if plan.decisions:
        for d in plan.decisions:
            ws.decisions.setdefault("decisions", []).append(
                {"added": ws.today.isoformat(), "kind": d["kind"], **({"match": d["match"]} if d.get("match") else {}),
                 "what": d["what"], "default": d["default"], "source": d.get("source", ""), "status": "open",
                 # what confirm.py needs to act on the answer: a suggestion, and the row it lands on
                 **{k: d[k] for k in ("suggest", "suggestBy", "row", "credit", "sender", "facts", "gap", "account") if d.get(k)}})
    for d in plan.gaps_closed:
        # the statement the question asked for arrived (or the gap changed shape): answered by it
        d["answer"], d["resolved"], d["status"] = "Arrived", ws.today.isoformat(), "confirmed"
    if plan.decisions or plan.gaps_closed:
        jsave(fd("decisions.json"), ws.decisions)
    os.makedirs(os.path.join(ws.root, "archive"), exist_ok=True)
    for src, dst in plan.archive:
        shutil.move(src, dst)
    for p in plan.delete:
        os.remove(p)


def row_order(r, i=0):
    """Where a ledger row sits once the ledger is in order (in_order): by the day its statement
    closes (the tag's date), a row with no tag by its own date, rows of one statement as printed."""
    m = re.search(r"/(\d{8})$", r.get("statement") or "")
    return (m.group(1) if m else (r.get("date") or "").replace("-", ""), (r.get("date") or "") if not m else "", i)


def ledger_last(rows):
    """The row a ledger ends on once it is in order — not the row appended last: a statement
    uploaded late is appended after newer ones until write_plan sorts the ledger (review of #57:
    a download dropped beside a late statement was matched against the late statement's last row,
    and every row already on disk went in twice)."""
    return max(enumerate(rows), key=lambda ir: row_order(ir[1], ir[0]))[1] if rows else None


def in_order(p):
    """A ledger in the order its statements cover (1.4.0, R4): a statement uploaded late — a gap
    filled, or the months before the first one — goes where its dates put it, not at the end.
    Each statement's rows keep the order it prints them in; statements go by the day they close
    (the tag's date), a row with no tag by its own date. Nothing moves when nothing is out of order."""
    with open(p, encoding="utf-8-sig", newline="") as fh:
        body = list(csv.reader(fh))
    if len(body) < 3:
        return False
    head, rows = body[0], body[1:]
    try:
        di, si = head.index("date"), head.index("statement")
    except ValueError:
        return False
    keyed = sorted(enumerate(rows), key=lambda ir: row_order(
        {"statement": ir[1][si] if len(ir[1]) > si else "", "date": ir[1][di]}, ir[0]))
    if [i for i, _ in keyed] == list(range(len(rows))):
        return False
    with open(p, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows([head] + [r for _, r in keyed])
    return True


def refresh_loan_copies(ws):
    """Each loan's balance in the register: what was agreed, less what the ledgers now show
    coming back since (loans.py) — a copy D23 re-derives every run. Dated by the newest row that
    moved it, or the agreed date when nothing has."""
    rows = [r for a in ws.accounts if a.get("ledger") for r in csv_rows(ws.fd(a["ledger"]))]
    changed = False
    for a in ws.loans:
        o = loans.outstanding(a, rows)
        asof = max([o["since"]] + [r["date"] for r in o["rows"]])
        if (a.get("balance"), a.get("asof")) != (o["owed"], asof):
            a["balance"], a["asof"] = o["owed"], asof
            changed = True
    return changed


def refresh_holdings_copies(ws, asof, ids):
    """The register's balance for every account a broker's file spoke for — a copy D14 re-derives
    from holdings_latest.csv every run. An account the file left with nothing is worth 0."""
    bal = currency.holdings_balances(ws.root, day=clock(ws.root)[0].isoformat())
    for a in ws.accounts:
        if a.get("src") == "holdings_latest.csv" and a.get("id") in ids:
            a["balance"], a["asof"] = round(bal.get(a["id"], 0.0), 2), asof


# ---------------------------------------------------------------- what the update leaves behind
def derive(root):
    return rebuild.derive(rebuild.load(root))


def spending_by_month(root, committed=(), plan=None):
    """Everyday spending by month: every row but a declared committed payment (fixed.py)."""
    rows = [dict(r, amount=float(r["amount"])) for r in csv_rows(layout.path(root, "spending.csv"))]
    skip = fixed.mark(rows, committed, categories.groups(plan or {})) if committed else set()
    out = collections.defaultdict(float)
    for i, r in enumerate(rows):
        if i not in skip:
            out[r["date"][:7]] += r["amount"]
    return out


def write_history(ws, out):
    inv = out["INVEST"]
    fgn = out.get("FOREIGN") or {}
    hp = ws.fd("investment_history.json")
    hist = jload(hp, {"note": "One snapshot per 'update dashboards'.", "snapshots": []})
    tickers = len({r.get("Symbol") for r in csv_rows(ws.fd("holdings_latest.csv"))
                   if r.get("Symbol") and r.get("Security Type") != "CURRENCY"
                   and r.get("Account Number") in {a["id"] for a in ws.accounts if a.get("role") == "grow"}})
    snap = {"date": inv.get("asof") or ws.today.isoformat(), "cadInv": round(inv["investable"], 2),
            # what a gain is measured on, and which accounts that is (tracked.py)
            "measured": round(sum(inv["tracked"].values()), 2), "accounts": inv["tracked"],
            "dry": round(inv["dryCad"], 2), "dryPct": inv["dryPct"], "tickers": tickers,
            "foreign": inv.get("foreignFunds") or None,
            # the day of the rates these figures were valued at: D11 compares the page with this
            # snapshot only while the page is valued at the same rates (a rate fetched when the
            # app opens moves the page and not the history, which is one point per update)
            "ratesAsof": inv.get("ratesAsof")}
    snaps = hist.setdefault("snapshots", [])
    if snaps and snaps[-1].get("date") == snap["date"]:
        snaps[-1] = snap
    else:
        snaps.append(snap)
    jsave(hp, hist)
    np_ = ws.fd("networth_history.json")
    nw = jload(np_, {"note": "One net-worth point per month.", "snapshots": []})
    v = inv["netWorth"] + (fgn.get("inHome") or 0)   # the money abroad, as the page adds it
    ym = snap["date"][:7]
    pts = nw.setdefault("snapshots", [])
    if pts and pts[-1].get("ym") == ym:
        pts[-1]["v"] = v
    elif not pts or pts[-1]["ym"] < ym:
        pts.append({"ym": ym, "v": v})
    jsave(np_, nw)


def changed_lines(before, after):
    """What the import changed, as before → after: net worth only (2026-12-10, the maintainer cut
    the summary to what is worth reading). A month's spending before → after went: it grew
    because a statement filled in more of the month, not because more was spent, and it counted
    the rent the line under it leaves out. Cash to invest and the number of holdings went too —
    the Investing pages say both."""
    out = []
    b, a = before["INVEST"], after["INVEST"]
    if b["netWorth"] != a["netWorth"]:
        out.append(keyed({"label": "Net worth", "from": money(b["netWorth"]), "to": money(a["netWorth"])}, "upd.rec.chg_net_worth"))
    return out


def purchases_line(ws, m):
    """What was bought in the month `m` against the everyday amount of the plan, or None when the
    plan has none or the month nothing. A correction of the books says it again
    (tools/migrate_30to31.py)."""
    flow = rebuild.flow_totals(ws.funds["plan"])
    everyday = flow.get("everyday")
    sp = spending_by_month(ws.root, flow["committedNow"], jload(ws.fd("plan.json"), {}))
    if not everyday or m not in sp:
        return None
    return keyed({"sev": "warn" if sp[m] > everyday else "ok",
                  "text": f"Purchases in {LONG[int(m[5:]) - 1]} come to {money(sp[m])} against the {money(everyday)} everyday."},
                 "upd.rec.purchases", month=m, amount=money(sp[m]), everyday=money(everyday))


def noticed_lines(ws, out, plan):
    inv, rules = out["INVEST"], jload(ws.fd("rules.json"), {})
    lines = []
    # what the import noticed, said only where it asks something of the user (2026-12-10): cash to
    # invest only outside its band; a statement to fetch is the import page's to say, not this list's
    for bkt in rules.get("buckets", []):
        if bkt.get("target") and bkt.get("key") == "dry":
            lo, hi = bkt["target"]
            if not lo <= inv["dryPct"] <= hi:
                lines.append(keyed({"sev": "warn",
                                    "text": f"Cash to invest is {inv['dryPct']}% of the portfolio, outside your {lo}–{hi}% band."
                                            " Rebalance when you next add money."},
                                   "upd.rec.dry_outside", pct=inv['dryPct'], lo=lo, hi=hi))
    dep = out.get("WSDEP") or []
    ym = (ws.today.replace(day=1) - datetime.timedelta(days=1)).strftime("%Y-%m")
    last = next((d for d in dep if d["ym"] == ym), None)
    half = round(rebuild.flow_totals(ws.funds["plan"])["invest"] / 2, 2)
    if last:
        mon = LONG[int(ym[5:]) - 1]
        # judged by the month's total, not by how many deposits were exactly half (1.0.7: more than
        # planned arrived and the note still said to move the rest)
        plan_m, got = half * 2, last["amt"]
        if got >= plan_m - 0.5:
            more = f", {money(got - plan_m)} more than the {money(plan_m)} planned" if got > plan_m + 0.5 else ""
            lines.append(keyed({"sev": "ok", "text": f"{mon} kept the rule: {money(got)} reached the broker{more}."},
                               "upd.rec.broker_kept_more" if more else "upd.rec.broker_kept", month=ym, amount=money(got),
                               more=money(got - plan_m), planned=money(plan_m)))
        else:
            lines.append(keyed({"sev": "warn", "text": f"{mon} shows {money(got)} reaching the broker against the {money(plan_m)} you planned. Move the rest when you can."},
                               "upd.rec.broker_short", month=ym, amount=money(got), planned=money(plan_m)))
    # the newest month every source has reported to its last day (usual.cov_end, the page's own
    # rule): the newest month with any spending was often half in — a card closing the 20th —
    # and was judged against a whole month's allowance (2026-12-10)
    m = usual.cov_end(out.get("STMT_END"))
    bought = purchases_line(ws, m) if m else None
    if bought:
        lines.append(bought)
    # an account these statements move money to or from, that the register does not have
    mine = [digits(a.get("id")) for a in ws.accounts] + [digits(x.get("id") or x.get("account")) for x in ws.reg.get("notOwned", [])]
    for n, (c, i, o) in sorted(seen_accounts.unregistered(plan.moves, mine).items()):
        flow = " and ".join(x for x in (f"{money(i)} in" if i else "", f"{money(o)} out" if o else "") if x)
        way = "both" if i and o else "in" if i else "out"
        lines.append(keyed({"sev": "warn", "text": f"Money moved to or from account …{n} ({c} time{'s' if c > 1 else ''}, {flow}), which is "
                                                   f"not one of your accounts. If it is yours, add it, so net worth counts it."},
                           f"upd.rec.unregistered_{way}_{'one' if c == 1 else 'many'}", acct=n, n=c,
                           amt_in=money(i) if i else "", amt_out=money(o) if o else ""))
    for g in ws.reg.get("gaps", []):
        if g.get("sev") in ("warn", "bad"):
            lines.append({"sev": g["sev"], "text": f"{g.get('what', '')}. {g.get('fix', '')}".strip()})
    return lines


def record(ws, plan, changed, noticed, seconds=None):
    asked = [d["what"] + f" Filed as {d['default']} meanwhile." for d in plan.decisions]
    for name, why in plan.by_hand:
        asked.append(f"{name} needs a pair of eyes: {why}.")
    for name, why in plan.held:
        asked.append(f"{name} was kept in the inbox: {why}.")
    for ledger, d, desc, amt in plan.untyped:
        asked.append(f"What the {money(abs(amt))} on {short(iso_to_date(d))} ({desc[:40]}) was.")
    rec = {"date": ws.today.isoformat(), "files": plan.files, "changed": changed, "noticed": noticed,
           "judged": plan.judged, "asked": asked,
           # judged and files as keys and values, by position, for the dashboard in either language
           "judgedT": [plan.judged_t.get(i) for i in range(len(plan.judged))],
           "filesT": [plan.files_t.get(i) for i in range(len(plan.files))],
           # the files kept in inbox/ and why, as keys and values (local-app strings.py) — 1.4.0
           **({"held": [n for n, _ in plan.held], "heldT": [plan.held_t.get(i) for i in range(len(plan.held))]}
              if plan.held else {}),
           # what the Done screen says, as facts any language can say (1.0.7)
           "facts": {"files": len(plan.files), "reach": plan.reach or None}}
    if seconds:
        rec["seconds"] = seconds   # how long each stage took, so one import can be compared with another
    ws.imports.setdefault("imports", []).append(rec)
    jsave(ws.fd("imports.json"), ws.imports)
    return rec


# ---------------------------------------------------------------- the questions, before the write
def look_questions(ws, plan):
    """The questions this import will leave, as confirm.py asks them once it is written: the plan
    written into a copy of findata/ in a temporary folder — the inbox is not touched, nothing is
    archived — and confirm's table read from there. So a card on the look shows what it will show
    after the write (the days, a rhythm, the day's other charges), from one piece of code."""
    import confirm   # confirm imports this module
    tmp = tempfile.mkdtemp(prefix="firetoad-look-")
    real = ws.root, ws.fd
    staged = Plan()
    staged.__dict__.update(plan.__dict__)
    staged.archive, staged.delete = [], []
    try:
        shutil.copytree(os.path.join(ws.root, "findata"), os.path.join(tmp, "findata"))
        ws.root, ws.fd = tmp, (lambda n: layout.path(tmp, n))
        write_plan(ws, staged)
        ws.root, ws.fd = real
        return verbs.public(confirm.run(tmp))
    finally:
        ws.root, ws.fd = real
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- run / main
def run(root, write=False, hand=None, balance=None, say=None, loud=None, leave_unnamed=False, answers=None, ok=False, only=None):
    """The import (verbs.py). `hand` is the list of transcriptions --hand reads from its file;
    `balance` is {account key: amount} for a download with no running balance. Without write it
    is the look, and its summary carries `questions` (look_questions). With write, `answers` are
    confirm.py's --set strings for those questions and `ok` its --ok, applied in the same write;
    None leaves the questions open. Returns the summary --json prints, plus rc and lines. `loud`
    receives the lines that reach the terminal even in --json mode (a refusal, a failure).

    `leave_unnamed` is the local app's way with a file nobody can name: in the chat the run
    stops and Claude asks; in the app there is nobody to ask, so the file is left in the folder,
    said, and everything that can be named is imported. Nothing is guessed either way. Without
    it one screenshot in the folder left a whole first import undone, and the setup said the
    page was ready (2026-11-12: 28 files, 6 screenshots, nothing imported).

    `only` is the app's: the content hashes its look read (the look's summary `seen`). A file not
    among them came after the look; it is left where it is, untouched, and said (`later`)."""
    root = os.path.abspath(root)
    emit, lines = verbs.speaker(say, loud)
    other = jlock.held_by_other(root) if write else None
    if other:
        emit(jlock.refusal(other), loud_line=True)
        return verbs.result({"date": datetime.date.today().isoformat(), "written": False, "busy": other}, 1, lines)
    rc, summary = _import(root, write, hand or [], balance or {}, emit, leave_unnamed,
                          None if answers is None and not ok else (list(answers or []), bool(ok)),
                          None if only is None else set(only))
    return verbs.result(summary, rc, lines)


def bin_unreadable(ws, say, keep=()):
    """The app's import, once it has written: every file in the folder that can never be imported
    as it is (identify.never) goes to the Trash, said by name — never deleted for good, and a file
    the user can still name stays (2026-12-15, the maintainer: they stayed in the folder, in red,
    every month). The chat's import stops on an unnamed file and asks instead, so it never comes
    here. Returns the names that went."""
    import trash
    gone, reg = [], identify.load_register(ws.root)        # as written: the import may have added documents
    # read=True: what was kept about each file was kept for the register before the write, and a
    # write changes accounts.json, so every file was "not read yet" here, and never() holds for
    # none (2026-12-15, the 1.11.0 test: only an import that wrote nothing binned anything)
    # `keep`: the files that came after the look (update `only`) — never shown, so never binned
    for r in identify.inbox(ws.root, read=True):
        if r["name"] not in keep and identify.never(r, reg) and not trash.run(ws.root, r["name"])["rc"]:
            gone.append(r["name"])
    if gone:
        say("  to the Trash, as they cannot be imported: " + ", ".join(gone))
    return gone


def binned_out(summary, gone):
    """The files the Trash took, said as such (`trashed`, Done names them) and no longer among
    those nothing could name: they are not in the folder (2026-12-16, testing 1.11.2: step 2's
    card went on listing them as not recognised after the import)."""
    summary["trashed"] = gone
    summary["unknown"] = [u for u in summary.get("unknown") or [] if u[0] not in gone]


def entries(ws, plan):
    """How many entries the plan writes so far: the rows of ledgers, purchases, refunds and
    rewards on cards, and the broker's activities the books do not have yet. A debit purchase is one
    entry, though it is a ledger row and a spending row."""
    return (sum(plan.counts[k] for k in ("ledger rows", "purchases", "refunds")) + len(plan.rewards)
            + (len(broker.new_activities(ws.root, plan.activities)) if plan.activities else 0))


def read_file(ws, plan, path, doc):
    """One file of the folder into the plan, by the reader its document has. What it adds is kept
    beside its name (`per`): the entries, and what else it is when it brings none — a balance, a
    broker's holdings, a pay stub, or a statement already in the books. The import page says it on
    the file's own row (2026-12-30)."""
    name, n0, filed = os.path.basename(path), entries(ws, plan), len(plan.archive)
    again, copies = plan.counts["statements_again"], len(plan.copies)
    new, held = plan.counts["statements"], len(plan.holdings)
    if doc.get("parser") == "paystub":
        plan_paystub(ws, plan, path, doc)
    elif doc.get("parser") or (doc.get("into") or "").endswith(".csv") and doc.get("into") != "friend_ledger.csv" \
            and not identify.export_of(doc) and not doc.get("counterparty") \
            or doc.get("into") == "banks.json":
        plan_checked(ws, plan, path, doc)
    else:
        plan_export(ws, plan, path, doc)
    if len(plan.archive) == filed or len(plan.copies) > copies:
        return                                    # held, left for a person, or a second copy: said instead
    n = entries(ws, plan) - n0
    kind = ("entries" if n else "stub" if doc.get("parser") == "paystub" else "holdings" if len(plan.holdings) > held
            else "again" if plan.counts["statements_again"] > again and plan.counts["statements"] == new
            else "balance" if plan.counts["statements"] > new else "none")
    plan.per[name] = {"n": n, "kind": kind}


def _import(root, write, hand, balance, say, leave_unnamed=False, answers=None, only=None):
    """(rc, summary) — the import itself, printing through `say`."""
    plan = Plan()
    plan.only = only
    reg = jload(layout.path(root, "accounts.json"))
    if not reg:
        raise SystemExit("no findata/register/accounts.json — the setup skill writes it")
    plan.added = broker_accounts(root, reg, plan)
    ws = Workspace(root, reg)
    plan.hand = {}
    plan.stated = dict(balance)
    for h in hand:
        plan.hand[os.path.basename(h["file"])] = h
    summary = {"date": ws.today.isoformat(), "written": False}
    # Seconds per stage (2026-11: nothing said how long an import took, so two could not
    # be compared). Tokens are the session's, not this script's: the app's usage view has them.
    t0 = time.monotonic(); secs = {}
    def lap(name):
        nonlocal t0
        now = time.monotonic(); secs[name] = round(now - t0, 1); t0 = now

    try:
        named = sorted(classify_inbox(ws, plan), key=lambda pd: statement_order(plan, *pd))
        hold_conflicts(ws, plan, named)
        for path, doc in named:
            if any(n == os.path.basename(path) for n, _ in plan.held):
                continue
            read_file(ws, plan, path, doc)
    except ParserUnavailable as e:
        say(f"  ✗ {e}. Nothing can be parsed until it is installed; then run again.", loud_line=True)
        return 3, summary
    lap("read")
    plan_gaps(ws, plan)
    plan.interest += interest_backfill(ws, plan)
    plan_pay(ws, plan)
    # The FIRE goal is asked once (1.0.1): a workspace that never answered, with nothing invested,
    # gets one question. Someone already investing reads as yes until they say otherwise.
    pj = jload(ws.fd("plan.json"), {})
    investing = any(x.get("role") == "grow" and (x.get("balance") or 0) > 0 for x in ws.reg.get("accounts", []))
    if "fire" not in pj and not investing and not any(d.get("kind") == "fire" and d.get("status") == "open"
                                                       for d in ws.decisions.get("decisions", [])):
        plan.decisions.append({"kind": "fire", "default": "No", "facts": {"kind": "fire"},
                               "what": "Is retiring early (FIRE) something you are working toward? Yes or no; "
                                       "the FIRE pages show only for yes."})

    say(f"=== update — {len(named)} file(s) named in inbox/, {len(plan.unknown)} unnamed ===\n")
    for src, dst in plan.archive:
        say(f"  {os.path.basename(src)}  →  archive/{os.path.basename(dst)}")
    for k, v in sorted(plan.counts.items()):
        say(f"  {v} {k}")
    if plan.spend:
        say(f"  {len(plan.spend)} rows → spending.csv (refunds negative); {len(plan.new_merchants)} merchant(s) not seen before")
    if plan.rewards:
        say(f"  {len(plan.rewards)} reward(s) → rewards.csv")
    for name, why in plan.by_hand:
        say(f"  · by hand: {name} — {why}")
    for ledger, d, desc, amt in plan.untyped:
        say(f"  · untyped: {ledger} {d} {desc[:40]!r} {amt:,.2f}")
    for j in plan.judged:
        say(f"  · {j}")
    for d in plan.decisions:
        say(f"  ? {d['what']} (filed as {d['default']} meanwhile)")
    for src, d, desc, amt in plan.credits:
        say(f"  · credit not filed: {src} {d} {desc[:40]!r} {amt:,.2f}")
    # the gaps that leave months out: one of an account that keeps no rows leaves out none
    skipping = [g for g in plan.gaps if not statements.balance_only(ws.by_key.get(g["account"]))]
    for g in plan.gaps:
        say(f"  · gap: {g['account']} {g['from']}..{g['to']} — {g['before']:,.2f} then {g['after']:,.2f} "
            f"({g['diff']:+,.2f} with no rows)" + (f"; {', '.join(statements.months(g))} left out of comparisons" if g in skipping else ""))
    for name, of in plan.copies:
        say(f"  · not imported: {name} is a duplicate of {of}")
    if plan.later:
        say("\n  --- left for the next look: added after it ---")
        for name in plan.later:
            say(f"  · {name}")
    if plan.held:
        say("\n  --- held in inbox/: everything else goes on ---")
        for name, why in plan.held:
            say(f"  ⚠ {name}: {why}")

    stop = plan.stopped or (plan.unknown and not leave_unnamed)
    if plan.unknown and leave_unnamed:
        say("\n  --- left in the folder: files nobody can name ---")
        for name, note in plan.unknown:
            say(f"  · {name}: {note}")
    elif plan.unknown:
        say("\n  --- STOP: files nobody can name ---")
        for name, note in plan.unknown:
            say(f"  ✗ {name}: {note}")
    if plan.stopped:
        say("\n  --- STOP ---")
        for s in plan.stopped:
            say(f"  ✗ {s}")
    summary.update(later=plan.later, seen=plan.seen, copies=plan.copies)
    # files_t: each file's key and values by position (strings.json upd.rec.f_*), so the panel
    # says every kind in the user's language, not only a statement (2026-12-22: 「Holdings report
    # of Oct 7」 on the Chinese page)
    summary.update(files=plan.files, files_t=[plan.files_t.get(i) for i in range(len(plan.files))], by_hand=plan.by_hand, unknown=plan.unknown, stopped=plan.stopped,
                   stopped_t=[plan.stopped_t.get(i) for i in range(len(plan.stopped))],
                   held=plan.held, held_t=[plan.held_t.get(i) for i in range(len(plan.held))], gaps=skipping,
                   untyped=plan.untyped, asked=[d["what"] for d in plan.decisions], judged=plan.judged,
                   credits=plan.credits, counts=dict(plan.counts), left=bool(plan.unknown and leave_unnamed),
                   per=dict(plan.per), entries=sum(x["n"] for x in plan.per.values()),
                   # filed: the files that are imported. A second copy of a statement goes to
                   # archive/ as well and is not one of them; a byte-identical one is deleted
                   filed=len(plan.archive) - plan.twins)
    if stop:
        say("\n  Nothing written. Ask the user, then run again.")
        return 1, summary
    if not (plan.archive or plan.delete) and plan.interest and write:
        # Nothing new in inbox, but statements already filed have interest to record (the first
        # run after 1.0.1): only that file is written, then the page is rebuilt.
        only = Plan(); only.interest = plan.interest
        write_plan(ws, only)
        say(f"  card interest recorded for {len(plan.interest)} statement(s) already filed.")
        afterwrite.run(root, summary, say)
    if not (plan.archive or plan.delete):
        say("  nothing to import.")
        if write and leave_unnamed:
            binned_out(summary, bin_unreadable(ws, say, plan.later))
        return 0, summary
    summary["ai"] = ask_ai(root, plan, say)
    summary["asked"] = [d["what"] for d in plan.decisions]
    if not write:
        summary["questions"] = look_questions(ws, plan)
        say("\n  Nothing written. Answer the questions, then re-run with --write (and --set / --ok) to apply.")
        return 0, summary

    snap = snapshots.take(root, plan.archive, plan.delete)
    try:
        before = derive(root)
        write_plan(ws, plan)
        if answers is not None:
            # the answers the user gave on the look, in this write: a refused one undoes it all
            import confirm
            sets, ok = answers
            ar = confirm.run(root, write=True, ok=ok, sets=sets, rebuild=False)
            if ar["rc"]:
                raise RuntimeError("the answers were refused: " + "; ".join(ar.get("bad") or ar["lines"][-1:]))
            summary["answered"] = {"closed": ar.get("closed", 0), "changed": ar.get("changed", 0)}
        lap("write")
        # The benchmark's prices, for the Performance page: the one step that goes online, so a
        # failure is said and the import goes on — the last prices stay, and D27 says how old.
        try:
            pr = prices.run(root, write=True, if_needed=True)
            pout = next((l.strip() for l in reversed(pr["lines"]) if l.strip()), f"exit {pr['rc']}")
        except Exception as e:  # noqa: BLE001  the one step that goes online: said, and the import goes on
            pout = f"✗ prices not refreshed ({type(e).__name__}: {e}); the last ones stay"
        say("  prices: " + pout)
        # then the exchange rates (rates.py): after the prices, which say the benchmark's currency
        # (in this process, so its own try: a rate that cannot be fetched or merged is said, and
        # the import goes on with the last ones — D9 says how old they are)
        try:
            _, rout, _ = rates.refresh(root)
        except Exception as e:  # noqa: BLE001
            rout = f"✗ exchange rates not fetched ({type(e).__name__}: {e}); the last ones stay"
        say("  rates: " + rout)
        lap("prices")
        after = derive(root)
        write_history(ws, after)
        after = derive(root)
        changed = changed_lines(before, after)
        noticed = noticed_lines(ws, after, plan)
        lap("history")
        rec = record(ws, plan, changed, noticed, dict(secs))
    except BaseException as e:            # a crash, a SystemExit, Ctrl-C: none of it may leave the books torn
        snapshots.restore(root, snap)
        snapshots.drop(root)
        afterwrite.rebuild(root)
        say(f"  ✗ the write failed ({type(e).__name__}: {e}). findata/ and inbox/ are back as they were — nothing was written.",
            loud_line=True)
        return 1, summary
    summary.update(written=True, changed=changed, noticed=noticed, record=rec)

    rebuilt, out = afterwrite.rebuild(root)
    lap("rebuild")
    say("\n  rebuild: " + next((l.strip() for l in reversed(out) if l.strip()), "done" if rebuilt else "failed"))
    # The import ends with the money checks only; the page is checked when asked (checks.py).
    ok, found = afterwrite.money(root)
    findings = ([] if rebuilt else [f"✗ the rebuild failed: {out[-1]}"]) \
        + (found if ok else [f"✗ check_data.py did not finish: {found[-1]}"])
    summary["rebuilt"], summary["findings"] = rebuilt, findings
    lap("checks")
    summary["seconds"] = secs
    if leave_unnamed:
        binned_out(summary, bin_unreadable(ws, say, plan.later))
    afterwrite.reseed(root)
    snapshots.drop(root)     # finished: the copy was only for a write that fails
    say("")
    for c in changed:
        say(f"  {c['label']}: {c['from']} → {c['to']}")
    for n in noticed:
        say(f"  {'✓' if n['sev'] == 'ok' else '!'} {n['text']}")
    say("  time: " + ", ".join(f"{k} {v}s" for k, v in secs.items()) + f" — {round(sum(secs.values()), 1)}s in all")
    if findings:
        say("\n  the checkers found:")
        for f in findings:
            say("  " + f)
    else:
        say("\n  ✓ checkers clean")
    return (2 if any(f.startswith("✗") for f in findings) else 0), summary


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--write", action="store_true", help="apply; without it, only say what would happen")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON")
    ap.add_argument("--hand", help="JSON of statements the model read and transcribed (see above)")
    ap.add_argument("--balance", action="append", default=[], metavar="KEY=AMOUNT",
                    help="the balance the banking app shows, for a download with no running balance (repeatable)")
    ap.add_argument("--set", action="append", default=None, metavar="N=ANSWER",
                    help="an answer to one of the look's questions, as confirm.py takes it (repeatable; with --write)")
    ap.add_argument("--ok", action="store_true", help="with --write: every question not --set as suggested, or as filed")
    a = ap.parse_args(argv)
    balance = {}
    for b in a.balance:
        k, _, v = b.partition("=")
        try:
            balance[k.strip()] = float(v.replace(",", "").replace("$", ""))
        except ValueError:
            print(f"  ✗ --balance {b}: say it as key=amount"); return 1
    hand = []
    if a.hand:
        try:
            hand = json.load(open(a.hand, encoding="utf-8"))
            for h in hand:
                os.path.basename(h["file"])
        except (ValueError, KeyError, TypeError, OSError) as e:
            print(f"  ✗ --hand {a.hand}: not a list of transcriptions ({e})"); return 1
    # --json prints the summary alone; a refusal or a failure still reaches the terminal (loud).
    r = run(a.root, write=a.write, hand=hand, balance=balance, say=None if a.json else print, loud=print,
            answers=a.set, ok=a.ok)
    if a.json:
        print(json.dumps(verbs.public(r), ensure_ascii=False, indent=1))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
