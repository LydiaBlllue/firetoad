"""settings.py — the numbers that are the user's to choose (FINANCE.md §8e). One test per rule."""
import unittest
import _paths
import settings


def files(plan=None, flows=None, profile=None):
    return {"plan.json": dict(plan or {}), "funds.json": {"plan": {"flows": list(flows or [])}},
            "profile.json": dict(profile or {})}


class Reading(unittest.TestCase):

    def test_a_value_never_given_is_the_default(self):
        self.assertEqual(settings.value("importDay", files()), 1)
        self.assertIsNone(settings.stored("importDay", files()))

    def test_a_stored_value_wins_over_the_default(self):
        self.assertEqual(settings.value("importDay", files(profile={"importDay": 26})), 26)

    def test_a_plan_figure_is_read_from_its_flow(self):
        f = files(flows=[{"kind": "income", "amount": 4300}, {"kind": "saving", "amount": 700, "to": "broker"},
                         {"kind": "saving", "amount": 300, "to": "savings"}, {"kind": "everyday", "amount": 1500}])
        self.assertEqual([settings.value(k, f) for k in ("takeHome", "invest", "everyday")], [4300, 700, 1500])

    def test_a_flow_with_no_amount_is_not_set_not_zero(self):
        self.assertIsNone(settings.value("everyday", files(flows=[{"kind": "everyday", "amount": None}])))

    def test_a_flow_that_starts_at_fire_is_not_this_months_figure(self):
        f = files(flows=[{"kind": "income", "amount": 900, "starts": "fire"}])
        self.assertIsNone(settings.stored("takeHome", f))

    def test_a_figure_made_of_several_flows_is_locked(self):
        f = files(flows=[{"kind": "income", "amount": 2000}, {"kind": "income", "amount": 500}])
        self.assertEqual(settings.locked("takeHome", f), "several")
        self.assertEqual(settings.value("takeHome", f), 2500)
        with self.assertRaises(ValueError):
            settings.write("takeHome", 3000, f, "2026-01-02")


class Checking(unittest.TestCase):

    def test_money_reads_the_way_it_is_typed(self):
        self.assertEqual(settings.check("planBase", "$3,600")[0], 3600)
        self.assertEqual(settings.check("everyday", 1250.5)[0], 1250.5)

    def test_money_is_never_negative_and_never_a_word(self):
        self.assertIsNone(settings.check("invest", -5)[0])
        self.assertIsNone(settings.check("invest", "a lot")[0])
        self.assertIsNone(settings.check("invest", None)[0])
        self.assertIsNone(settings.check("invest", True)[0])

    def test_the_import_day_is_a_whole_day_every_month_has(self):
        self.assertEqual(settings.check("importDay", "26")[0], 26)
        self.assertIsNone(settings.check("importDay", 29)[0])
        self.assertIsNone(settings.check("importDay", 0)[0])
        self.assertIsNone(settings.check("importDay", 5.5)[0])

    def test_an_unknown_key_is_refused(self):
        self.assertIsNone(settings.check("colour", 3)[0])


class Writing(unittest.TestCase):

    def test_a_change_lands_where_the_value_lives_and_is_dated(self):
        f = files({"planBase": 3000}, [{"kind": "everyday", "amount": 1500}], {"importDay": 1})
        self.assertEqual(settings.write("planBase", 3600, f, "2026-01-02"), ["plan.json"])
        self.assertEqual(settings.write("everyday", 1800, f, "2026-01-03"), ["funds.json", "plan.json"])
        self.assertEqual(settings.write("importDay", 26, f, "2026-01-04"), ["plan.json", "profile.json"])
        self.assertEqual(f["plan.json"]["planBase"], 3600)
        self.assertEqual(f["funds.json"]["plan"]["flows"][0]["amount"], 1800)
        self.assertEqual(f["profile.json"]["importDay"], 26)
        self.assertEqual(f["plan.json"]["changed"], {"planBase": "2026-01-02", "everyday": "2026-01-03", "importDay": "2026-01-04"})

    def test_a_first_value_makes_the_flow(self):
        f = files()
        settings.write("invest", 500, f, "2026-01-02")
        self.assertEqual(f["funds.json"]["plan"]["flows"], [{"key": "invest", "kind": "saving", "name": "Invest", "to": "broker", "amount": 500}])
        self.assertEqual(settings.value("invest", f), 500)

    def test_going_back_to_the_default_writes_the_default(self):
        f = files()
        settings.write("importDay", 26, f, "2026-01-02")
        self.assertEqual(settings.value("importDay", f), 26)
        settings.reset("importDay", f, "2026-01-03")
        self.assertEqual(settings.value("importDay", f), 1)

    def test_a_figure_with_no_default_cannot_go_back(self):
        with self.assertRaises(ValueError):
            settings.reset("planBase", files({"planBase": 3000}), "2026-01-02")


