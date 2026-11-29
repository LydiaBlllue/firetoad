"""updates.py — "Check for new versions", with the network stood in for: off means no request at
all, and off is what a folder starts as; asked once, either answer ends the asking; on, one day
sends one question to GitHub and the day's count to GoatCounter, the count carrying the version
and nothing else, under a User-Agent GoatCounter does not file as a bot, and one more count the
first time in a week, in a month and ever; a second check the same day sends nothing; a failure is logged and not retried that day; every request lands in the log
Settings shows; a newer version is said only while the check is on.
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


def paths(net):
    """The event name of every count sent, in order."""
    out = []
    for c in net.calls:
        u = urllib.parse.urlparse(c["url"])
        if f"{u.scheme}://{u.netloc}{u.path}" == updates.COUNT:
            out.append(urllib.parse.parse_qs(u.query)["p"][0])
    return out


class Check(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_upd_")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_off_by_default_and_sends_nothing(self):
        net = Net()
        st = updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(net.calls, [])
        self.assertFalse(st["on"])
        self.assertFalse(st["asked"])
        self.assertFalse(os.path.exists(os.path.join(self.ws, ".firetoad", "log", "updates.jsonl")))

    def test_not_now_is_an_answer_and_stays_off(self):
        updates.decline(self.ws)
        st = updates.status(self.ws, "1.2.0")
        self.assertTrue(st["asked"])
        self.assertFalse(st["on"])
        net = Net()
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(net.calls, [])

    def test_on_sends_one_question_and_the_days_count(self):
        updates.turn_on(self.ws)
        net = Net()
        st = updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(paths(net), ["app-open-1.2.0", "app-week", "app-month", "app-first"])
        self.assertTrue(net.calls[0]["url"].startswith(updates.LATEST))
        count = urllib.parse.urlparse(net.calls[1]["url"])
        self.assertEqual(f"{count.scheme}://{count.netloc}{count.path}", updates.COUNT)
        q = urllib.parse.parse_qs(count.query)
        self.assertEqual(set(q), {"p", "t", "e", "rnd"})        # nothing else rides along
        self.assertEqual(q["p"], ["app-open-1.2.0"])
        self.assertEqual(q["e"], ["true"])
        self.assertNotIn("b", q)                                 # 1..149 is refused, 150+ is a bot
        self.assertEqual(st["latest"], "1.3.0")
        self.assertTrue(st["newer"])
        self.assertEqual([h["what"] for h in st["history"]], ["first", "month", "week", "open", "latest"])
        for c in net.calls[2:]:                                  # the three firsts say no more than the day's
            self.assertEqual(set(urllib.parse.parse_qs(urllib.parse.urlparse(c["url"]).query)), {"p", "t", "e", "rnd"})

    def test_user_agent_is_not_a_bot_to_goatcounter(self):
        # zgo.at/isbot: under 10 characters, or no space, or no "/", is a bot; so is a client library
        ua = updates.agent("1.2.0")
        self.assertGreaterEqual(len(ua), 10)
        self.assertIn(" ", ua)
        self.assertIn("/", ua)
        for lib in ("Python-urllib/", "python-requests/", "curl/", "Go-http-client/"):
            self.assertNotIn(lib, ua)
        self.assertNotRegex(ua.lower(), "bot|crawler|spider|://")
        updates.turn_on(self.ws)
        net = Net()
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertTrue(all(c["ua"] == ua for c in net.calls))

    def test_once_a_day(self):
        updates.turn_on(self.ws)
        net = Net()
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        n = len(net.calls)
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), n)
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-29")
        self.assertEqual(paths(net)[-1:], ["app-open-1.2.0"])   # the same week and month: the day's only
        self.assertEqual(len(net.calls), n + 2)

    def test_a_week_and_a_month_are_counted_once_each(self):
        updates.turn_on(self.ws)
        net = Net()
        for day in ("2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02"):
            updates.check(self.ws, "1.2.0", opener=net, today=day)
        got = paths(net)
        self.assertEqual(got.count("app-open-1.2.0"), 5)        # every day
        self.assertEqual(got.count("app-week"), 2)              # W48, then W49 from Monday the 30th
        self.assertEqual(got.count("app-month"), 2)             # November, then December
        self.assertEqual(got.count("app-first"), 1)             # once, ever
        self.assertEqual(updates.week_of("2026-11-29"), "2026-W48")
        self.assertEqual(updates.week_of("2026-11-30"), "2026-W49")
        self.assertEqual(updates.week_of("2027-01-01"), "2026-W53")     # the ISO week's year, not the date's

    def test_a_lost_first_goes_again_with_the_next_days_check(self):
        updates.turn_on(self.ws)
        net = Net(fail=("p=app-week", "p=app-first"))
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(paths(net), ["app-open-1.2.0", "app-week", "app-month", "app-first"])
        s = updates.settings(self.ws)
        self.assertNotIn("week", s)
        self.assertNotIn("first", s)
        self.assertEqual(s["month"], "2026-11")
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 5)                     # not the same day
        net.fail = ()
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-29")
        self.assertEqual(paths(net)[4:], ["app-open-1.2.0", "app-week", "app-first"])
        self.assertEqual(updates.settings(self.ws)["first"], "2026-11-29")

    def test_off_and_on_again_is_not_a_second_new_copy(self):
        updates.turn_on(self.ws)
        updates.check(self.ws, "1.2.0", opener=Net(), today="2026-11-28")
        updates.turn_off(self.ws)
        updates.turn_on(self.ws)
        net = Net()
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(paths(net), ["app-open-1.2.0"])        # the week, the month and the first are remembered

    def test_a_failure_is_logged_and_waits_for_tomorrow(self):
        updates.turn_on(self.ws)
        net = Net(fail=("api.github.com",))
        st = updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 5)                     # the counts still go
        self.assertIsNone(st["latest"])
        self.assertFalse(st["newer"])
        self.assertFalse([h for h in st["history"] if h["to"] == "GitHub"][0]["ok"])
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 5)

    def test_off_hides_the_newer_version_and_stops_sending(self):
        updates.turn_on(self.ws)
        updates.check(self.ws, "1.2.0", opener=Net(), today="2026-11-28")
        updates.turn_off(self.ws)
        st = updates.status(self.ws, "1.2.0")
        self.assertFalse(st["newer"])
        self.assertTrue(st["asked"])
        net = Net()
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-29")
        self.assertEqual(net.calls, [])

    def test_same_or_older_is_not_newer(self):
        self.assertFalse(updates.is_newer("1.2.0", "1.2.0"))
        self.assertFalse(updates.is_newer("1.1.9", "1.2.0"))
        self.assertTrue(updates.is_newer("1.10.0", "1.9.0"))
        self.assertFalse(updates.is_newer("nightly", "1.2.0"))

    def test_settings_keep_the_other_keys(self):
        p = os.path.join(self.ws, ".firetoad", "settings.json")
        os.makedirs(os.path.dirname(p))
        json.dump({"lang": "zh", "ai": {"provider": "none"}}, open(p, "w"))
        updates.turn_on(self.ws)
        s = json.load(open(p))
        self.assertEqual(s["lang"], "zh")
        self.assertEqual(s["ai"], {"provider": "none"})
        self.assertTrue(s["updates"]["on"])


if __name__ == "__main__":
    unittest.main()
