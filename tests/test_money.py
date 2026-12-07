"""money.py and rates.py — the home currency, the table of exchange rates, and the fetch that
fills it (schema 22). And tools/migrate_21to22.py, which folds the three old rates into it.

One rule a test: which day's rate an amount takes, which source wins a day, what a currency with
no rate gives (None, never 1), which currencies a workspace needs and from when, and what the
fetch asks the bank for. Nothing here goes online: the fetch is replaced by a stand-in.
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import _paths
import layout
import money
import rates

D = datetime.date


def table(**series):
    doc = money.empty("CAD")
    for cur, pts in series.items():
        money.add(doc, cur, pts)
    return doc


class Lookup(unittest.TestCase):
    def setUp(self):
        self.rt = money.Rates(table(USD=[["2026-12-01", 1.40, "boc"], ["2026-12-04", 1.42, "boc"]]), "CAD")

    def test_a_day_takes_the_newest_rate_on_or_before_it(self):
        self.assertEqual(self.rt.at("USD", "2026-12-03"), (1.40, "2026-12-01", "boc"))   # a weekend's Friday
        self.assertEqual(self.rt.at("USD", "2026-12-04"), (1.42, "2026-12-04", "boc"))
        self.assertEqual(self.rt.at("USD"), (1.42, "2026-12-04", "boc"))                 # no day: the newest

    def test_before_the_first_rate_there_is_none_never_one(self):
        self.assertIsNone(self.rt.at("USD", "2026-11-30"))
        self.assertIsNone(self.rt.to_home(100, "USD", "2026-11-30"))
        self.assertIsNone(self.rt.to_home(100, "EUR", "2026-12-04"))      # a currency with no rate at all

    def test_the_home_currency_is_itself(self):
        self.assertEqual(self.rt.to_home(100, "CAD", "2020-01-01"), 100)

    def test_a_table_in_another_home_currency_is_refused(self):
        with self.assertRaises(ValueError):
            money.Rates(dict(money.empty("USD"), rates={}), "CAD")


class Merge(unittest.TestCase):
    def test_on_one_day_the_banks_rate_wins_and_is_not_replaced_by_a_worse_source(self):
        doc = table(USD=[["2026-12-01", 1.41, "broker"]])
        self.assertEqual(money.add(doc, "USD", [["2026-12-01", 1.40, "boc"]]), 1)
        self.assertEqual(money.add(doc, "USD", [["2026-12-01", 1.39, "owner"]]), 0)
        self.assertEqual(doc["rates"]["USD"], [["2026-12-01", 1.40, "boc"]])

    def test_points_are_kept_in_day_order_and_the_text_is_json(self):
        doc = table(USD=[["2026-12-04", 1.42, "boc"], ["2026-12-01", 1.40, "boc"]], CNY=[["2026-12-01", 0.2, "owner"]])
        self.assertEqual([p[0] for p in doc["rates"]["USD"]], ["2026-12-01", "2026-12-04"])
        self.assertEqual(json.loads(money.dumps(doc)), doc)
        self.assertEqual(json.loads(money.dumps(money.empty("CAD")))["rates"], {})


def workspace(**files):
    """A temporary folder with findata/ files: {bare name: json object or csv text}."""
    ws = tempfile.mkdtemp()
    files.setdefault("profile.json", {"schema": 22, "home": "CAD", "owner": "T"})
    for name, body in files.items():
        p = layout.path(ws, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body if isinstance(body, str) else json.dumps(body))
    return ws


class Needed(unittest.TestCase):
    def test_a_currency_is_needed_from_a_week_before_its_first_row_and_a_balance_for_the_last_week(self):
        ws = workspace(**{"ws_activities.csv": "effective_date,currency\n2026-03-10,USD\n2026-01-05,CAD\n",
                          "banks.json": {"assets": [{"account": "x", "currency": "EUR", "balance": 1}], "debts": []}})
        self.addCleanup(shutil.rmtree, ws)
        self.assertEqual(money.needed(ws, D(2026, 12, 6)), {"USD": D(2026, 3, 3), "EUR": D(2026, 11, 29)})

    def test_the_benchmarks_currency_from_a_week_before_the_first_snapshot(self):
        ws = workspace(**{"prices.json": {"benchmark": {"symbol": "VT", "currency": "USD", "series": []}},
                          "rules.json": {"benchmark": {"symbol": "VT"}},
                          "investment_history.json": {"snapshots": [{"date": "2026-06-15"}, {"date": "2026-09-06"}]}})
        self.addCleanup(shutil.rmtree, ws)
        self.assertEqual(money.needed(ws, D(2026, 12, 6)), {"USD": D(2026, 6, 8)})

    def test_the_home_currency_is_never_needed(self):
        ws = workspace(**{"spending.csv": "date,amount,currency,category,note\n2026-01-02,5,CAD,Food,x\n"})
        self.addCleanup(shutil.rmtree, ws)
        self.assertEqual(money.needed(ws, D(2026, 12, 6)), {})


class Fetch(unittest.TestCase):
    def setUp(self):
        self.ws = workspace(**{"banks.json": {"assets": [{"account": "x", "currency": "USD", "balance": 1},
                                                         {"account": "y", "currency": "XYZ", "balance": 1}], "debts": []},
                               "rates.json": table(USD=[["2026-11-20", 1.38, "broker"]])})
        self.addCleanup(shutil.rmtree, self.ws)
        self.asked = []
        real, self.real = rates.fetch, rates.fetch
        def fake(cur, a, b, timeout):
            self.asked.append((cur, a, b))
            if cur == "XYZ":
                return None
            days = [a + datetime.timedelta(days=i) for i in range((b - a).days + 1)]
            return [[d.isoformat(), 1.42, "boc"] for d in days if d.weekday() < 5]   # business days
        rates.fetch = fake
        self.addCleanup(setattr, rates, "fetch", real)
        self.env = os.environ.pop("FIRETOAD_OFFLINE", None)
        self.addCleanup(lambda: self.env and os.environ.__setitem__("FIRETOAD_OFFLINE", self.env))

    def test_offline_asks_nothing(self):
        os.environ["FIRETOAD_OFFLINE"] = "1"
        self.assertEqual(rates.refresh(self.ws, today=D(2026, 12, 4))[2], 0)
        self.assertEqual(self.asked, [])

    def test_the_banks_first_rates_replace_the_broker_stand_in_and_a_currency_it_lacks_is_said(self):
        rc, line, n = rates.refresh(self.ws, today=D(2026, 12, 4))
        self.assertEqual((rc, n), (0, 6))                     # Nov 27 to Dec 4, six business days
        self.assertIn("XYZ", line)
        doc = money.read(self.ws)
        self.assertEqual({p[2] for p in doc["rates"]["USD"]}, {"boc"})
        self.assertEqual(doc["rates"]["USD"][-1], ["2026-12-04", 1.42, "boc"])
        self.assertEqual(doc["asof"], "2026-12-04")

    def test_a_table_brought_to_today_asks_again_only_after_it(self):
        rates.refresh(self.ws, today=D(2026, 12, 4))
        self.asked.clear()
        rates.refresh(self.ws, today=D(2026, 12, 4))
        self.assertEqual([c for c, _, _ in self.asked], ["XYZ"])          # the bank still lacks it
        self.asked.clear()
        rates.refresh(self.ws, today=D(2026, 12, 7))
        self.assertIn(("USD", D(2026, 12, 5), D(2026, 12, 7)), self.asked)


    def test_a_morning_fetch_without_todays_rate_asks_for_it_again(self):
        # the bank publishes in its afternoon: a fetch that found no rate for today leaves the
        # table brought only to yesterday, so today is asked again (found 2026-12-06, review)
        real = rates.fetch
        rates.fetch = lambda cur, a, b, t: real(cur, a, b - datetime.timedelta(days=1), t) if cur == "USD" else None
        rates.refresh(self.ws, today=D(2026, 12, 4))
        rates.fetch = real
        self.assertEqual(money.read(self.ws)["asof"], "2026-12-03")
        self.asked.clear()
        rates.refresh(self.ws, today=D(2026, 12, 4))
        self.assertIn(("USD", D(2026, 12, 4), D(2026, 12, 4)), self.asked)

    def test_the_apps_budget_stops_the_fetch_and_the_table_stays(self):
        rc, line, n = rates.refresh(self.ws, today=D(2026, 12, 4), budget=0)
        self.assertEqual((rc, n, self.asked), (1, 0, []))
        self.assertIn("stopped", line)
        self.assertIsNone(money.read(self.ws)["asof"])

    def undo_record(self):
        """An import's record of findata/ as it left it, the way update.py writes it."""
        base = os.path.join(self.ws, "findata")
        after = {}
        for d, _, fs in os.walk(base):
            for f in fs:
                after[os.path.relpath(os.path.join(d, f), base)] = rates._sha(os.path.join(d, f))
        p = os.path.join(self.ws, ".undo", "20261203-090000-000000", "undo.json")
        os.makedirs(os.path.dirname(p))
        json.dump({"moved": [], "after": after}, open(p, "w"))
        return p

    def test_a_fetch_when_the_app_opens_leaves_undo_of_the_last_import_working(self):
        p = self.undo_record()
        rates.refresh(self.ws, today=D(2026, 12, 4), keep_undo=True)
        after = json.load(open(p))["after"]
        self.assertEqual(after[os.path.relpath(layout.path(self.ws, "rates.json"), os.path.join(self.ws, "findata"))],
                         rates._sha(layout.path(self.ws, "rates.json")))

    def test_but_not_over_an_edit_of_the_owners(self):
        p = self.undo_record()
        before = json.load(open(p))["after"]
        with open(layout.path(self.ws, "rates.json"), "a") as f:
            f.write(" ")
        rates.refresh(self.ws, today=D(2026, 12, 4), keep_undo=True)
        self.assertEqual(json.load(open(p))["after"], before)