class ThePagesRows(unittest.TestCase):

    def test_every_row_of_the_table_reaches_the_page_with_its_value(self):
        f = files({"planBase": 3000, "changed": {"importDay": "2026-01-02"}}, profile={"importDay": 26})
        rows = {r["key"]: r for r in settings.rows(f)}
        self.assertEqual(set(rows), {r["key"] for r in settings.TABLE})
        self.assertEqual((rows["importDay"]["v"], rows["importDay"]["isDef"], rows["importDay"]["changed"]), (26, False, "2026-01-02"))
        self.assertEqual((rows["planBase"]["v"], rows["planBase"]["isDef"]), (3000, False))
        self.assertTrue(settings.rows(files())[0]["isDef"])

    def test_every_row_has_every_full_language_and_a_stage(self):
        # A row whose name says it all has no line under it (DESIGN.md §5b, 8): an empty `why`,
        # empty in every language, never in one only.
        import languages
        for r in settings.TABLE:
            said = {bool(r["why"].get(lang)) for lang in languages.full()}
            self.assertEqual(len(said), 1, (r["key"], "a line in some languages only"))
            for lang in languages.full():
                self.assertTrue(r["name"].get(lang), (r["key"], lang))
            self.assertIn(r["stage"], settings.STAGES)

    def test_a_row_with_no_line_keeps_its_name_in_every_language(self):
        import languages
        r = next(x for x in settings.rows(files()) if x["key"] == "invest")
        self.assertEqual(r["why"], "")
        for lang in languages.full():
            if lang != languages.BASE:
                self.assertTrue(r["translations"][lang]["n"], lang)


class ThePensions(unittest.TestCase):
    """CPP and OAS: the age each starts, then what it pays a month from then (2026-12-10)."""

    def test_none_given_is_no_amount_and_age_65(self):
        f = files()
        self.assertEqual([settings.value(k, f) for k in ("cpp", "cppFrom", "oas", "oasFrom")], [None, 65, None, 65])

    def test_an_amount_makes_the_entry_starting_at_65(self):
        f = files()
        self.assertEqual(settings.write("cpp", 850, f, "2026-12-10"), ["plan.json"])
        self.assertEqual(f["plan.json"]["retirement"]["pensions"],
                         [{"name": "CPP", "monthly": 850, "from": 65, "asof": "2026-12-10"}])
        self.assertEqual(f["plan.json"]["changed"]["cpp"], "2026-12-10")

    def test_an_age_changes_only_the_age(self):
        f = files({"retirement": {"pensions": [{"name": "OAS", "monthly": 600, "from": 65, "asof": "2026-01-01"}]}})
        settings.write("oasFrom", 70, f, "2026-12-10")
        self.assertEqual(f["plan.json"]["retirement"]["pensions"][0],
                         {"name": "OAS", "monthly": 600, "from": 70, "asof": "2026-01-01"})

    def test_a_new_amount_drops_an_old_source_label(self):
        p = {"name": "OAS", "monthly": 740, "from": 65, "source": "My Service Canada estimate",
             "translations": {"zh": {"source": "x"}, "fr": {"name": "SV", "source": "y"}}}
        f = files({"retirement": {"pensions": [p]}})
        settings.write("oas", 600, f, "2026-12-10")
        self.assertNotIn("source", p)
        self.assertEqual(p["translations"], {"zh": {}, "fr": {"name": "SV"}})

    def test_the_two_may_start_at_different_ages(self):
        f = files()
        settings.write("cppFrom", 60, f, "2026-12-10")
        settings.write("oasFrom", 70, f, "2026-12-10")
        self.assertEqual((settings.value("cppFrom", f), settings.value("oasFrom", f)), (60, 70))

    def test_an_emptied_amount_box_is_0_for_a_pension_only(self):
        # 2026-12-10: emptying the box quietly brought the old amount back; a pension of 0 is not
        # counted, so the page sends 0 for an emptied pension box, and only for those rows
        rows = {r["key"]: r for r in settings.rows(files())}
        self.assertEqual((rows["cpp"].get("empty"), rows["oas"].get("empty")), (0, 0))
        self.assertTrue(all("empty" not in rows[k] for k in ("takeHome", "invest", "everyday", "planBase")))
        f = files({"retirement": {"pensions": [{"name": "CPP", "monthly": 850, "from": 65}]}})
        settings.write("cpp", settings.check("cpp", 0)[0], f, "2026-12-10")
        self.assertEqual(settings.value("cpp", f), 0)

    def test_the_page_is_never_handed_a_stored_source(self):
        # a 1.7.x folder keeps "My Service Canada estimate" on OAS; the page names the source by
        # the pension, so PENSIONS carries no stored label to show
        import os
        import rebuild
        d = rebuild.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        oas = next(p for p in d["plan"]["retirement"]["pensions"] if p["name"] == "OAS")
        oas["source"] = "My Service Canada estimate"
        oas.setdefault("translations", {})["zh"] = {"source": "My Service Canada 估算"}
        pens = {p["k"]: p for p in rebuild.derive(d)["PENSIONS"]}
        self.assertNotIn("src", pens["OAS"])
        self.assertNotIn("src", (pens["OAS"].get("translations") or {}).get("zh") or {})

    def test_the_ages_each_pension_allows(self):
        self.assertEqual(settings.check("cppFrom", "60"), (60, None))
        self.assertIsNone(settings.check("oasFrom", "64")[0])
        self.assertIsNone(settings.check("cppFrom", "71")[0])
        self.assertIsNone(settings.check("oasFrom", "66.5")[0])


