"""Interactive Brokers' Activity Statement, and the broker ledgers every broker shares (2026-12-14).

An IBKR statement is many tables in one CSV, every line starting with its section. The rules
pinned here:

- a statement is read by its section and column names, a header at a time, and only its `Total`
  column of the cash report is trusted (parsers/ibkr.py — the cash-only layout is the one a real
  statement showed; the positions, trades and income sections follow IBKR's guide);
- nothing is let in that does not add up the way the statement says it does;
- an account holding only cash is an account like any other, worth its cash;
- a move between brokers is a transfer, never a deposit from the bank (deposits.py);
- a broker's file replaces the positions of the accounts it speaks for and no other, so one
  broker's import never wipes another's (broker.merge_holdings);
- an IBKR account the register does not have is asked about the way a Wealthsimple one is, and the
  answer writes the account and, the first time, the IBKR document (add_account.py).

Every account number, name and amount here is made up.
"""
import csv
import json
import os
import tempfile
import unittest

import _paths  # noqa: F401
import add_account
import broker
import propose
import deposits
import identify
import layout
from parsers import ParseError, ibkr

HEAD = """Statement,Header,Field Name,Field Value
Statement,Data,BrokerName,Interactive Brokers Canada Inc.
Statement,Data,Title,Activity Statement
Statement,Data,Period,"{period}"
Statement,Data,WhenGenerated,"2026-12-01, 03:00:00 EST"
Account Information,Header,Field Name,Field Value
Account Information,Data,Name,Test Person
Account Information,Data,Account,{acct}
Account Information,Data,Account Type,{atype}
Account Information,Data,Customer Type,Individual
Account Information,Data,Account Capabilities,Cash
Account Information,Data,Base Currency,{base}
"""

# The layout a real statement of an account holding only cash showed: two header lines in Net
# Asset Value, the period's extra columns in the Cash Report, a trailing empty column, "Cash ".
CASH_ONLY = HEAD + """Net Asset Value,Header,Asset Class,Prior Total,Current Long,Current Short,Current Total,Change
Net Asset Value,Data,Cash ,0,750,0,750,750
Net Asset Value,Data,Total,0,750,0,750,750
Net Asset Value,Header,Time Weighted Rate of Return
Net Asset Value,Data,0%
Change in NAV,Header,Field Name,Field Value
Change in NAV,Data,Starting Value,0
Change in NAV,Data,Deposits & Withdrawals,750
Change in NAV,Data,Ending Value,750
Cash Report,Header,Currency Summary,Currency,Total,Month to Date,Year to Date,
Cash Report,Data,Starting Cash,Base Currency Summary,0,,,
Cash Report,Data,Account Transfers,Base Currency Summary,750,0,0,
Cash Report,Data,Ending Cash,Base Currency Summary,750,,,
Cash Report,Data,Ending Settled Cash,Base Currency Summary,750,,,
Deposits & Withdrawals,Header,Currency,Settle Date,Description,Amount
Deposits & Withdrawals,Data,USD,2026-10-03,ATON Transfer In From Account ZZ9TEST01CAD,250
Deposits & Withdrawals,Data,USD,2026-11-04,ATON Transfer In From Account ZZ9TEST01CAD,500
Deposits & Withdrawals,Data,Total,,,750
Codes,Header,Code,Meaning,Code (Cont.),Meaning (Cont.)
Codes,Data,A,Assignment
"""

