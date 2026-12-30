"""tracked.py — a gain is told only for accounts with a cost on file (schema 29, FINANCE.md §7a).

An account with a typed balance counted as a gain of its whole balance on Returns, and as a leap over
the benchmark after the next import (issue 255). Run against a copy of the demo's data: the account
is typed at setup or added later, an update is recorded, a holdings file takes the account over, it
is closed, removed, or given another purpose; at every step the gain is the measured accounts' own.
"""
import csv
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
import datetime
from unittest import mock

import _paths
sys.path.insert(0, os.path.join(_paths.SKILLS, "setup", "scripts"))
import check_data  # noqa: E402
import layout  # noqa: E402
import rebuild  # noqa: E402
import scaffold  # noqa: E402
import tracked  # noqa: E402
import typed_account  # noqa: E402
import update  # noqa: E402
import wizard  # noqa: E402

_spec = importlib.util.spec_from_file_location("migrate_28to29", os.path.join(_paths.ROOT, "tools", "migrate_28to29.py"))
migrate = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(migrate)

FILE = tracked.FILE


def acct(key, **kw):
    return {"key": key, "id": key.upper(), "role": "grow", "src": FILE, **kw}


def snap(day, **accounts):
    return {"date": day, "measured": sum(v or 0 for v in accounts.values()), "accounts": accounts}


class Flows(unittest.TestCase):
    """What counts as money in and out between two updates."""
    A, B = "2026-01-10", "2026-02-10"
    ACCTS = [acct("a"), acct("b")]

    def flows(self, was, now, *moves, accts=None):
        return tracked.flows([snap(self.A, **was), snap(self.B, **now)], moves, accts or self.ACCTS)

    def test_the_rows_of_an_account_in_both(self):
        self.assertEqual(self.flows({"a": 100}, {"a": 160}, ("2026-01-10", "A", 9), ("2026-01-20", "A", 50),
                                    ("2026-02-10", "A", -5), ("2026-02-11", "A", 7)),
                         [["2026-01-20", 50], ["2026-02-10", -5]])

    def test_one_that_joined_is_its_value_and_its_own_rows_are_not_counted_again(self):
        self.assertEqual(self.flows({"a": 100}, {"a": 100, "b": 25}, ("2026-01-20", "B", 20)), [["2026-02-10", 25]])

    def test_one_that_left_is_its_value_out(self):
        self.assertEqual(self.flows({"a": 100, "b": 25}, {"a": 100}, ("2026-01-20", "B", -30)), [["2026-01-11", -25]])

    def test_one_that_left_with_no_value_kept_is_its_own_rows(self):
        self.assertEqual(self.flows({"a": None, "b": None}, {"a": 100}, ("2026-01-20", "B", -30)), [["2026-01-20", -30]])

    def test_a_deposit_to_an_account_not_measured_is_not_counted(self):
        # its file brought its history with it: none of it is money the measured accounts were given
        self.assertEqual(self.flows({"a": 100}, {"a": 100}, ("2026-01-20", "B", 20), ("2026-01-21", "Z", 5)), [])


class Usable(unittest.TestCase):
    def test_what_cannot_be_told_what_measured_nothing_and_a_copy_are_left_out(self):
        rows = [snap("2026-03-01", a=5), {"date": "2026-01-01", "measured": None}, snap("2026-02-01"),
                snap("2026-04-01", a=5), snap("2026-05-01", a=6)]
        self.assertEqual([h["date"] for h in tracked.usable(rows)], ["2026-03-01", "2026-05-01"])

    def test_only_an_update_that_measured_the_same_accounts_is_compared(self):
        now = {"a": 1.0, "b": 2.0}
        self.assertTrue(tracked.comparable(snap("2026-01-01", a=None, b=None), now))
        self.assertFalse(tracked.comparable(snap("2026-01-01", a=3), now))
        self.assertFalse(tracked.comparable({"date": "2026-01-01", "measured": None}, now))


