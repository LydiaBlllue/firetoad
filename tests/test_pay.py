"""pay.py — how often pay arrives, and what a month of it comes to.

The setup used to take the commonest pay deposit of the newest statement, double it, and say
"arrives twice a month" as a fact (2026-12-08): twice the income for someone paid once a month,
about 8% too little for someone paid every two weeks, and no second job at all. These are the
cases that rule got wrong, and the ones the measure must not get wrong in its place.
"""
import datetime
import unittest

import _paths  # noqa: F401
import pay
import wizard


def rows(days, amount=2000.0, description="PAYROLL DEPOSIT ACME", account="chq"):
    return [{"date": d, "amount": amount, "description": description, "account": account} for d in days]


def every(start, step, n):
    d = datetime.date.fromisoformat(start)
    return [(d + datetime.timedelta(days=step * i)).isoformat() for i in range(n)]


SPAN = {"chq": ("2026-06-06", "2026-09-05")}


class Rhythm(unittest.TestCase):
    def one(self, found):
        self.assertEqual(len(found), 1)
        return found[0]

    def test_once_a_month_is_not_doubled(self):
        s = self.one(pay.sources(rows(["2026-06-30", "2026-07-31", "2026-08-31"], 5000.0), SPAN))
        self.assertEqual((s["every"], s["sure"], s["monthly"]), ("month", True, 5000))

    def test_every_two_weeks_is_twenty_six_a_year(self):
        s = self.one(pay.sources(rows(every("2026-06-12", 14, 7)), SPAN))
        self.assertEqual((s["every"], s["sure"], s["monthly"]), ("2weeks", True, 4333))

    def test_the_15th_and_the_last_day_is_twice_a_month(self):
        s = self.one(pay.sources(rows(["2026-06-15", "2026-06-30", "2026-07-15", "2026-07-31", "2026-08-14", "2026-08-31"]), SPAN))
        self.assertEqual((s["every"], s["sure"], s["monthly"]), ("twice", True, 4000))

    def test_every_week(self):
        s = self.one(pay.sources(rows(every("2026-06-12", 7, 12), 500.0), SPAN))
        self.assertEqual((s["every"], s["monthly"]), ("week", 2167))

    def test_two_deposits_a_fortnight_apart_could_be_either_and_say_so(self):
        s = self.one(pay.sources(rows(["2026-08-14", "2026-08-28"]), {"chq": ("2026-08-06", "2026-09-05")}))
        self.assertEqual((s["every"], s["sure"]), ("twice", False))

    def test_one_deposit_in_one_month_of_statements_is_once_a_month(self):
        s = self.one(pay.sources(rows(["2026-08-28"], 5000.0), {"chq": ("2026-08-06", "2026-09-05")}))
        self.assertEqual((s["every"], s["sure"], s["monthly"]), ("month", True, 5000))

    def test_one_deposit_that_nothing_followed_is_a_one_off_and_counted_in_no_month(self):
        s = self.one(pay.sources(rows(["2026-06-19"], 3000.0), SPAN))
        self.assertEqual((s["every"], s["per"], s["monthly"], s["extra"]), (None, None, None, [{"date": "2026-06-19", "amount": 3000.0}]))
        self.assertIsNone(pay.total([s]))
        self.assertEqual(pay.said([s]), "")

    def test_one_recent_deposit_in_three_months_may_be_a_job_just_begun(self):
        s = self.one(pay.sources(rows(["2026-08-28"], 5000.0), SPAN))
        self.assertEqual((s["every"], s["sure"]), ("month", False))


class Amount(unittest.TestCase):
    def test_a_bonus_is_set_aside_and_named(self):
        r = rows(["2026-06-15", "2026-06-30", "2026-07-15", "2026-07-31", "2026-08-14", "2026-08-31"], 2900.0)
        r += rows(["2026-08-21"], 8000.0)
        s, = pay.sources(r, SPAN)
        self.assertEqual((s["per"], s["every"], s["monthly"], s["extra"]), (2900.0, "twice", 5800, [{"date": "2026-08-21", "amount": 8000.0}]))

    def test_a_bonus_paid_with_the_pay_still_counts_as_a_pay_day(self):
        r = rows(["2026-06-30", "2026-08-31"], 5000.0) + rows(["2026-07-31"], 12000.0)
        s, = pay.sources(r, SPAN)
        self.assertEqual((s["per"], s["every"], s["extra"]), (5000.0, "month", [{"date": "2026-07-31", "amount": 12000.0}]))

    def test_the_usual_deposit_is_the_middle_one_not_the_commonest(self):
        self.assertEqual(pay.usual([2000, 2010, 2050, 2100, 1990])[0], 2010)

    def test_one_large_deposit_among_two_is_the_one_set_aside(self):
        self.assertEqual(pay.usual([2000, 9000]), (2000, [9000]))


