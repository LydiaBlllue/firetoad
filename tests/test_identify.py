"""identify.py — a file is named by what it says, never by its name alone (1.5.0).

On 2026-12-06 the panel listed all 68 files of a user's inbox as "not recognised, will not be
imported": an earlier archive had renamed them, and the names matched no pattern. The import
would have named 47 of them by their contents; nothing at all named the broker's exports. These
pin the rules that replaced the name: the contents decide, the name only breaks a tie, what
nothing names is asked once and the answer kept, and a file is read once.

Every account number here is made up.
"""
import csv
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.ROOT, "tools"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "update-dashboard", "scripts"))
import identify  # noqa: E402
import layout  # noqa: E402

try:
    import pypdf  # noqa: F401
    import fixtures  # noqa: E402  tools/: statements in the real ones' text shape
    from pdfgen import write_pdf  # noqa: E402
    HAVE_PDF = True
except ImportError:
    HAVE_PDF = False

S, E = datetime.date(2026, 9, 6), datetime.date(2026, 10, 5)
ROWS = [{"date": "2026-09-20", "description": "Pre-Authorized Payment, EXAMPLE INSURANCE CO", "amount": -88.40, "balance": 911.60}]
TD_BOTH = "01/05/2026,COFFEE,4.50,,995.50\n"
TD = {"header": False, "date": 0, "dateFormat": "%m/%d/%Y", "description": 1, "out": 2, "in": 3, "balance": 4}