# A month with everything in it, in the columns IBKR's report guide gives (not yet seen for real):
# 1000 in from the bank, 10 shares bought at 90 with a 1.00 commission, a 5.00 dividend, 0.75 of
# it withheld, 0.20 of interest, a 0.45 fee.
FULL = HEAD + """Net Asset Value,Header,Asset Class,Prior Total,Current Long,Current Short,Current Total,Change
Net Asset Value,Data,Cash ,0,103,0,103,103
Net Asset Value,Data,Stock,0,920,0,920,920
Net Asset Value,Data,Total,0,1023,0,1023,1023
Change in NAV,Header,Field Name,Field Value
Change in NAV,Data,Starting Value,0
Change in NAV,Data,Mark-to-Market,20
Change in NAV,Data,Deposits & Withdrawals,1000
Change in NAV,Data,Dividends,5
Change in NAV,Data,Withholding Tax,-0.75
Change in NAV,Data,Interest,0.2
Change in NAV,Data,Other Fees,-0.45
Change in NAV,Data,Commissions,-1
Change in NAV,Data,Ending Value,1023
Cash Report,Header,Currency Summary,Currency,Total,
Cash Report,Data,Starting Cash,Base Currency Summary,0,
Cash Report,Data,Deposits,Base Currency Summary,1000,
Cash Report,Data,Net Trades (Purchase),Base Currency Summary,-900,
Cash Report,Data,Commissions,Base Currency Summary,-1,
Cash Report,Data,Dividends,Base Currency Summary,5,
Cash Report,Data,Withholding Tax,Base Currency Summary,-0.75,
Cash Report,Data,Broker Interest Paid and Received,Base Currency Summary,0.2,
Cash Report,Data,Other Fees,Base Currency Summary,-0.45,
Cash Report,Data,Ending Cash,Base Currency Summary,103,
Cash Report,Data,Ending Settled Cash,Base Currency Summary,103,
Open Positions,Header,DataDiscriminator,Asset Category,Currency,Symbol,Quantity,Mult,Cost Price,Cost Basis,Close Price,Value,Unrealized P/L,Code
Open Positions,Data,Summary,Stocks,USD,TOAD,10,1,90.1,901,92,920,19,
Open Positions,Total,,Stocks,USD,,,,,901,,920,19,
Trades,Header,DataDiscriminator,Asset Category,Currency,Symbol,Date/Time,Quantity,T. Price,C. Price,Proceeds,Comm/Fee,Basis,Realized P/L,MTM P/L,Code
Trades,Data,Order,Stocks,USD,TOAD,"2026-11-05, 10:31:02",10,90,92,-900,-1,901,0,20,O
Trades,SubTotal,,Stocks,USD,TOAD,,10,,,-900,-1,901,0,20,
Deposits & Withdrawals,Header,Currency,Settle Date,Description,Amount
Deposits & Withdrawals,Data,USD,2026-11-03,Electronic Fund Transfer,1000
Deposits & Withdrawals,Data,Total,,,1000
Dividends,Header,Currency,Date,Description,Amount
Dividends,Data,USD,2026-11-20,TOAD(US0000000001) Cash Dividend USD 0.50 per Share (Ordinary Dividend),5
Dividends,Data,Total,,,5
Withholding Tax,Header,Currency,Date,Description,Amount,Code
Withholding Tax,Data,USD,2026-11-20,TOAD(US0000000001) Cash Dividend USD 0.50 per Share - US Tax,-0.75,
Withholding Tax,Data,Total,,,-0.75,
Interest,Header,Currency,Date,Description,Amount
Interest,Data,USD,2026-11-30,USD Credit Interest for Nov-2026,0.2
Interest,Data,Total,,,0.2
Fees,Header,Subtitle,Currency,Date,Description,Amount
Fees,Data,Other Fees,USD,2026-11-28,Market data fee,-0.45
Fees,Data,Total,,,,-0.45
Financial Instrument Information,Header,Asset Category,Symbol,Description,Conid,Security ID,Listing Exch,Multiplier,Type,Code
Financial Instrument Information,Data,Stocks,TOAD,TOAD WORLD EQUITY ETF,1,US0000000001,ARCA,1,ETF,
"""


def statement(body=CASH_ONLY, period="October 3, 2026 - November 30, 2026", acct="U0000001", atype="Individual", base="USD"):
    p = os.path.join(tempfile.mkdtemp(), f"{acct}_statement.csv")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(body.format(period=period, acct=acct, atype=atype, base=base))
    return p