class NoRate(unittest.TestCase):
    def test_the_page_is_built_when_the_benchmarks_currency_has_no_rate(self):
        # a benchmark in a currency with no rate yet used to divide by zero (review, 2026-12-06):
        # the comparison is left out, and D9 says why
        ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ws)
        for d in ("findata", "dashboards", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(ws, d))
        doc = money.read(ws)
        doc["rates"] = {}
        money.write(ws, doc)
        p = subprocess.run([sys.executable, os.path.join(_paths.SKILLS, "update-dashboard", "scripts", "rebuild.py"), ws],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout[-800:] + p.stderr[-800:])


class Migrate21to22(unittest.TestCase):
    STEP = os.path.join(_paths.ROOT, "tools", "migrate_21to22.py")

    def migrate(self, **files):
        files["profile.json"] = {"schema": 21, "owner": "T"}
        ws = workspace(**files)
        self.addCleanup(shutil.rmtree, ws)
        p = subprocess.run([sys.executable, self.STEP, ws], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return ws

    def test_the_three_rates_become_one_table(self):
        ws = self.migrate(**{
            "fx.json": {"usd_cad": 1.37, "asof": "2026-11-02", "quality": "broker-rate",
                        "history": [{"usd_cad": 1.36, "asof": "2026-10-01"}]},
            "foreign.json": {"asof": "2026-10-15", "currency": "CNY", "cadPerUnit": 0.19, "total": 0, "accounts": []},
            "prices.json": {"asof": "2026-09-06", "source": {"benchmark": "x"}, "benchmark": {"symbol": "VT"}}})
        doc = money.read(ws)
        self.assertEqual(doc["rates"], {"USD": [["2026-10-01", 1.36, "broker"], ["2026-11-02", 1.37, "broker"]],
                                        "CNY": [["2026-10-15", 0.19, "owner"]]})
        self.assertFalse(os.path.exists(layout.path(ws, "fx.json")))
        self.assertNotIn("cadPerUnit", json.load(open(layout.path(ws, "foreign.json"))))
        self.assertFalse(os.path.exists(layout.path(ws, "fx.json")))
        prof = json.load(open(layout.path(ws, "profile.json")))
        self.assertEqual((prof["schema"], prof["home"]), (22, "CAD"))

    def test_with_the_banks_series_the_brokers_rate_is_set_aside(self):
        ws = self.migrate(**{
            "fx.json": {"usd_cad": 1.37, "asof": "2026-11-02", "history": []},
            "prices.json": {"asof": "2026-09-06", "source": {"benchmark": "x", "usdcad": "y"},
                            "benchmark": {"symbol": "VT"}, "usdcad": [["2026-09-04", 1.384]]}})
        self.assertEqual(money.read(ws)["rates"], {"USD": [["2026-09-04", 1.384, "boc"]]})
        self.assertEqual(money.read(ws)["asof"], "2026-09-06")
        pr = json.load(open(layout.path(ws, "prices.json")))
        self.assertNotIn("usdcad", pr)
        self.assertEqual(pr["source"], {"benchmark": "x"})


    def test_a_typed_rate_with_no_day_takes_the_prices_day(self):
        ws = self.migrate(**{
            "foreign.json": {"currency": "CNY", "cadPerUnit": 0.19, "total": 0, "accounts": []},
            "prices.json": {"asof": "2026-09-06", "source": {}, "benchmark": {"symbol": "VT"}}})
        self.assertEqual(money.read(ws)["rates"], {"CNY": [["2026-09-06", 0.19, "owner"]]})


if __name__ == "__main__":
    unittest.main()