class Demo(unittest.TestCase):
    TYPED = 25000

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-tracked-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        self.was = self.out()

    def path(self, name):
        return layout.path(self.tmp, name)

    def read(self, name):
        with open(self.path(name), encoding="utf-8") as f:
            return json.load(f)

    def write(self, name, obj):
        with open(self.path(name), "w", encoding="utf-8") as f:
            json.dump(obj, f)

    def out(self):
        return rebuild.derive(rebuild.load(self.tmp))

    def change(self, key, **kw):
        reg = self.read("accounts.json")
        next(a for a in reg["accounts"] if a["key"] == key).update(kw)
        self.write("accounts.json", reg)

    def type_it(self):
        with _paths.after_write(), mock.patch.object(typed_account.jlock, "held_by_other", return_value=None):
            return typed_account.add(self.tmp, "Questrade", "My TFSA", "TFSA", balance=str(self.TYPED), write=True)["key"]

    def positions(self, factor=1.0, more=()):
        """A new holdings file: every position worth `factor` times what it was, and `more` rows."""
        with open(self.path(FILE), encoding="utf-8") as f:
            rd = csv.DictReader(f); cols, rows = rd.fieldnames, list(rd)
        for r in rows:
            if r.get("Market Value"):
                r["Market Value"] = str(round(float(r["Market Value"]) * factor, 2))
        with open(self.path(FILE), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows + [{**dict.fromkeys(cols, ""), **m} for m in more])

    def update(self, day):
        """The update of `day` recorded, as an import records it (update.py write_history)."""
        reg = self.read("accounts.json")
        for a in reg["accounts"]:
            if a.get("src") == FILE and not a.get("closed"):
                a["asof"] = day
        self.write("accounts.json", reg)
        out = self.out()
        ws = types.SimpleNamespace(fd=self.path, accounts=reg["accounts"], today=datetime.date.fromisoformat(day))
        update.write_history(ws, out)
        return self.out()

    def attach(self, key, value, cost):
        """A holdings file with the typed account in it, and the register's row its own from now on."""
        self.change(key, src=FILE, id="QT1", value="export", balance=value)
        self.positions(more=[{"Account Number": "QT1", "Symbol": "XEQT", "Name": "Fund", "Quantity": "1", "Security Type": "EQUITY",
                              "Market Value": str(value), "Market Value Currency": "CAD", "Book Value (CAD)": str(cost)}])

    def gain(self, out):
        return out["BOOKV"]["mv"] - out["BOOKV"]["bv"]

    def ahead(self, out):
        return out["PERF"]["end"] - out["PERF"]["shadow"]

    def d11(self, out):
        """D11 against this page, as the checker reads it."""
        dash = os.path.join(self.tmp, "dashboards"); os.makedirs(dash, exist_ok=True)
        with open(os.path.join(dash, "finance_dashboard.html"), "w", encoding="utf-8") as f:
            f.write("".join(f"let {k} = {json.dumps(out[k])};\n" for k in ("INVEST", "FOREIGN")))
        return [(f[0], f[2]) for f in check_data.check(self.tmp) if f[1] == "D11"]


