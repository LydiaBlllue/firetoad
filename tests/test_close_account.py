"""close_account.py — say an account is closed, or open it again (FINANCE.md §8a).

Run against a copy of the demo's data: what it says before writing (the net worth with the account
out of it, from the page's own sums), what it refuses and why, and that closing writes one thing,
`closed` on the row, which a reopen takes away. The rebuild and the checks after a write are other
scripts' and are not run here.
"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import sys

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "fetch-statements", "scripts"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
import check_data
import close_account as C
import identify
import layout
import money
import status
import update
import usual
import rebuild


class Demo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-close-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))

    def reg(self):
        return json.load(open(layout.path(self.tmp, "accounts.json"), encoding="utf-8"))

    def row(self, key):
        return next(a for a in self.reg()["accounts"] if a["key"] == key)

    def write(self, key, **kw):
        # the rebuild and the money check after a write are subprocesses of other scripts
        done = mock.Mock(stdout="", stderr="", returncode=0)
        with mock.patch.object(C.subprocess, "run", return_value=done), \
                mock.patch.object(C.jlock, "held_by_other", return_value=None):
            return C.run(self.tmp, key, write=True, **kw)


class Says(Demo):
    def test_closing_a_card_that_owes_raises_net_worth_by_what_it_owed(self):
        r = C.run(self.tmp, "bmo-mc-5518")
        self.assertEqual(r["rc"], 0)
        self.assertFalse(r["written"])
        self.assertEqual(r["balance"], self.row("bmo-mc-5518")["balance"])
        self.assertLess(r["balance"], 0)
        self.assertEqual(r["delta"], round(r["netAfter"] - r["netBefore"], 2))
        self.assertAlmostEqual(r["delta"], -r["balance"], delta=1)      # the page rounds net worth to the dollar
        self.assertIsNone(self.row("bmo-mc-5518").get("closed"))         # said, not written

    def test_the_day_defaults_to_today_as_the_workspace_tells_it(self):
        r = C.run(self.tmp, "bmo-mc-5518")
        self.assertEqual(r["closed"], C.clock(self.tmp)[0].isoformat())


class Refuses(Demo):
    def code(self, key, **kw):
        r = C.run(self.tmp, key, **kw)
        self.assertEqual(r["rc"], 1)
        self.assertFalse(r["written"])
        return r

    def test_an_account_the_register_does_not_have(self):
        self.assertEqual(self.code("nope")["refused"], "unknown")

    def test_a_day_that_is_not_one_or_has_not_come(self):
        self.assertEqual(self.code("bmo-mc-5518", date="2026-13-40")["refused"], "date")
        self.assertEqual(self.code("bmo-mc-5518", date="2999-01-01")["refused"], "future")

    def test_a_day_before_the_accounts_own_newest_data(self):
        self.assertEqual(self.code("bmo-mc-5518", date="2026-01-01")["refused"], "early")

    def test_an_account_a_plan_line_saves_into(self):
        r = self.code("bmo-sav-9032")
        self.assertEqual(r["refused"], "tied")
        self.assertEqual([t["kind"] for t in r["tied"]], ["flow"])

    def test_reopening_one_that_is_not_closed(self):
        self.assertEqual(self.code("bmo-mc-5518", reopen=True)["refused"], "open")


class Writes(Demo):
    def test_closing_writes_the_day_and_nothing_else_and_reopening_takes_it_away(self):
        before = self.row("bmo-mc-5518")
        r = self.write("bmo-mc-5518")
        self.assertTrue(r["written"])
        after = self.row("bmo-mc-5518")
        self.assertEqual(after.pop("closed"), r["closed"])
        self.assertEqual(after, before)                                   # the balance stays, as the record
        self.assertEqual(C.run(self.tmp, "bmo-mc-5518")["refused"], "closed")
        r2 = self.write("bmo-mc-5518", reopen=True)
        self.assertEqual((r2["was"], r2["closed"]), (r["closed"], None))
        self.assertEqual(self.row("bmo-mc-5518"), before)

    def test_a_closed_card_is_in_no_total_and_holds_nothing_back(self):
        out0 = rebuild.derive(rebuild.load(self.tmp))
        r = self.write("bmo-mc-5518")
        out1 = rebuild.derive(rebuild.load(self.tmp))
        self.assertEqual(out1["INVEST"]["netWorth"], r["netAfter"])
        self.assertIn("MC", out0["STMT_END"])
        self.assertNotIn("MC", out1["STMT_END"])
        self.assertGreater(usual.cov_end(out1["STMT_END"]), usual.cov_end(out0["STMT_END"]))
        # and the page is told which document ended, so its own readers of "still owed" pass it
        self.assertEqual((out0["DOC_ENDED"], out1["DOC_ENDED"]), ({}, {"MasterCard 5518": ""}))

    def test_a_document_with_a_last_month_ends_there_and_its_account_stays_in_every_total(self):
        """`until` on a document (a card replaced, its account still there): the same answer the
        closed card gets for what is asked, and none of it for what is counted."""
        out0 = rebuild.derive(rebuild.load(self.tmp))
        last = out0["STMT_END"]["MC"][:7]                       # the month of the card's newest statement

        def until(month):
            reg = self.reg()
            next(d for d in reg["documents"] if d["key"] == "MasterCard 5518")["until"] = month
            json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
            return rebuild.derive(rebuild.load(self.tmp))

        out1 = until(last)                                      # its last statement is in
        self.assertEqual(out1["DOC_ENDED"], {"MasterCard 5518": last})
        self.assertNotIn("MC", out1["STMT_END"])                # holds nothing back
        self.assertGreater(usual.cov_end(out1["STMT_END"]), usual.cov_end(out0["STMT_END"]))
        self.assertEqual(out1["INVEST"]["netWorth"], out0["INVEST"]["netWorth"])      # what it owes still counts
        asked = [d["key"] for b in status.run(self.tmp)["statements"] for d in b["docs"]]
        self.assertNotIn("MasterCard 5518", asked)
        out2 = until(usual.ym_shift(last, 1))                   # one more month is owed, and is not in
        self.assertEqual(out2["STMT_END"].get("MC"), out0["STMT_END"]["MC"])          # so it still holds "complete to" back

    def test_its_statement_is_no_longer_asked_for(self):
        asked = lambda: [d["key"] for b in status.run(self.tmp)["statements"] for d in b["docs"]]
        self.assertIn("MasterCard 5518", asked())
        self.write("bmo-mc-5518")
        self.assertNotIn("MasterCard 5518", asked())


class Abroad(Demo):
    """Money held abroad (foreign.json) is one figure net worth adds whole. A closed account there
    has to leave that figure too: until 2026-12-07 it left only the items, the two cuts of net
    worth stopped agreeing, and the rebuild refused (or, beside another account abroad, went on
    counting it and said closing changed nothing)."""

    def abroad(self, *rows):
        """Accounts abroad in US dollars, each (key, institution, [(name, type, value), ...])."""
        day = C.clock(self.tmp)[0].isoformat()
        flat = [{"inst": inst, "name": n, "type": t, "value": v} for _, inst, items in rows for n, t, v in items]
        total = round(sum(x["value"] for x in flat), 2)
        cash = round(sum(x["value"] for x in flat if x["type"] == "cash"), 2)
        json.dump({"asof": day, "currency": "USD", "symbol": "US$", "label": "Abroad", "total": total, "accounts": flat,
                   "summary": {"cash": cash, "invested": round(total - cash, 2), "cash_share_pct": round(cash / total * 100, 1)}},
                  open(layout.path(self.tmp, "foreign.json"), "w", encoding="utf-8"), indent=2)
        reg = self.reg()
        for key, inst, items in rows:
            reg["accounts"].append({"key": key, "inst": inst, "name": inst + " abroad", "kind": "Savings", "id": "\u2014", "cur": "USD",
                                    "src": "foreign.json", "side": "asset", "role": "buffer", "reach": "abroad", "value": "statement",
                                    "balance": round(sum(v for _, _, v in items), 2), "asof": day})
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        return money.load(self.tmp).rate("USD", day)

    def page_net_worth(self):
        out = rebuild.derive(rebuild.load(self.tmp))                      # raises when the two cuts disagree
        return out["INVEST"]["netWorth"] + out["FOREIGN"]["inHome"], out

    def test_closing_the_only_account_abroad_rebuilds_and_takes_it_out_of_net_worth(self):
        rate = self.abroad(("usd-a", "Bank A", [("Cash A", "cash", 1000.0)]))
        before, out0 = self.page_net_worth()
        self.assertEqual(out0["FOREIGN"]["inHome"], round(1000 * rate))
        look = C.run(self.tmp, "usd-a")
        self.assertEqual((look["rc"], look["cur"]), (0, "USD"))
        self.assertEqual(look["netBefore"], before)
        self.assertEqual(look["delta"], -round(1000 * rate))             # said before anything is written
        self.assertTrue(self.write("usd-a")["written"])
        after, out1 = self.page_net_worth()                               # the rebuild this used to refuse
        self.assertEqual(after, before - round(1000 * rate))
        self.assertEqual((out1["FOREIGN"]["total"], out1["FOREIGN"]["inHome"], out1["FOREIGN"]["rows"]), (0, 0, []))
        self.assertEqual(check_data.foreign_in_home(self.tmp), 0)         # what D11 holds the page to
        # the file and the register keep what it held, as the record
        self.assertEqual(json.load(open(layout.path(self.tmp, "foreign.json"), encoding="utf-8"))["total"], 1000.0)
        self.assertEqual(self.row("usd-a")["balance"], 1000.0)

    def test_one_of_two_accounts_abroad_closed_leaves_the_other(self):
        rate = self.abroad(("usd-a", "Bank A", [("Cash A", "cash", 1000.0)]),
                           ("usd-b", "Bank B", [("Fund B", "equity_fund", 2000.0), ("Cash B", "cash", 500.0)]))
        before, _ = self.page_net_worth()
        look = C.run(self.tmp, "usd-a")
        self.assertAlmostEqual(look["delta"], -1000 * rate, delta=1)      # each figure is rounded to the dollar once
        self.write("usd-a")
        after, out = self.page_net_worth()
        self.assertEqual(after, look["netAfter"])
        self.assertEqual(out["FOREIGN"]["total"], 2500.0)
        self.assertEqual(out["FOREIGN"]["inHome"], round(2500 * rate))
        self.assertEqual({r["inst"] for r in out["FOREIGN"]["rows"]}, {"Bank B"})
        self.assertEqual([f["name"] for f in out["FGN"]["funds"]], ["Fund B"])
        self.assertEqual(out["FGN"]["cash"], 500.0)
        self.assertEqual(check_data.foreign_in_home(self.tmp), out["FOREIGN"]["inHome"])
        back = C.run(self.tmp, "usd-a", reopen=True)                      # and opening it again brings it back
        self.assertEqual(back["netAfter"], before)

    def test_an_account_that_names_no_currency_is_in_the_home_currency(self):
        reg = self.reg()
        next(a for a in reg["accounts"] if a["key"] == "bmo-mc-5518").pop("cur", None)
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        home = json.load(open(layout.path(self.tmp, "profile.json"), encoding="utf-8"))["home"]
        self.assertEqual(C.run(self.tmp, "bmo-mc-5518")["cur"], home)


class Broker(Demo):
    def shut(self, key, day):
        reg = self.reg()
        next(a for a in reg["accounts"] if a["key"] == key)["closed"] = day
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    def test_the_demos_broker_account_can_be_closed_on_the_day_of_its_own_newest_data(self):
        """The demo's clock is its newest bank fact; its broker export is dated a day later. The
        range a closing day may lie in ended before it began, and the account could not be closed."""
        today, asof = C.clock(self.tmp)[0].isoformat(), self.row("ws-tfsa")["asof"]
        self.assertGreater(asof, today)                                   # the demo's own quirk
        r = C.run(self.tmp, "ws-tfsa")
        self.assertEqual((r["rc"], r["refused"]), (0, None))
        self.assertEqual((r["closed"], r["earliest"], r["today"]), (asof, asof, asof))
        self.assertAlmostEqual(r["delta"], -self.row("ws-tfsa")["balance"], delta=1)
        self.assertEqual(C.run(self.tmp, "ws-tfsa", date="2099-01-01")["refused"], "future")

    def test_reopening_a_broker_account_says_what_it_brings_back(self):
        """Its positions were dropped as the files were read, so the look before a reopen compared
        net worth without it to net worth without it: +0.00 for an account worth 68,670."""
        open_nw = C.net_worth(rebuild.load(self.tmp))
        self.shut("ws-tfsa", self.row("ws-tfsa")["asof"])
        r = C.run(self.tmp, "ws-tfsa", reopen=True)
        self.assertEqual(r["rc"], 0)
        self.assertEqual(r["netAfter"], open_nw)
        self.assertAlmostEqual(r["delta"], self.row("ws-tfsa")["balance"], delta=1)
        self.assertGreater(r["delta"], 0)

    def test_a_closed_account_is_not_the_one_pay_lands_in(self):
        """The bank side's date is read off the account pay lands in. A closed one reports nothing
        further, and its last date would have aged for good."""
        out0 = rebuild.derive(rebuild.load(self.tmp))
        self.assertEqual(out0["INVEST"]["banksAsof"], self.row("bmo-chq-4471")["asof"])
        self.shut("bmo-chq-4471", self.row("bmo-chq-4471")["asof"])
        reg = self.reg()
        self.assertIsNone(rebuild.derive(rebuild.load(self.tmp))["INVEST"]["banksAsof"])
        next(a for a in reg["accounts"] if a["key"] == "bmo-sav-9032")["feeds"] = "Income, Cash flow"
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        self.assertEqual(rebuild.derive(rebuild.load(self.tmp))["INVEST"]["banksAsof"], self.row("bmo-sav-9032")["asof"])


class Honest(Demo):
    """What follows a write is asked whether it finished."""

    def write_with(self, **rcs):
        def fake(cmd, **kw):
            name = os.path.basename(cmd[1])
            rc = rcs.get(name.split(".")[0], 0)
            return mock.Mock(stdout="", stderr=f"{name}: it broke\n" if rc else "", returncode=rc)
        with mock.patch.object(C.subprocess, "run", side_effect=fake), \
                mock.patch.object(C.jlock, "held_by_other", return_value=None):
            return C.run(self.tmp, "bmo-mc-5518", write=True)

    def test_a_rebuild_that_finished_is_said_so(self):
        r = self.write_with()
        self.assertEqual((r["rc"], r["written"], r["rebuilt"], r["findings"]), (0, True, True, []))
        self.assertIn("  written; the page is rebuilt.", r["lines"])

    def test_a_rebuild_that_failed_is_not_called_rebuilt(self):
        r = self.write_with(rebuild=1)
        self.assertEqual((r["rc"], r["written"], r["rebuilt"]), (2, True, False))
        self.assertEqual(r["findings"], ["\u2717 the rebuild failed: rebuild.py: it broke"])
        self.assertFalse(any("the page is rebuilt" in l for l in r["lines"]))
        self.assertTrue(any("NOT rebuilt" in l for l in r["lines"]))

    def test_a_check_that_did_not_finish_is_a_finding(self):
        r = self.write_with(check_data=1)
        self.assertEqual((r["rc"], r["rebuilt"]), (2, True))
        self.assertEqual(r["findings"], ["\u2717 check_data.py did not finish: check_data.py: it broke"])

    def test_sums_that_would_not_add_up_are_a_refusal_not_a_crash(self):
        with mock.patch.object(C.rebuild, "derive", side_effect=SystemExit("the two cuts must agree")):
            r = C.run(self.tmp, "bmo-mc-5518")
        self.assertEqual((r["rc"], r["refused"], r["written"]), (1, "sums", False))
        self.assertIn("the two cuts must agree", r["why"])
        self.assertIsNone(self.row("bmo-mc-5518").get("closed"))


class Exports(Demo):
    """A broker's export covers every account at once. One dated after an account was closed that
    still shows it at work is held and asked about, like a statement that runs past the closing
    day; until 2026-12-07 its positions were left out of every total without a word."""

    def shut(self, key, day):
        reg = self.reg()
        next(a for a in reg["accounts"] if a["key"] == key)["closed"] = day
        json.dump(reg, open(layout.path(self.tmp, "accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    def drop(self, name, keep=lambda r: True):
        src = layout.path(self.tmp, "holdings_latest.csv" if name.startswith("holdings") else "ws_activities.csv")
        rows = [l for i, l in enumerate(open(src, encoding="utf-8").read().splitlines()) if i == 0 or keep(l)]
        open(os.path.join(self.tmp, "inbox", name), "w", encoding="utf-8").write("\n".join(rows) + "\n")

    def held(self):
        r = update.run(self.tmp)                                          # a look: nothing is written
        return [t for t in (r.get("held") or [])], "\n".join(r["lines"])

    def test_a_holdings_export_that_still_shows_a_closed_account_holding_something_is_held(self):
        tfsa = self.row("ws-tfsa")
        self.shut("ws-tfsa", tfsa["asof"])
        self.drop("holdings-report-2026-09-20.csv")
        _, said = self.held()
        self.assertIn(f"TFSA was closed on {tfsa['asof']}, and this export runs to 2026-09-20", said)
        self.assertIn("held in inbox/", said)

    def test_set_aside_the_held_export_is_left_and_not_asked_about_again(self):
        # the panel's second button on the held file (POST /api/identify, "skip"): until 2026-12-07
        # the answer was kept and not followed, because the file names its own document
        tfsa = self.row("ws-tfsa")
        self.shut("ws-tfsa", tfsa["asof"])
        self.drop("holdings-report-2026-09-20.csv")
        self.assertEqual([h[0] for h in self.held()[0]], ["holdings-report-2026-09-20.csv"])
        self.assertTrue(identify.choose(self.tmp, "holdings-report-2026-09-20.csv", "skip")["skip"])
        r = update.run(self.tmp)
        self.assertEqual((r.get("held") or [], r.get("skipped")), ([], ["holdings-report-2026-09-20.csv"]))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "inbox", "holdings-report-2026-09-20.csv")))
        identify.choose(self.tmp, "holdings-report-2026-09-20.csv", "ask")              # taken back, it is asked about again
        self.assertEqual([h[0] for h in self.held()[0]], ["holdings-report-2026-09-20.csv"])

    def test_an_export_that_no_longer_lists_the_closed_account_goes_in(self):
        tfsa = self.row("ws-tfsa")
        self.shut("ws-tfsa", tfsa["asof"])
        self.drop("holdings-report-2026-09-20.csv", keep=lambda l: tfsa["id"] not in l)
        _, said = self.held()
        self.assertNotIn("was closed on", said)
        self.assertIn("holdings-report-2026-09-20.csv  \u2192  archive/", said)     # planned, not held

    def test_the_result_counts_the_files_it_files_and_not_a_held_one(self):
        # `filed` is the number the panel's heading says ("Import 1 file"): a file held back is not in it
        tfsa = self.row("ws-tfsa")
        self.shut("ws-tfsa", tfsa["asof"])
        self.drop("holdings-report-2026-09-20.csv")
        r = update.run(self.tmp)
        self.assertEqual((r.get("filed"), len(r.get("held") or [])), (0, 1))
        self.drop("holdings-report-2026-09-20.csv", keep=lambda l: tfsa["id"] not in l)
        r = update.run(self.tmp)
        self.assertEqual((r.get("filed"), len(r.get("held") or [])), (1, 0))

    def test_activities_up_to_the_closing_day_are_history_and_later_ones_are_asked_about(self):
        tfsa = self.row("ws-tfsa")
        self.shut("ws-tfsa", "2026-12-31")                                # after every activity on file
        self.drop("activities-export-2026-09-20.csv")
        self.assertNotIn("was closed on", self.held()[1])
        self.shut("ws-tfsa", "2026-03-31")                                # the export has TFSA rows after it
        _, said = self.held()
        self.assertIn("TFSA was closed on 2026-03-31, and this export runs to", said)


if __name__ == "__main__":
    unittest.main()
