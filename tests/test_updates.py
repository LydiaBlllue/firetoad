"""updates.py — automatic updates and counting this copy, with the network stood in for: both
are on in a new folder; updates send one question a day to GitHub; counting sends the day's count
with the version and nothing else, and one more the first time each week, month and ever, under a
User-Agent GoatCounter does not file as a bot; both off sends nothing at all; a second check the
same day sends nothing; a failure is logged and not retried that day, but a lost week or month
count goes again; every request lands in the log Settings shows.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import updates


class Net:
    """Stands in for urllib.request.urlopen: records each request, answers GitHub with `latest`."""
    def __init__(self, latest="v1.3.0", fail=()):
        self.latest, self.fail, self.calls = latest, fail, []

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.calls.append({"url": url, "ua": req.get_header("User-agent")})
        if any(f in url for f in self.fail):
            raise urllib.error.URLError("offline")
        if url.startswith(updates.LATEST):
            return io.BytesIO(json.dumps({"tag_name": self.latest, "name": "x"}).encode())
        return io.BytesIO(b"GIF89a")


def hosts(net):
    return [urllib.parse.urlparse(c["url"]).netloc for c in net.calls]


class Check(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_upd_")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def check(self, net, day="2026-11-28", version="1.2.0"):
        return updates.check(self.ws, version, opener=net, today=day)

    def paths(self, net):
        return [urllib.parse.parse_qs(urllib.parse.urlparse(c["url"]).query)["p"][0] for c in net.calls if "goatcounter" in c["url"]]

    def test_a_new_folder_updates_and_counts(self):
        net = Net()
        st = self.check(net)
        self.assertEqual(hosts(net)[0], "api.github.com")
        self.assertEqual(self.paths(net), ["app-open-1.2.0", "app-week", "app-month", "app-first"])
        self.assertTrue(st["auto"])
        self.assertTrue(st["count"])
        self.assertEqual(st["latest"], "1.3.0")
        self.assertTrue(st["newer"])

    def test_both_off_sends_nothing(self):
        updates.set_auto(self.ws, False)
        updates.set_count(self.ws, False)
        net = Net()
        st = self.check(net)
        self.assertEqual(net.calls, [])
        self.assertFalse(st["newer"])
        self.assertFalse(os.path.exists(os.path.join(self.ws, ".firetoad", "log", "updates.jsonl")))

    def test_a_count_carries_the_version_and_nothing_else(self):
        net = Net()
        self.check(net)
        for c in net.calls[1:]:
            u = urllib.parse.urlparse(c["url"])
            self.assertEqual(f"{u.scheme}://{u.netloc}{u.path}", updates.COUNT)
            q = urllib.parse.parse_qs(u.query)
            self.assertEqual(set(q), {"p", "t", "e", "rnd"})
            self.assertNotIn("b", q)                             # 1..149 is refused, 150+ is a bot
        for p in ("app-week", "app-month", "app-first"):
            self.assertNotIn("1.2.0", p)

    def test_counting_off_sends_no_count(self):
        updates.set_count(self.ws, False)
        net = Net()
        self.check(net)
        self.assertEqual(hosts(net), ["api.github.com"])

    def test_updates_off_still_counts(self):
        updates.set_auto(self.ws, False)
        net = Net()
        self.check(net)
        self.assertEqual(set(hosts(net)), {"firetoad.goatcounter.com"})

    def test_user_agent_is_not_a_bot_to_goatcounter(self):
        ua = updates.agent("1.2.0")
        self.assertGreaterEqual(len(ua), 10)
        self.assertIn(" ", ua)
        self.assertIn("/", ua)
        for lib in ("Python-urllib/", "python-requests/", "curl/", "Go-http-client/"):
            self.assertNotIn(lib, ua)
        self.assertNotRegex(ua.lower(), "bot|crawler|spider|://")
        net = Net()
        self.check(net)
        self.assertTrue(all(c["ua"] == ua for c in net.calls))

    def test_once_a_day_and_week_month_first_once_each(self):
        net = Net()
        self.check(net, day="2026-11-28")                    # a Saturday, ISO week 48
        self.check(net, day="2026-11-28")
        self.assertEqual(len(net.calls), 5)
        net = Net()
        self.check(net, day="2026-11-29")                    # same week, same month
        self.assertEqual(self.paths(net), ["app-open-1.2.0"])
        net = Net()
        self.check(net, day="2026-11-30")                    # week 49
        self.assertEqual(self.paths(net), ["app-open-1.2.0", "app-week"])
        net = Net()
        self.check(net, day="2026-12-01")                    # December
        self.assertEqual(self.paths(net), ["app-open-1.2.0", "app-month"])

    def test_a_lost_week_count_goes_again_tomorrow(self):
        self.check(Net(fail=("goatcounter",)), day="2026-11-28")
        net = Net()
        self.check(net, day="2026-11-29")
        self.assertEqual(self.paths(net), ["app-open-1.2.0", "app-week", "app-month", "app-first"])

    def test_off_and_on_again_is_not_a_new_copy(self):
        self.check(Net(), day="2026-11-28")
        updates.set_count(self.ws, False)
        updates.set_count(self.ws, True)
        net = Net()
        self.check(net, day="2026-11-29")
        self.assertNotIn("app-first", self.paths(net))

    def test_a_failure_is_logged_and_waits_for_tomorrow(self):
        net = Net(fail=("api.github.com",))
        st = self.check(net)
        self.assertIsNone(st["latest"])
        self.assertFalse(st["newer"])
        self.assertFalse([h for h in st["history"] if h["to"] == "GitHub"][0]["ok"])
        n = len(net.calls)
        self.check(net)
        self.assertEqual(len(net.calls), n)

    def test_off_hides_the_newer_version_and_what_was_downloaded(self):
        self.check(Net())
        updates.staged_result(self.ws, "1.3.0", True)
        self.assertTrue(updates.status(self.ws, "1.2.0")["staged"])
        updates.set_auto(self.ws, False)
        st = updates.status(self.ws, "1.2.0")
        self.assertFalse(st["newer"])
        self.assertFalse(st["staged"])

    def test_every_result_of_the_check_is_said(self):
        # up to date is said, with the day (2026-12-01, the owner: 「app 做了事情，用户没看到」)
        st = self.check(Net(latest="v1.2.0"), day="2026-12-01")
        self.assertEqual((st["checked"], st["reached"], st["newer"]), ("2026-12-01", True, False))
        # turned on again: no answer yet until the check runs
        updates.set_auto(self.ws, True)
        self.assertIsNone(updates.status(self.ws, "1.2.0")["reached"])
        # not reached
        st = self.check(Net(fail=("api.github.com",)), day="2026-12-01")
        self.assertIs(st["reached"], False)

    def test_a_download_that_did_not_go_through_is_said_until_one_does(self):
        self.check(Net())
        updates.staged_result(self.ws, "1.3.0", False, "the disk image did not open")
        st = updates.status(self.ws, "1.2.0")
        self.assertTrue(st["stageFailed"])
        self.assertFalse(st["staged"])
        updates.staged_result(self.ws, "1.3.0", True)
        st = updates.status(self.ws, "1.2.0")
        self.assertFalse(st["stageFailed"])
        self.assertTrue(st["staged"])

    def test_same_or_older_is_not_newer(self):
        self.assertFalse(updates.is_newer("1.2.0", "1.2.0"))
        self.assertFalse(updates.is_newer("1.1.9", "1.2.0"))
        self.assertTrue(updates.is_newer("1.10.0", "1.9.0"))
        self.assertFalse(updates.is_newer("nightly", "1.2.0"))

    def test_settings_keep_the_other_keys(self):
        p = os.path.join(self.ws, ".firetoad", "settings.json")
        os.makedirs(os.path.dirname(p))
        json.dump({"lang": "zh", "ai": {"provider": "none"}}, open(p, "w"))
        updates.set_count(self.ws, False)
        s = json.load(open(p))
        self.assertEqual(s["lang"], "zh")
        self.assertEqual(s["ai"], {"provider": "none"})
        self.assertFalse(s["updates"]["count"])


if __name__ == "__main__":
    unittest.main()


class SaidNoIn121(unittest.TestCase):
    """An owner who said no to 1.2.1's "Check for new versions" is asked once more in Settings
    (2026-12-02, the owner: 「再问一次」): both switches off, and no request of either kind, until
    they choose; one answer settles both; a 1.2.1 folder never asked, and a new one, stay on."""
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_upd121_")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def stored(self, s):
        updates._save(self.ws, s)

    def check(self, net, day="2026-12-03"):
        return updates.check(self.ws, "1.3.0", opener=net, today=day)

    def test_a_declined_folder_waits_and_sends_nothing(self):
        self.stored({"on": False, "declined": "2026-11-29"})
        net = Net()
        st = self.check(net)
        self.assertEqual(net.calls, [])
        self.assertFalse(st["auto"])
        self.assertFalse(st["count"])
        self.assertTrue(st["ask"])

    def test_a_turned_off_folder_waits_and_sends_nothing(self):
        self.stored({"on": False, "off": "2026-11-30", "since": "2026-11-29", "first": "2026-11-29"})
        net = Net()
        self.assertTrue(self.check(net)["ask"])
        self.assertEqual(net.calls, [])

    def test_nothing_is_sent_on_any_day_before_the_answer(self):
        self.stored({"on": False, "declined": "2026-11-29"})
        net = Net()
        for day in ("2026-12-03", "2026-12-04", "2027-01-01"):
            self.check(net, day)
        self.assertEqual(net.calls, [])

    def test_an_unanswered_121_folder_and_a_new_one_stay_on(self):
        for s in ({"checked": "2026-11-29"}, {}, {"on": True, "since": "2026-11-29"}):
            self.stored(s)
            st = updates.status(self.ws, "1.3.0")
            self.assertTrue(st["auto"], s)
            self.assertTrue(st["count"], s)
            self.assertFalse(st["ask"], s)

    def test_turning_one_on_settles_both_and_leaves_the_other_off(self):
        self.stored({"on": False, "declined": "2026-11-29"})
        updates.set_count(self.ws, True)
        st = updates.status(self.ws, "1.3.0")
        self.assertEqual((st["auto"], st["count"], st["ask"]), (False, True, False))
        net = Net()
        self.check(net)
        self.assertEqual(hosts(net), ["firetoad.goatcounter.com"] * len(net.calls))
        self.assertTrue(net.calls)

    def test_keep_off_settles_it_and_sends_nothing(self):
        self.stored({"on": False, "declined": "2026-11-29"})
        updates.keep_off(self.ws)
        st = updates.status(self.ws, "1.3.0")
        self.assertEqual((st["auto"], st["count"], st["ask"]), (False, False, False))
        net = Net()
        self.check(net)
        self.assertEqual(net.calls, [])