class ATypedAccount(Demo):
    def same_returns(self, out):
        self.assertEqual(self.gain(out), self.gain(self.was))
        self.assertEqual(out["INVEST"]["dryPct"], self.was["INVEST"]["dryPct"])

    def test_right_after_it_is_added(self):
        self.type_it()
        out = self.out()
        self.same_returns(out)
        self.assertEqual(out["PERF"], self.was["PERF"])
        self.assertEqual(out["BOOKV"]["without"], ["My TFSA"])
        # and it still counts everywhere it did
        self.assertEqual(out["INVEST"]["portfolio"] - self.was["INVEST"]["portfolio"], self.TYPED)
        self.assertEqual(out["INVEST"]["netWorth"] - self.was["INVEST"]["netWorth"], self.TYPED)
        self.assertGreater(out["FIRE"]["pct"], self.was["FIRE"]["pct"])
        self.assertEqual([m for sev, m in self.d11(out) if sev == "ERROR"], [])

    def test_a_page_that_disagrees_with_the_last_update_is_still_found(self):
        h = self.read("investment_history.json")
        h["snapshots"][-1]["measured"] += 500
        self.write("investment_history.json", h)
        self.assertTrue([m for sev, m in self.d11(self.out()) if sev == "ERROR" and "measured" in m])

    def test_one_typed_at_setup_is_treated_the_same(self):
        a = wizard.merge({"accounts": []}, {"added": [{"inst": "Questrade", "name": "My TFSA", "kind": "TFSA",
                                                       "role": None, "balance": str(self.TYPED)}]}, "2026-01-02")
        built = scaffold.build({**a, "user": "—"}, "2026-01-02")
        reg = self.read("accounts.json")
        reg["accounts"] += json.loads(built[layout.rel("accounts.json")])["accounts"]
        self.write("accounts.json", reg)
        out = self.out()
        self.same_returns(out)
        self.assertEqual(out["BOOKV"]["without"], ["My TFSA"])

    def test_after_the_next_two_imports(self):
        self.type_it()
        for day in ("2026-10-06", "2026-11-06"):
            self.positions(1.01)
            out = self.update(day)
        self.assertEqual(out["PERF"]["end"], round(90000 * 1.01 * 1.01))
        self.assertEqual(out["PERF"]["put"], self.was["PERF"]["put"])
        self.assertTrue(out["HIST"][-2]["same"])
        self.assertAlmostEqual(out["HIST"][-1]["measured"] - out["HIST"][-2]["measured"], 909, delta=1)
        # FIRE's own line goes on with the whole portfolio
        self.assertEqual(out["PORT_HISTORY"][-1]["v"], out["INVEST"]["portfolio"])
        self.assertEqual([m for sev, m in self.d11(out) if sev == "ERROR"], [])

    def test_a_file_takes_it_over_without_a_gain(self):
        key = self.type_it()
        before = self.update("2026-10-06")
        self.attach(key, 26000, 21000)
        out = self.update("2026-11-06")
        self.assertEqual(out["BOOKV"]["without"], [])
        self.assertEqual(self.gain(out) - self.gain(before), 26000 - 21000)      # its real one, from its cost
        self.assertEqual(out["PERF"]["end"], 116000)
        self.assertEqual(out["PERF"]["put"] - self.was["PERF"]["put"], 26000)     # money in, not a gain
        self.assertAlmostEqual(self.ahead(out), self.ahead(self.was), delta=1)
        self.assertFalse(out["HIST"][-2]["same"])                                 # no "since the last update"
        self.positions(1.01)
        self.assertTrue(self.update("2026-12-06")["HIST"][-2]["same"])

    def test_a_file_of_the_day_of_the_last_update_takes_it_over_without_a_gain(self):
        # the last snapshot is written again: the one before it names its accounts, so it still joins
        self.attach(self.type_it(), 26000, 21000)
        out = self.update("2026-09-06")
        self.assertEqual(out["PERF"]["put"] - self.was["PERF"]["put"], 26000)
        self.assertAlmostEqual(self.ahead(out), self.ahead(self.was), delta=1)

    def test_closed_or_removed_leaves_returns_as_they_were(self):
        key = self.type_it()
        self.change(key, closed="2026-09-07")
        out = self.out()
        self.same_returns(out)
        self.assertEqual((out["PERF"], out["BOOKV"]), (self.was["PERF"], self.was["BOOKV"]))
        self.change(key, closed=None)
        with _paths.after_write(), mock.patch.object(typed_account.jlock, "held_by_other", return_value=None):
            self.assertTrue(typed_account.remove(self.tmp, key, write=True)["written"])
        self.assertEqual(self.out()["BOOKV"], self.was["BOOKV"])


class AMeasuredAccountLeaves(Demo):
    def leaves(self, **kw):
        self.change("ws-rrsp", **kw)
        out = self.out()
        self.assertFalse(out["HIST"][-2]["same"])
        found = self.d11(out)                                                     # issue 156: a note, not an error
        self.assertEqual([m for sev, m in found if sev == "ERROR"], [])
        self.assertTrue([m for sev, m in found if "are not those of the last update" in m])
        out = self.update("2026-10-06")
        self.assertAlmostEqual(out["PERF"]["put"] - self.was["PERF"]["put"], -21330, delta=1)
        # what is left did not move since: the only difference is the benchmark's own day
        self.assertAlmostEqual(self.ahead(out) - self.ahead(self.was), 0, delta=300)

    def test_closed(self):
        self.leaves(closed="2026-09-20")

    def test_its_purpose_changed(self):
        self.leaves(role="set-aside")