class ReadingAStatement(unittest.TestCase):
    def test_an_account_holding_only_cash(self):
        r = ibkr.read(statement())
        self.assertEqual((r["account"], r["base"], r["kind"], r["asof"], r["nav"]),
                         ("U0000001", "USD", "Non-registered", "2026-11-30", 750.0))
        self.assertEqual(r["cash"], {"USD": 750.0})
        # the cash is the account's one holding: an account that has bought nothing is worth its cash
        self.assertEqual([(h["Symbol"], h["Security Type"], h["Market Value"]) for h in r["holdings"]],
                         [("USD", "CURRENCY", "750.00")])
        self.assertEqual(len(r["checks"]), 3)

    def test_a_move_between_brokers_is_a_transfer_not_a_deposit(self):
        acts = ibkr.read(statement())["activities"]
        self.assertEqual([(a["effective_date"], a["activity_type"], a["activity_sub_type"], a["net_cash_amount"]) for a in acts],
                         [("2026-10-03", "MoneyMovement", "TRANSFER", "250.00"), ("2026-11-04", "MoneyMovement", "TRANSFER", "500.00")])

    def test_a_full_month_lands_in_the_ledgers_shape(self):
        r = ibkr.read(statement(FULL, "November 2026"), rate=lambda cur, day: 1.40 if cur == "USD" else None)
        self.assertEqual(r["period"], {"from": "2026-11-01", "to": "2026-11-30"})
        toad = next(h for h in r["holdings"] if h["Symbol"] == "TOAD")
        self.assertEqual((toad["Security Type"], toad["Name"], toad["Quantity"], toad["Market Value"], toad["Book Value (CAD)"]),
                         ("EXCHANGE_TRADED_FUND", "TOAD WORLD EQUITY ETF", "10", "920.00", "1261.40"))
        self.assertTrue(set(toad) <= set(broker.HOLD_COLS))
        got = [(a["activity_type"], a["activity_sub_type"], a["net_cash_amount"], a["symbol"]) for a in r["activities"]]
        self.assertEqual(got, [("MoneyMovement", "EFT", "1000.00", ""), ("Trade", "BUY", "-901.00", "TOAD"),
                               ("Dividend", "", "5.00", "TOAD"), ("Tax", "", "-0.75", "TOAD"),
                               ("Fee", "Other Fees", "-0.45", ""), ("Interest", "", "0.20", "")])
        self.assertTrue(all(set(a) <= set(broker.ACT_COLS) for a in r["activities"]))

    def test_the_period_as_the_statement_prints_it(self):
        self.assertEqual(ibkr.period("October 27, 2026"), {"from": "2026-10-27", "to": "2026-10-27"})
        self.assertEqual(ibkr.period("February 2028"), {"from": "2028-02-01", "to": "2028-02-29"})
        with self.assertRaises(ParseError):
            ibkr.period("Q4 2026")

    def test_a_registered_account_is_its_kind(self):
        self.assertEqual(ibkr.read(statement(atype="Individual TFSA"))["kind"], "TFSA")


class NothingThatDoesNotAddUp(unittest.TestCase):
    def test_cash_that_does_not_add_up(self):
        with self.assertRaisesRegex(ParseError, "Cash Report"):
            ibkr.read(statement(CASH_ONLY.replace("Account Transfers,Base Currency Summary,750", "Account Transfers,Base Currency Summary,700")))

    def test_a_net_asset_value_its_changes_do_not_reach(self):
        with self.assertRaisesRegex(ParseError, "Change in NAV"):
            ibkr.read(statement(CASH_ONLY.replace("Change in NAV,Data,Deposits & Withdrawals,750", "Change in NAV,Data,Deposits & Withdrawals,75")))

    def test_positions_and_cash_that_are_not_the_net_asset_value(self):
        with self.assertRaisesRegex(ParseError, "positions and cash"):
            ibkr.read(statement(FULL.replace("Stocks,USD,TOAD,10,1,90.1,901,92,920,19", "Stocks,USD,TOAD,10,1,90.1,901,92,820,19")))

    def test_a_column_renamed_says_which(self):
        with self.assertRaisesRegex(ParseError, "'Amount'"):
            ibkr.read(statement(CASH_ONLY.replace("Settle Date,Description,Amount", "Settle Date,Description,Sum")))

    def test_two_accounts_in_one_statement(self):
        two = CASH_ONLY.replace("Account Information,Data,Account,{acct}", "Account Information,Data,Account,\"{acct}, U0000002\"")
        with self.assertRaisesRegex(ParseError, "more than one account"):
            ibkr.read(statement(two))