REGISTER = {
    "accounts": [
        {"key": "chq", "inst": "BMO", "name": "Chequing", "kind": "Chequing", "id": "…1234"},
        {"key": "card", "inst": "BMO", "name": "Card", "kind": "Credit card", "id": "…5678"},
        {"key": "td-a", "inst": "TD", "name": "TD A", "kind": "Chequing", "id": "…1111"},
        {"key": "td-b", "inst": "TD", "name": "TD B", "kind": "Chequing", "id": "…2222"},
        {"key": "tfsa", "inst": "Wealthsimple", "name": "TFSA", "kind": "TFSA", "id": "AB12"},
        {"key": "typed", "inst": "Tangerine", "name": "Savings", "kind": "Savings", "id": "—", "value": "stated", "src": "banks.json"},
    ],
    "documents": [
        # the pattern an archive's name left (the 2026-12-06 user's): it names nothing now
        {"key": "Chequing 1234", "ep": "BMO", "file": "<date>_BMO_CHQ1234_<Month D, YYYY>.pdf", "closes": "5th",
         "parser": "bmo_banking", "into": "chequing.csv", "covers": ["chq"], "tags": ["BMO_CHQ1234"]},
        {"key": "Card 5678", "ep": "BMO", "file": "<Month D, YYYY>.pdf", "closes": "5th",
         "parser": "bmo_mastercard", "into": "spending.csv", "covers": ["card"], "tags": ["BMO_MC5678"]},
        {"key": "TD A", "ep": "TD", "file": "accountactivity-1111.csv", "parser": "csv", "csv": TD,
         "into": "td_a.csv", "covers": ["td-a"], "tags": ["TD1111"]},
        {"key": "TD B", "ep": "TD", "file": "accountactivity-2222.csv", "parser": "csv", "csv": TD,
         "into": "td_b.csv", "covers": ["td-b"], "tags": ["TD2222"]},
        {"key": "Holdings", "ep": "Wealthsimple", "file": "<date>_WS_HOLDINGS_holdings-report-<date>.csv",
         "into": "holdings_latest.csv", "covers": ["tfsa"], "tags": ["WS_HOLDINGS"]},
        {"key": "Alex", "ep": "Alex", "file": "alex-repayments.csv", "into": "friend_ledger.csv",
         "counterparty": "Alex", "covers": [], "tags": ["ALEX"]},
    ],
}


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="ft_identify_")
        os.makedirs(os.path.join(self.root, "inbox"))
        self.write_register(REGISTER)
        self.reg = identify.load_register(self.root)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def write_register(self, reg):
        p = layout.path(self.root, "accounts.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(reg, fh)

    def put(self, name, text=None, data=None):
        p = os.path.join(self.root, "inbox", name)
        with open(p, "wb") as fh:
            fh.write(data if data is not None else text.encode("utf-8"))
        return p

    def chequing(self, name):
        p = os.path.join(self.root, "inbox", name)
        write_pdf(p, fixtures.bmo_banking("Primary Chequing", "1234", S, E, 1000.0, ROWS, "Alex Example"))
        return p

    def named(self, p):
        return identify.name_file(p, self.reg)


@unittest.skipUnless(HAVE_PDF, "pypdf is not installed")
class Statements(Base):
    def test_any_name_is_the_statement_it_prints(self):
        for name in ("October 5, 2026.pdf", "20261005_BMO_CHQ1234_October 5, 2026.pdf",
                     "October 5, 2026 (1).pdf", "20261119.pdf", "foo.pdf"):
            with self.subTest(name=name):
                r = self.named(self.chequing(name))
                self.assertEqual((r["doc"], r["by"]), ("Chequing 1234", "contents"))

    def test_a_statement_keeps_the_last_day_it_prints(self):
        # so the panel can say which months are still to fetch without reading it again
        self.assertEqual(self.named(self.chequing("foo.pdf"))["end"], E.isoformat())
        identify.inbox(self.root)
        self.assertEqual(identify.inbox(self.root, read=False)[0]["end"], E.isoformat())

    def test_a_card_under_the_chequing_name_is_the_card(self):
        p = os.path.join(self.root, "inbox", "20261005_BMO_CHQ1234_October 5, 2026.pdf")
        write_pdf(p, fixtures.bmo_mastercard("5678", S, E, 0.0, [{"date": "2026-09-20", "description": "EXAMPLE GROCER",
                                                                  "amount": 42.10}], "Alex Example"))
        self.assertEqual(self.named(p)["doc"], "Card 5678")

    def test_an_account_the_register_lacks_is_a_new_account(self):
        p = os.path.join(self.root, "inbox", "October 5, 2026.pdf")
        write_pdf(p, fixtures.bmo_banking("Primary Chequing", "9999", S, E, 1000.0, ROWS, "Alex Example"))
        r = self.named(p)
        self.assertEqual((r["doc"], r["code"]), (None, "new_account"))

    def test_a_pdf_no_parser_reads_is_unread(self):
        r = self.named(self.put("receipt.pdf", data=b"%PDF-1.4\n"))
        self.assertEqual((r["doc"], r["code"]), (None, "unread"))


class Downloads(Base):
    def test_the_broker_export_by_its_columns(self):
        cols = ",".join(sorted(identify.EXPORTS["holdings"]["cols"]))
        for name in ("holdings-report-2026-11-25.csv", "20261025_WS_HOLDINGS_holdings-report-2026-10-25.csv", "mine.csv"):
            with self.subTest(name=name):
                self.assertEqual(self.named(self.put(name, cols + "\n"))["doc"], "Holdings")

    def test_a_csv_with_other_columns_is_not_the_export(self):
        r = self.named(self.put("holdings-report-2026-11-25.csv", "Symbol,Quantity\nXEQT,3\n"))
        self.assertIsNone(r["doc"])

    def test_one_layout_two_accounts_the_name_breaks_the_tie(self):
        rows = "10/03/2026,EXAMPLE,10.00,,990.00\n"
        self.assertEqual(self.named(self.put("accountactivity-2222.csv", rows))["doc"], "TD B")
        r = self.named(self.put("accountactivity.csv", rows))
        self.assertEqual((r["doc"], r["code"]), (None, "ambiguous"))

    def test_a_counterparty_ledger_goes_by_its_name(self):
        r = self.named(self.put("alex-repayments.csv", "date,amount\n2026-10-01,50\n"))
        self.assertEqual((r["doc"], r["by"]), ("Alex", "name"))

    def test_what_is_not_a_statement_says_why(self):
        self.assertEqual(self.named(self.put("wallet.png", data=b"\x89PNG"))["code"], "unread")      # no picture is read
        self.assertEqual(self.named(self.put("bill.xlsx", data=b"PK"))["code"], "unread")
        self.assertEqual(self.named(self.put("notes.html", "<p>hi</p>"))["code"], "unread")


class Kept(Base):
    """A file is read once; the panel never reads it."""

    def setUp(self):
        super().setUp()
        self.p = self.put("mine.csv", ",".join(sorted(identify.EXPORTS["holdings"]["cols"])) + "\n")

    def count(self):
        return mock.patch.object(identify, "name_file", wraps=identify.name_file)

    def test_read_once_and_not_again_when_renamed(self):
        with self.count() as nf:
            self.assertEqual(identify.identify(self.root, self.p)["key"], "Holdings")
            os.rename(self.p, os.path.join(self.root, "inbox", "renamed.csv"))
            self.assertEqual([r["key"] for r in identify.inbox(self.root)], ["Holdings"])
        self.assertEqual(nf.call_count, 1)

    def test_a_changed_register_reads_again(self):
        identify.identify(self.root, self.p)
        reg = json.loads(json.dumps(REGISTER))
        reg["documents"] = [d for d in reg["documents"] if d["key"] != "Holdings"]
        self.write_register(reg)
        with self.count() as nf:
            r = identify.identify(self.root, self.p)
        self.assertEqual((nf.call_count, r["key"], r["code"]), (1, None, "new_export"))

    def test_the_panel_never_reads(self):
        with self.count() as nf:
            r = identify.inbox(self.root, read=False)[0]
        self.assertEqual((nf.call_count, r["pending"], r["key"]), (0, True, None))
        identify.fill(self.root)
        self.assertEqual(identify.inbox(self.root, read=False)[0]["key"], "Holdings")


def ofx(*accts):
    """A bank's OFX download carrying these account ids (made up), one statement each."""
    body = "".join(f"<STMTRS><CURDEF>CAD<BANKACCTFROM><BANKID>001<ACCTID>{a}<ACCTTYPE>CHECKING</BANKACCTFROM>"
                   "<BANKTRANLIST><DTSTART>20260901<DTEND>20260930</BANKTRANLIST>"
                   "<LEDGERBAL><BALAMT>100.00<DTASOF>20260930</LEDGERBAL></STMTRS>" for a in accts)
    return "OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><BANKMSGSRSV1><STMTTRNRS>" + body + "</STMTTRNRS></BANKMSGSRSV1></OFX>\n"


class Ofx(Base):
    """An OFX download goes to the register's OFX document by the account ids in it; for accounts
    registered with other files it says so, and is never pointed at a document that cannot read it
    (2026-12-06: it was called "no account in it", and the user was offered the PDF documents)."""

    def test_an_account_registered_with_pdfs_is_a_new_kind_of_file_for_it(self):
        # 2026-12-16: the user says whether OFX is the account's from now on (new_format); it was
        # never importable, and the app's import moved it to the Trash
        r = self.named(self.put("download.ofx", ofx("00012341234")))
        self.assertEqual((r["doc"], r["code"], r.get("acct")), (None, "new_format", "chq"))
        self.assertIn("Chequing 1234", r["why"])
        self.assertFalse(identify.never(dict(r, path=os.path.join(self.root, "inbox", "download.ofx")), self.reg))

    def test_an_ofx_document_names_it(self):
        reg = json.loads(json.dumps(REGISTER))
        reg["documents"].append({"key": "BMO OFX", "ep": "BMO", "file": "<date>.ofx", "parser": "ofx",
                                 "into": "chequing.csv", "covers": ["chq"], "tags": ["BMO_OFX"]})
        self.write_register(reg)
        r = identify.name_file(self.put("anything.qfx", ofx("00012341234")), identify.load_register(self.root))
        self.assertEqual((r["doc"], r["by"]), ("BMO OFX", "contents"))

    def test_an_unknown_account_is_new_and_none_is_unread(self):
        self.assertEqual(self.named(self.put("a.ofx", ofx("00099999999")))["code"], "new_account")
        self.assertEqual(self.named(self.put("b.ofx", "<OFX></OFX>\n"))["code"], "unread")

    def test_only_a_document_that_reads_it_is_offered(self):
        docs = {d["key"]: d for d in self.reg["documents"]}
        self.assertFalse(identify.fits(docs["Chequing 1234"], "download.ofx"))
        self.assertFalse(identify.fits(docs["TD A"], "download.ofx"))
        self.assertFalse(identify.fits(docs["TD A"], "statement.pdf"))
        self.assertFalse(identify.fits(docs["Chequing 1234"], "export.csv"))
        self.assertTrue(identify.fits(docs["Chequing 1234"], "renamed.PDF"))
        self.assertTrue(identify.fits(docs["Alex"], "alex.xlsx"))
        self.put("download.ofx", ofx("00012341234"))
        with self.assertRaises(ValueError):
            identify.choose(self.root, "download.ofx", "doc:Chequing 1234")

    def test_a_bank_download_is_offered_only_a_file_its_reader_reads(self):
        # 2026-12-16, testing 1.11.2: with a CSV document in the register, a notes file was asked
        # "which account?" — and, never otherwise, it would have been moved to the Trash
        docs = {d["key"]: d for d in self.reg["documents"]}
        rows = "01/05/2026,COFFEE,4.50,,995.50\n01/06/2026,PAY,,1000.00,1995.50\n"
        self.assertTrue(identify.fits(docs["TD A"], self.put("accountactivity.csv", rows)))
        notes = self.put("notes.csv", "when,what\nMonday,call the bank\n")
        self.assertFalse(identify.fits(docs["TD A"], notes))
        # with no person's ledger in the register (which any file may be), nothing could take it
        r = next(x for x in identify.inbox(self.root) if x["name"] == "notes.csv")
        reg = dict(self.reg, documents=[d for d in self.reg["documents"] if not d.get("counterparty")])
        self.assertTrue(identify.never(r, reg), r)


class Asked(Base):
    """What nothing names is the user's to say, once, for that file: here a download both TD
    documents read the same way, whose name does not say which (a document is offered only a file
    its reader reads, identify.fits)."""

    def setUp(self):
        super().setUp()
        self.p = self.put("statement.csv", TD_BOTH)
        identify.inbox(self.root)

    def test_the_answer_names_the_file_and_survives_a_rename(self):
        identify.choose(self.root, "statement.csv", "doc:TD A")
        os.rename(self.p, os.path.join(self.root, "inbox", "other.csv"))
        r = identify.inbox(self.root)[0]
        self.assertEqual((r["key"], r["by"]), ("TD A", "user"))

    def test_an_answer_can_be_taken_back(self):
        identify.choose(self.root, "statement.csv", "doc:TD A")
        self.assertEqual(identify.inbox(self.root)[0]["key"], "TD A")
        identify.choose(self.root, "statement.csv", "ask")
        r = identify.inbox(self.root)[0]
        self.assertEqual((r["key"], r["by"] == "user"), (None, False))

    def test_the_answer_outlives_a_changed_register(self):
        identify.choose(self.root, "statement.csv", "doc:TD B")
        reg = json.loads(json.dumps(REGISTER)); reg["accounts"][0]["name"] = "Everyday"
        self.write_register(reg)
        self.assertEqual(identify.inbox(self.root)[0]["key"], "TD B")

    def test_an_answer_is_let_go_with_its_file(self):
        identify.choose(self.root, "statement.csv", "doc:TD A")
        os.remove(self.p)
        identify.inbox(self.root)
        self.put("statement.csv", TD_BOTH)
        self.assertIsNone(identify.inbox(self.root)[0]["key"])

    def test_only_a_registered_document_or_ask(self):
        # "skip" was an answer until 2026-12-08: a file not to be imported is taken out (trash.py)
        for bad in ("doc:Nope", "attach:typed", "", "new", "skip"):
            with self.subTest(choice=bad):
                with self.assertRaises(ValueError):
                    identify.choose(self.root, "statement.csv", bad)
        with self.assertRaises(ValueError):
            identify.choose(self.root, "../findata/register/accounts.json", "ask")


class NamedByItself(Base):
    """A file that names its own account is that account's, whatever is kept about it. Until
    2026-12-08 the user could mark any file "not to be imported" and leave it in the folder; a
    mark an earlier version kept is not an answer any more, so the file is read like any other
    (and Remove takes it out)."""

    def setUp(self):
        super().setUp()
        reg = json.loads(json.dumps(REGISTER))
        reg["documents"].append({"key": "BMO OFX", "ep": "BMO", "file": "<date>.ofx", "parser": "ofx",
                                 "into": "chequing.csv", "covers": ["chq"], "tags": ["BMO_OFX"]})
        self.write_register(reg)
        self.put("anything.qfx", ofx("00012341234"))

    def marked_before(self):
        """What 1.7.3 kept for a file the user set aside, written the way it wrote it."""
        h = identify.sha(os.path.join(self.root, "inbox", "anything.qfx"))
        p = identify._store_path(self.root)
        st = json.load(open(p, encoding="utf-8"))
        st["user"][h] = {"skip": True}
        json.dump(st, open(p, "w", encoding="utf-8"))

    def test_a_mark_from_an_earlier_version_is_not_an_answer(self):
        identify.inbox(self.root)
        self.marked_before()
        r = identify.inbox(self.root)[0]
        self.assertEqual((r["key"], r["by"], r["pending"]), ("BMO OFX", "contents", False))
        self.assertNotIn("skip", r)
        self.assertEqual(identify._load(self.root)["user"], {})
        r = identify.inbox(self.root, read=False)[0]                       # and as the panel draws it, reading nothing
        self.assertEqual((r["key"], r["pending"]), ("BMO OFX", False))

    def test_it_is_filed_and_counted_as_waiting_again(self):
        import update
        sys.path.insert(0, os.path.join(_paths.SKILLS, "fetch-statements", "scripts"))
        import fetch
        identify.inbox(self.root)
        self.marked_before()
        self.assertEqual(fetch.waiting(self.root), {"BMO OFX": ["anything.qfx"]})
        plan = update.Plan(); plan.hand = {}
        named = update.classify_inbox(update.Workspace(self.root), plan)
        self.assertEqual(([d["key"] for _p, d in named], plan.unknown), (["BMO OFX"], []))
        self.assertFalse(hasattr(plan, "skipped"))

    def test_which_document_it_is_stays_the_files_to_say(self):
        h = identify.sha(os.path.join(self.root, "inbox", "anything.qfx"))
        identify._update(self.root, lambda s: s["user"].__setitem__(h, {"doc": "TD A"}))    # an answer left from before
        r = identify.inbox(self.root)[0]
        self.assertEqual((r["key"], r["by"]), ("BMO OFX", "contents"))


class Import(Base):
    """The import files what is named and stops on what nothing names."""

    def test_every_file_nothing_names_is_asked_about(self):
        import update
        self.put("one.txt", "a\n"); self.put("two.txt", "b\n")
        identify.inbox(self.root)
        plan = update.Plan(); plan.hand = {}
        named = update.classify_inbox(update.Workspace(self.root), plan)
        self.assertEqual((named, sorted(n for n, _ in plan.unknown)), ([], ["one.txt", "two.txt"]))

    def test_the_same_bytes_twice_keep_one(self):
        import update
        cols = ",".join(sorted(identify.EXPORTS["holdings"]["cols"])) + "\n"
        self.put("a.csv", cols); self.put("b.csv", cols)
        plan = update.Plan(); plan.hand = {}
        named = update.classify_inbox(update.Workspace(self.root), plan)
        self.assertEqual((len(named), [os.path.basename(p) for p in plan.delete]), (1, ["b.csv"]))


class TwoAccounts(Base):
    """A statement that prints two accounts (a BMO chequing statement printing the savings account
    too) is the first account's file, and counts as in the folder for the second as well."""

    def test_the_second_account_is_counted(self):
        reg = json.loads(json.dumps(REGISTER))
        reg["accounts"].append({"key": "sav", "inst": "BMO", "name": "Savings", "kind": "Savings", "id": "…4321"})
        reg["documents"].append({"key": "Savings 4321", "ep": "BMO", "file": "<Month D, YYYY>-2.pdf", "closes": "5th",
                                 "parser": "bmo_banking", "into": "savings.csv", "covers": ["sav"], "tags": ["BMO_SAV4321"]})
        self.write_register(reg)
        reading = {"reconcile": {"ok": True}, "accounts": [
            {"account": "0006 1234", "period": {"from": "2026-09-05", "to": "2026-10-05"}},
            {"account": "0006 4321", "period": {"from": "2026-09-05", "to": "2026-10-05"}}]}
        self.put("both.pdf", data=b"%PDF-1.4 made up")
        with mock.patch.object(identify, "_statements", return_value=[("bmo_banking", reading)]):
            r = identify.inbox(self.root)[0]
        self.assertEqual((r["key"], r["end"], r["also"]), ("Chequing 1234", "2026-10-05", {"Savings 4321": "2026-10-05"}))


class StillNeeded(unittest.TestCase):
    """What the panel says is still to fetch counts the statements already in inbox/ by the period
    each prints (status.still_missing). Until 1.5.0 it compared counts: four files against five
    months said all five were missing; twelve files, three of them copies, against twelve months
    said nothing was."""

    def setUp(self):
        sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
        import status
        self.f = status.still_missing

    def test_the_months_the_folder_holds_are_not_asked_for(self):
        have = [{"end": "2026-07-24"}, {"end": "2026-08-25"}, {"end": "2026-09-25"}, {"end": "2026-10-23"}]
        months, gaps = self.f(["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"], [], have)
        self.assertEqual((months, gaps), (["2026-11"], []))

    def test_copies_of_one_month_count_once(self):
        have = [{"end": "2026-06-05"}, {"end": "2026-06-05"}, {"end": "2026-07-03"}]
        self.assertEqual(self.f(["2026-06", "2026-07", "2026-08"], [], have)[0], ["2026-08"])

    def test_a_statement_ending_in_a_gap_fills_it(self):
        gaps = [{"from": "2026-03-05", "to": "2026-04-02"}, {"from": "2026-08-05", "to": "2026-09-04"}]
        self.assertEqual(self.f([], gaps, [{"end": "2026-04-02"}])[1], [gaps[1]])

    def test_a_file_not_read_yet_is_taken_for_the_earliest_month(self):
        self.assertEqual(self.f(["2026-10", "2026-11"], [], [{"end": None}])[0], ["2026-11"])
        gaps = [{"from": "2026-03-05", "to": "2026-04-02"}]
        self.assertEqual(self.f(["2026-11"], gaps, [{}, {}]), ([], []))


class Until(Base):
    """A document's `until` is the last month a statement is expected (a card replaced, an account
    closed): nothing after it is asked for, and once nothing up to it is missing it is not listed.
    2026-12-06: a Visa replaced by another card from September was asked for every month since."""

    def missing(self, until, filed=()):
        sys.path.insert(0, os.path.join(_paths.SKILLS, "fetch-statements", "scripts"))
        import fetch
        reg = json.loads(json.dumps(REGISTER))
        doc = next(d for d in reg["documents"] if d["key"] == "Card 5678")
        doc["from"] = "2026-01"
        if until:
            doc["until"] = until
        self.write_register(reg)
        p = layout.path(self.root, "filings.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"filed": {"Card 5678": list(filed)}}, fh)
        # December 9: past the card's closing day (the 5th) and the grace after it (fetch.GRACE_DAYS)
        rows = {d["key"]: gap for d, last, gap, holes in fetch.missing(self.root, None, datetime.date(2026, 12, 9))}
        return rows.get("Card 5678")

    def test_nothing_after_the_last_month_is_asked_for(self):
        self.assertEqual(len(self.missing(None)), 12)
        self.assertEqual(self.missing("2026-08", ["2026-01", "2026-02"]),
                         ["2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08"])

    def test_a_document_with_nothing_left_is_not_listed(self):
        self.assertIsNone(self.missing("2026-08", ["2026-07", "2026-08"]))


class Migration(unittest.TestCase):
    def test_an_archive_name_loses_the_archive(self):
        import migrate_20to21 as M
        self.assertEqual(M.bank_part("<date>_BMO_CHQ123_<Month D, YYYY>.pdf"), "<Month D, YYYY>.pdf")
        self.assertEqual(M.bank_part("<date>_Visa_Statement4567_Visa Statement-9012 <date>.pdf"), "Visa Statement-9012 <date>.pdf")
        self.assertEqual(M.bank_part("<date>_WS_activities-export-<date>.csv"), "activities-export-<date>.csv")
        for kept in ("<Month D, YYYY>-2.pdf", "holdings-report-<date>.csv", "accountactivity.csv", "<date>.pdf"):
            self.assertEqual(M.bank_part(kept), kept)


if __name__ == "__main__":
    unittest.main()