class ABenchmarkWithTooFewUpdates(Demo):
    def test_it_says_how_many_there_are(self):
        h = self.read("investment_history.json")
        h["snapshots"] = [{**s, "measured": None} for s in h["snapshots"][:-1]] + h["snapshots"][-1:]
        self.write("investment_history.json", h)
        self.assertEqual(self.out()["PERF"], {"symbol": "VT", "have": 1})
        self.positions(1.01)
        self.assertIn("path", self.update("2026-10-06")["PERF"])


class TheMigration(Demo):
    """28 → 29: what each older snapshot measured, or that it cannot be told."""
    def at_28(self, more=0):
        """The folder as 28 left it: the total alone, `more` of it in a typed account."""
        h = self.read("investment_history.json")
        for s in h["snapshots"]:
            s.pop("measured"); s.pop("accounts", None)
            s["cadInv"] = round(s["cadInv"] + more, 2)
            s["dryPct"] = round(s["dry"] / s["cadInv"] * 1000) / 10
        self.write("investment_history.json", h)
        self.write("profile.json", {**self.read("profile.json"), "schema": 28})
        return [s["cadInv"] for s in h["snapshots"]]

    def run_it(self):
        with mock.patch.object(migrate, "print", create=True):
            self.assertEqual(migrate.main(["", self.tmp]), 0)
        # the later steps change nothing here: the demo's folder is read as the tool builds it now
        self.write("profile.json", {**self.read("profile.json"), "schema": rebuild.SCHEMA})
        return self.read("investment_history.json")["snapshots"]

    def test_every_account_was_in_a_file(self):
        self.at_28()
        self.run_it()
        out = self.out()
        self.assertEqual((out["PERF"], out["HIST"]), (self.was["PERF"], self.was["HIST"]))

    def test_with_a_typed_account_the_newest_is_measured_and_the_older_cannot_be_told(self):
        self.type_it()
        whole = self.at_28(more=self.TYPED)
        snaps = self.run_it()
        self.assertEqual([s["cadInv"] for s in snaps], whole)                     # FIRE's line is untouched
        self.assertEqual({s["measured"] for s in snaps[:-1]}, {None})
        self.assertEqual((snaps[-1]["measured"], snaps[-1]["accounts"], snaps[-1]["dryPct"]),
                         (90000.0, {"ws-tfsa": 68670.0, "ws-rrsp": 21330.0}, 16.6))
        out = self.out()
        self.assertEqual(out["PERF"]["have"], 1)
        self.assertEqual([m for sev, m in self.d11(out) if sev == "ERROR"], [])
        self.positions(1.01)
        self.assertEqual(self.update("2026-10-06")["PERF"]["start"], 90000)       # one import and it starts again

    def test_a_purpose_changed_since_leaves_out_the_snapshots_before_it(self):
        self.at_28()
        self.change("ws-rrsp", roleChanged="2026-07-20")
        self.assertEqual([s["date"] for s in self.run_it() if s["measured"] is None][-1], "2026-07-06")
        self.assertFalse([a for a in self.read("accounts.json")["accounts"] if "roleChanged" in a])

    def test_an_account_closed_since_is_still_in_the_snapshots_of_its_time(self):
        self.at_28()
        self.change("ws-rrsp", closed="2026-09-07")
        snaps = self.run_it()
        self.assertIn("ws-rrsp", snaps[0]["accounts"])
        self.assertEqual(snaps[-1]["accounts"]["ws-rrsp"], 21330.0)

    def test_a_holdings_file_of_another_day_measures_nothing(self):
        self.at_28()
        self.change("ws-tfsa", asof="2026-09-20")
        self.assertEqual(self.run_it()[-1]["accounts"], {"ws-tfsa": None, "ws-rrsp": None})

    def test_a_second_run_changes_nothing(self):
        self.at_28()
        self.assertEqual(self.run_it(), self.run_it())


if __name__ == "__main__":
    unittest.main()