class Sources(unittest.TestCase):
    def test_two_jobs_are_two_sources_and_the_month_is_their_sum(self):
        r = rows(["2026-06-15", "2026-06-30", "2026-07-15", "2026-07-31", "2026-08-14", "2026-08-31"], 2900.0, "ADP PAY/PAY")
        r += rows(every("2026-06-12", 14, 7), 1200.0, "CAFE PAYROLL 00412")
        found = pay.sources(r, SPAN)
        self.assertEqual([(s["per"], s["every"]) for s in found], [(2900.0, "twice"), (1200.0, "2weeks")])
        self.assertEqual(pay.total(found), 8400)
        self.assertEqual(pay.said(found), "Pay of $2,900 twice a month and $1,200 every two weeks.")

    def test_the_bank_word_before_a_comma_is_not_the_payer(self):
        self.assertEqual(pay.label("DirectDeposit,ADP  CANADA PAY/PAY"), "ADP CANADA PAY/PAY")
        self.assertEqual(pay.label("PAYROLL ACME, INC"), "PAYROLL ACME, INC")

    def test_a_reference_number_does_not_make_a_new_payer(self):
        r = [{"date": d, "amount": 2000.0, "description": f"PAYROLL ACME REF {n}", "account": "chq"}
             for n, d in enumerate(every("2026-06-12", 14, 7), 1001)]
        self.assertEqual(len(pay.sources(r, SPAN)), 1)

    def test_a_charge_or_a_plain_deposit_is_not_pay(self):
        r = rows(["2026-07-01"], -40.0, "PAYROLL FEE") + rows(["2026-07-02"], 300.0, "E-TRANSFER FROM A FRIEND")
        self.assertEqual(pay.sources(r, SPAN), [])
        self.assertFalse(pay.is_pay({"amount": 100.0, "description": "PAYPAL REFUND"}))


class Answer(unittest.TestCase):
    """The screen sends back each payer's deposit and how often it comes; income a month is
    their sum, worked out here."""
    def draft(self):
        found = pay.sources(rows(["2026-08-14", "2026-08-28"]), {"chq": ("2026-08-06", "2026-09-05")})
        return {"accounts": [], "plan": {"pay": found, "takeHome": pay.total(found), "takeHomeNote": pay.said(found)}}

    def test_the_screen_is_told_each_source_and_the_choices(self):
        t = wizard.screens(self.draft(), "2026-09-06")["money"]["takeHome"]
        self.assertEqual(t["suggest"], 4000)
        self.assertEqual([(x["per"], x["every"], x["sure"]) for x in t["pay"]], [(2000.0, "twice", False)])
        self.assertEqual([k for k, _ in t["often"]], ["week", "2weeks", "twice", "month"])

    def merge(self, money):
        return wizard.merge(self.draft(), {"goal": "no", "money": money}, "2026-09-06")["plan"]

    def test_how_often_as_corrected_is_what_the_amount_and_the_note_say(self):
        plan = self.merge({"takeHome": "1", "pay": [{"per": "2000", "every": "2weeks"}]})
        self.assertEqual((plan["takeHome"], plan["takeHomeNote"]), (4333, "Pay of $2,000 every two weeks."))
        self.assertNotIn("pay", plan)

    def test_a_deposit_corrected_is_in_the_sum_and_the_note(self):
        plan = self.merge({"pay": [{"per": "2,100", "every": "twice"}]})
        self.assertEqual((plan["takeHome"], plan["takeHomeNote"]), (4200, "Pay of $2,100 twice a month."))

    def test_a_payer_set_to_nothing_leaves_no_income(self):
        plan = self.merge({"pay": [{"per": "0", "every": "twice"}]})
        self.assertNotIn("takeHome", plan)

    def test_answers_with_no_pay_keep_the_amount_they_give(self):
        plan = self.merge({"takeHome": "5,250"})
        self.assertEqual(plan["takeHome"], 5250)
        self.assertNotIn("takeHomeNote", plan)


