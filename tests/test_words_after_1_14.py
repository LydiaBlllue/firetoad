"""What the dashboard said that did not hold (issues 285, 286, 288, 289, 293, 294): read from the
page's own words and from what rebuild.py gives it."""
import json
import os
import re
import sys
import unittest

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
sys.path.insert(0, os.path.join(_paths.ROOT, "tools"))
import migrate_30to31  # noqa: E402
import rebuild  # noqa: E402
import strings  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
STR = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
STR = STR.get("strings", STR)


class Words(unittest.TestCase):
    def test_a_sentence_that_names_the_broker_has_a_form_for_a_user_with_none(self):
        used = set(re.findall(r'TB\("([^"]+)"', PAGE))
        self.assertTrue(used)
        for k in used:
            self.assertIn("{broker}", STR[k]["en"], k)
            for lang, say in STR[k + "_nobroker"].items():
                self.assertNotIn("{broker}", say, (k, lang))
        # and on a page such a user sees whole, no other sentence names it
        for k in STR:
            if k.split(".")[0] in ("fire", "budget", "home") and "{broker}" in str(STR[k].get("en")):
                self.assertIn(k, used)

    def test_the_missing_statements_are_after_the_day_the_others_reach(self):
        self.assertIn("after {date}", STR["shell.month_missing_item_to"]["en"])
        self.assertIn("après", STR["shell.month_missing_item_to"]["fr"])

    def test_a_space_after_the_account_in_chinese(self):
        self.assertTrue(strings.S["qs_statement"]["zh"].startswith("{doc} 缺少"))


class Built(unittest.TestCase):
    def setUp(self):
        self.d = rebuild.load(_paths.ROOT)

    def test_no_broker_is_no_name(self):
        accs = self.d["accounts"]["accounts"]
        brokers = [a for a in accs if a.get("value") == "export"]
        for a in brokers:
            a["role"] = "set-aside"
        self.assertEqual(rebuild.derive(self.d)["BROKER"], brokers[0]["inst"])      # still the one who holds it
        for a in brokers:
            a["value"] = "typed"
        self.assertEqual(rebuild.derive(self.d)["BROKER"], "")

    def test_the_last_import_of_a_day_comes_first(self):
        recs = self.d["imports"]["imports"]
        last = max(r["date"] for r in recs)
        recs += [{"date": last, "changed": [], "files": [n]} for n in ("second", "third")]
        self.assertEqual([r["files"] for r in rebuild.derive(self.d)["IMPORTS"][:2]], [["third"], ["second"]])


if __name__ == "__main__":
    unittest.main()