class Recognised(unittest.TestCase):
    def test_by_its_first_lines_never_its_name(self):
        p = statement()
        os.rename(p, p.replace("_statement", "_whatever"))
        self.assertEqual(identify.sniff_csv(p.replace("_statement", "_whatever")), "ibkr")

    def test_another_csv_is_not_one(self):
        p = os.path.join(tempfile.mkdtemp(), "x.csv")
        open(p, "w", encoding="utf-8").write("Statement,Header,Field Name,Field Value\nStatement,Data,Title,Trade Confirmation\n")
        self.assertIsNone(identify.sniff_csv(p))

    def test_its_document_is_named_by_export_not_by_into(self):
        doc = {"key": "Activity statement", "export": "ibkr", "into": "holdings_latest.csv"}
        self.assertEqual(identify.export_of(doc), "ibkr")
        self.assertEqual(identify.export_of({"key": "Holdings", "into": "holdings_latest.csv"}), "holdings")
        self.assertTrue(identify.fits(doc, statement()))
        self.assertFalse(identify.fits({"key": "Holdings", "into": "holdings_latest.csv"}, statement()))


class TwoBrokersOneLedger(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        layout.ensure(self.root)

    def rows(self, name):
        with open(layout.path(self.root, name), encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    def test_a_file_replaces_only_the_accounts_it_speaks_for(self):
        ws = [{"Account Number": "WS1", "Symbol": "XEQT", "Market Value": "100"}]
        broker.merge_holdings(self.root, ws, {"WS1"})
        ib = ibkr.read(statement())
        broker.merge_holdings(self.root, ib["holdings"], {"U0000001"})
        broker.merge_holdings(self.root, [{"Account Number": "WS1", "Symbol": "XEQT", "Market Value": "120"}], {"WS1"})
        self.assertEqual(sorted((r["Account Number"], r["Market Value"]) for r in self.rows("holdings_latest.csv")),
                         [("U0000001", "750.00"), ("WS1", "120")])

    def test_an_account_sold_down_to_nothing_leaves_no_row(self):
        broker.merge_holdings(self.root, [{"Account Number": "WS1", "Symbol": "XEQT", "Market Value": "100"}], {"WS1"})
        broker.merge_holdings(self.root, [], {"WS1"})
        self.assertEqual(self.rows("holdings_latest.csv"), [])

    def test_a_statement_that_overlaps_the_last_adds_only_what_is_new(self):
        first = ibkr.read(statement(period="October 3, 2026 - November 4, 2026"))["activities"]
        self.assertEqual(broker.merge_activities(self.root, first), 2)
        self.assertEqual(broker.merge_activities(self.root, ibkr.read(statement())["activities"]), 0)
        self.assertEqual(len(self.rows("broker_activities.csv")), 2)


class DepositsByBroker(unittest.TestCase):
    """One broker's cash account in front decides for that broker only."""

    def act(self, acct, kind, sub, amt):
        return {"account_id": acct, "account_type": kind, "activity_type": "MoneyMovement", "activity_sub_type": sub,
                "currency": "CAD", "net_cash_amount": str(amt), "effective_date": "2026-11-03"}

    def test_a_deposit_into_the_second_broker_counts_and_a_transfer_between_them_does_not(self):
        acts = [self.act("WSC", "Chequing", "EFT", 1000), self.act("WST", "TFSA", "TRANSFER", 1000),
                self.act("U0000001", "Individual", "EFT", 400), self.act("U0000001", "Individual", "TRANSFER", 250)]
        inst = {"WSC": "Wealthsimple", "WST": "Wealthsimple", "U0000001": "Interactive Brokers"}
        got = deposits.monthly(acts, [], "CAD", 1000, inst)
        self.assertEqual(got, [{"ym": "2026-11", "amt": 1400.0, "nRule": 1}])


class AddedLikeAnyBrokersAccount(unittest.TestCase):
    """The first statement of an account is not asked about: the import adds the account as a
    long-term investment, with the statement's document, and says so (2026-12-14)."""

    def folder(self, docs=()):
        root = tempfile.mkdtemp()
        p = layout.path(root, "accounts.json")
        os.makedirs(os.path.dirname(p))
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"accounts": [], "documents": list(docs)}, fh)
        os.makedirs(os.path.join(root, "inbox"))
        src = statement()
        os.rename(src, os.path.join(root, "inbox", os.path.basename(src)))
        return root, p

    def test_the_first_statement_names_no_written_document(self):
        root, _ = self.folder()
        r = identify.identify(root, os.path.join(root, "inbox", "U0000001_statement.csv"))
        self.assertEqual((r["key"], r["code"]), (None, "new_export"))
        x = add_account.export_unknown(root, add_account.jload(layout.path(root, "accounts.json"), None))
        self.assertEqual([(a["id"], a["cur"], a["balance"], a["kind"], a["inst"], a["exports"]) for a in x],
                         [("U0000001", "USD", 750.0, "Non-registered", "Interactive Brokers", ["ibkr"])])

    def test_the_import_adds_the_account_and_its_document_as_long_term_investments(self):
        import update
        root, p = self.folder()
        plan = update.Plan()
        reg = add_account.jload(p, None)
        added = update.broker_accounts(root, reg, plan)
        row = reg["accounts"][0]
        self.assertEqual(added, [row["key"]])
        self.assertEqual((row["inst"], row["id"], row["cur"], row["role"], row["src"], row["value"]),
                         ("Interactive Brokers", "U0000001", "CAD", "grow", "holdings_latest.csv", "export"))
        doc = reg["documents"][0]
        self.assertEqual((doc["key"], doc["export"], doc["into"], doc["covers"], doc["tags"]),
                         ("Activity statement", "ibkr", "holdings_latest.csv", [row["key"]], ["IBKR"]))
        self.assertEqual(plan.judged_t[0]["t"], "upd.rec.j_broker_added")
        # in memory only: the register on disk is the import's to write
        self.assertEqual(add_account.jload(p, None)["accounts"], [])
        # the file is named against the register the import will write, and that answer is not kept
        f = os.path.join(root, "inbox", "U0000001_statement.csv")
        self.assertEqual(identify.inbox(root, reg=reg)[0]["key"], "Activity statement")
        self.assertEqual(identify.identify(root, f)["code"], "new_export")

    def test_the_look_files_it_and_writes_nothing(self):
        import update
        root, p = self.folder()
        with open(layout.path(root, "profile.json"), "w", encoding="utf-8") as fh:
            json.dump({"home": "CAD"}, fh)
        r = update.run(root, write=False)
        self.assertEqual((r["unknown"], r["stopped"]), ([], []))
        self.assertTrue(any("added as a long-term investment" in j for j in r["judged"]))
        self.assertEqual(add_account.jload(p, None)["accounts"], [])

    def test_a_second_account_joins_the_one_document(self):
        import update
        doc = {"key": "Activity statement", "ep": "Interactive Brokers", "export": "ibkr", "into": "holdings_latest.csv",
               "covers": ["ib-old"], "tags": ["IBKR"]}
        root, p = self.folder([doc])
        reg = add_account.jload(p, None)
        update.broker_accounts(root, reg, update.Plan())
        self.assertEqual(len(reg["documents"]), 1)
        self.assertEqual(len(reg["documents"][0]["covers"]), 2)


class AtSetup(unittest.TestCase):
    def test_a_statement_dropped_at_setup_drafts_the_account_and_its_document(self):
        inbox = tempfile.mkdtemp()
        src = statement(atype="Individual TFSA")
        os.rename(src, os.path.join(inbox, os.path.basename(src)))
        a = propose.propose(tempfile.mkdtemp(), inbox)
        acc = next(x for x in a["accounts"] if x.get("inst") == "Interactive Brokers")
        self.assertEqual((acc["id"], acc["kind"], acc["role"]), ("U0000001", "TFSA", "grow"))
        self.assertEqual((acc["doc"]["export"], acc["doc"]["into"], acc["doc"]["tags"]), ("ibkr", "holdings_latest.csv", ["IBKR"]))


if __name__ == "__main__":
    unittest.main()