STUB = {"date": "2026-08-28", "every": "2weeks", "gross": 2800.0, "tax": 420.0, "cpp": 160.0,
        "ei": 45.0, "pension": 100.0, "other": 75.0, "net": 2000.0, "from": "stub.pdf"}


class Stub(unittest.TestCase):
    """A pay stub says what a deposit is made of and how often it comes (2026-12-10). It is tied
    to the payer whose deposit it paid — its net, to the cent, within three days of its pay date."""
    def found(self):
        return pay.sources(rows(["2026-08-14", "2026-08-28"]), {"chq": ("2026-08-06", "2026-09-05")})

    def test_a_stub_settles_how_often_the_days_could_not(self):
        x = pay.match(self.found(), [STUB])[0]
        self.assertEqual((x["every"], x["sure"], x["monthly"]), ("2weeks", True, 4333))
        self.assertEqual((x["stub"]["gross"], x["stub"]["cpp"], x["stub"]["from"]), (2800.0, 160.0, "stub.pdf"))

    def test_a_stub_of_another_amount_is_a_payer_of_its_own(self):
        out = pay.match(self.found(), [dict(STUB, net=1500.0, gross=2100.0, other=-625.0)])
        self.assertEqual(len(out), 2)
        self.assertNotIn("stub", out[0])
        self.assertEqual((out[1]["per"], out[1]["every"], out[1]["name"]), (1500.0, "2weeks", ""))

    def test_a_stub_a_week_from_the_deposit_is_not_that_deposit(self):
        out = pay.match(self.found(), [dict(STUB, date="2026-09-04")])
        self.assertEqual(len(out), 2)

    def test_gross_less_the_deductions_is_net(self):
        self.assertTrue(pay.closes(STUB))
        self.assertFalse(pay.closes(dict(STUB, net=2100.0)))
        self.assertIsNone(pay.closes(dict(STUB, pension=None)))

    def test_what_is_kept_has_the_stub_and_where_it_came_from(self):
        kept = pay.kept(pay.match(self.found(), [STUB]))
        self.assertEqual(kept, [{"payer": "PAYROLL DEPOSIT ACME", "every": "2weeks", "per": 2000.0,
                                 "gross": 2800.0, "tax": 420.0, "cpp": 160.0, "ei": 45.0, "pension": 100.0,
                                 "other": 75.0, "net": 2000.0, "from": "stub.pdf"}])


class TypedStub(Answer):
    def test_a_typed_breakdown_is_kept_with_net_worked_out(self):
        plan = self.merge({"pay": [{"per": "2000", "every": "twice", "stub": {"gross": "2,600", "cpp": "150", "tax": ""}}]})
        e = plan["payKept"][0]
        self.assertEqual((e["gross"], e["cpp"], e["tax"], e["net"], e["from"]), (2600.0, 150.0, None, 2450.0, "typed"))

    def test_no_part_typed_keeps_no_breakdown(self):
        plan = self.merge({"pay": [{"per": "2000", "every": "twice", "stub": {"gross": ""}}]})
        self.assertNotIn("gross", plan["payKept"][0])


def dep(d, amt, who="DirectDeposit,ACME PAYROLL"):
    return {"date": d, "amount": amt, "description": who}


PLAN = [{"payer": "ACME PAYROLL", "every": "2weeks", "per": 2000.0, "gross": 2800.0, "tax": 420.0, "cpp": 160.0,
         "ei": 45.0, "pension": 100.0, "other": 75.0, "net": 2000.0, "from": "stub.pdf"}]
DAYS = ["2026-09-04", "2026-09-18", "2026-10-02", "2026-10-16"]