class TheCostsThatStartLater(unittest.TestCase):
    """Monthly costs that start once work stops: the committed flow with starts: fire (2026-12-10)."""

    def test_it_is_read_from_the_flow_that_starts_at_fire(self):
        f = files(flows=[{"kind": "committed", "amount": 900}, {"kind": "committed", "amount": 1400, "starts": "fire"}])
        self.assertEqual(settings.value("laterCosts", f), 1400)
        self.assertIsNone(settings.value("laterCosts", files(flows=[{"kind": "committed", "amount": 900}])))

    def test_a_first_value_makes_the_row_the_setup_makes(self):
        f = files(flows=[{"kind": "committed", "amount": 900, "key": "rent"}])
        self.assertEqual(settings.write("laterCosts", 1200, f, "2026-12-10"), ["funds.json", "plan.json"])
        later = f["funds.json"]["plan"]["flows"][-1]
        self.assertEqual((later["key"], later["starts"], later["afterFire"], later["amount"]), ("rent-after-fire", "fire", "keep", 1200))
        self.assertEqual(f["funds.json"]["plan"]["flows"][0]["amount"], 900)

    def test_a_new_value_changes_that_row_and_no_other(self):
        f = files(flows=[{"kind": "committed", "amount": 900}, {"kind": "committed", "amount": 1400, "starts": "fire"}])
        settings.write("laterCosts", 1000, f, "2026-12-10")
        self.assertEqual([r["amount"] for r in f["funds.json"]["plan"]["flows"]], [900, 1000])


class TheReturn(unittest.TestCase):

    def test_it_is_five_percent_until_the_user_says_otherwise(self):
        self.assertEqual(settings.value("growth", {"plan.json": {}}), 5)

    def test_a_half_point_is_a_legal_value_and_twelve_is_not(self):
        self.assertEqual(settings.check("growth", "6.5"), (6.5, None))
        self.assertIsNone(settings.check("growth", "12")[0])

    def test_it_lives_in_the_plan_with_its_day(self):
        f = {"plan.json": {}}
        self.assertEqual(settings.write("growth", 7, f, "2026-11-15"), ["plan.json"])
        self.assertEqual(f["plan.json"], {"growth": 7, "changed": {"growth": "2026-11-15"}})


class TakeHomeWithPay(unittest.TestCase):
    """Take-home made of each payer's pay (schema 25) is their sum; a new total from Settings is
    not, and the breakdown goes with the old total (2026-12-10)."""
    def f(self):
        return files(flows=[{"key": "pay", "kind": "income", "amount": 5800, "note": "Pay of $2,900 twice a month.",
                             "pay": [{"payer": "ACME", "every": "twice", "per": 2900, "gross": 4100, "net": 2900, "from": "typed"}]}])

    def test_a_new_total_drops_the_breakdown(self):
        fs = self.f()
        settings.write("takeHome", 6000, fs, "2026-12-10")
        row = fs["funds.json"]["plan"]["flows"][0]
        self.assertEqual(row["amount"], 6000)
        self.assertNotIn("pay", row); self.assertNotIn("note", row)

    def test_the_same_total_keeps_it(self):
        fs = self.f()
        settings.write("takeHome", 5800, fs, "2026-12-10")
        self.assertIn("pay", fs["funds.json"]["plan"]["flows"][0])


if __name__ == "__main__":
    unittest.main()