class Drift(unittest.TestCase):
    """After the setup, pay is held to the plan each month and asked about only when it changed
    (2026-12-10, the maintainer's choice)."""
    def asks(self, amounts, plan=PLAN, days=DAYS, fresh=2, asked=()):
        rows = [dep(d, a) for d, a in zip(days, amounts)]
        return pay.drift(plan, rows, rows[-fresh:], asked)

    def test_pay_as_planned_asks_nothing(self):
        self.assertEqual(self.asks([2000, 2000, 2030, 1985]), [])

    def test_two_deposits_off_ask_whether_it_changed(self):
        q = self.asks([2000, 2000, 2100, 2100])
        self.assertEqual([(x["ask"], x["old"], x["new"]) for x in q], [("changed", 2000.0, 2100.0)])

    def test_one_deposit_off_is_not_asked(self):
        self.assertEqual(self.asks([2000, 2000, 2000, 2100]), [])

    def test_cpp_and_ei_paid_in_full_is_not_a_change(self):
        self.assertEqual(self.asks([2000, 2000, 2205, 2205]), [])      # 160 + 45
        self.assertEqual(self.asks([2000, 2000, 2045, 2045]), [])      # EI alone
        self.assertEqual(len(self.asks([2000, 2000, 2250, 2250])), 1)  # neither

    def test_a_question_asked_is_not_asked_again(self):
        q = self.asks([2000, 2000, 2100, 2100])
        self.assertEqual(self.asks([2000, 2000, 2100, 2100], asked={q[0]["key"]}), [])

    def test_a_payer_not_in_the_plan_paid_twice_is_asked(self):
        rows = [dep(d, 2000) for d in DAYS] + [dep("2026-10-03", 600, "SIDE GIG PAYROLL"), dep("2026-10-17", 600, "SIDE GIG PAYROLL")]
        q = pay.drift(PLAN, rows, rows[-2:])
        self.assertEqual([(x["ask"], x["payer"], x["new"]) for x in q], [("new", "SIDE GIG PAYROLL", 600.0)])
        self.assertEqual(pay.drift(PLAN, rows, rows[-2:], {"new|SIDE GIG PAYROLL"}), [])

    def test_two_periods_with_no_pay_ask_whether_it_stopped(self):
        rows = [dep("2026-09-04", 2000), dep("2026-09-18", 2000), {"date": "2026-10-20", "amount": -50, "description": "HYDRO"}]
        q = pay.drift(PLAN, rows, rows[-1:])
        self.assertEqual([(x["ask"], x["last"]) for x in q], [("stopped", "2026-09-18")])

    def test_answers_change_the_plan(self):
        q = self.asks([2000, 2000, 2100, 2100])[0]
        self.assertEqual(pay.apply(PLAN, q, "Once"), PLAN)
        stub = pay.apply(PLAN, q, "Stub")
        self.assertEqual(stub, [{"payer": "ACME PAYROLL", "every": "2weeks", "per": 2100.0}])
        typed = pay.apply(PLAN, q, "Typed", {"gross": 2900.0, "cpp": 165.0})
        self.assertEqual((typed[0]["per"], typed[0]["gross"], typed[0]["net"], typed[0]["from"]), (2100.0, 2900.0, 2735.0, "typed"))
        stop = {"ask": "stopped", "payer": "ACME PAYROLL"}
        self.assertEqual(pay.apply(PLAN, stop, "Stopped"), [])
        self.assertEqual(pay.apply(PLAN, {"ask": "new", "payer": "SIDE GIG PAYROLL", "new": 600.0, "every": "2weeks"}, "Stub")[1],
                         {"payer": "SIDE GIG PAYROLL", "every": "2weeks", "per": 600.0})

    def test_a_stub_that_arrives_fills_the_pay_it_paid(self):
        bare = [{"payer": "ACME PAYROLL", "every": "2weeks", "per": 2100.0}]
        got = pay.stub_for(bare, dict(STUB, net=2100.0, gross=2900.0, **{"from": "20261016_PAYSTUB_s.pdf"}))
        self.assertEqual((got[0]["gross"], got[0]["from"]), (2900.0, "20261016_PAYSTUB_s.pdf"))
        self.assertEqual(pay.stub_for(bare, STUB), bare)

    def test_a_stub_replaces_what_was_typed_and_its_month(self):
        # issue 130: "typed" stayed beside the stub's own parts, and a stub that says another rhythm
        # left the month of the old one
        typed = [{"payer": "ACME", "every": "month", "per": 2100.0, "monthly": 2100, "gross": 2900.0, "typed": True}]
        got = pay.stub_for(typed, dict(STUB, net=2100.0, gross=2950.0, every="2weeks"))[0]
        self.assertNotIn("typed", got)
        self.assertEqual((got["gross"], got["every"], got["monthly"]), (2950.0, "2weeks", 4550))

    def test_take_home_is_the_sum_of_the_pay(self):
        self.assertEqual(pay.month_of(PLAN), (4333, "Pay of $2,000 every two weeks."))


if __name__ == "__main__":
    unittest.main()
