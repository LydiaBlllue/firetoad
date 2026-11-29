"""updates.py — automatic updates and counting this copy, with the network stood in for:
automatic updates are on in a new folder and send one question a day to GitHub and nothing to
GoatCounter; counting is off until turned on, and then sends one count a day carrying the version
and nothing else, under a User-Agent GoatCounter does not file as a bot; both off sends nothing at
all; a second check the same day sends nothing; a failure is logged and not retried that day;
every request lands in the log Settings shows; the panel's notice and question are each said once.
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

    def test_a_new_folder_updates_and_does_not_count(self):
        net = Net()
        st = self.check(net)
        self.assertEqual(hosts(net), ["api.github.com"])
        self.assertTrue(st["auto"])
        self.assertFalse(st["count"])
        self.assertEqual(st["latest"], "1.3.0")
        self.assertTrue(st["newer"])
        self.assertFalse(st["noticed"])
        self.assertFalse(st["countAsked"])

    def test_both_off_sends_nothing(self):
        updates.set_auto(self.ws, False)
        net = Net()
        st = self.check(net)
        self.assertEqual(net.calls, [])
        self.assertFalse(st["newer"])
        self.assertFalse(os.path.exists(os.path.join(self.ws, ".firetoad", "log", "updates.jsonl")))

    def test_counting_sends_the_version_and_nothing_else(self):
        updates.set_count(self.ws, True)
        net = Net()
        self.check(net)
        self.assertEqual(hosts(net), ["api.github.com", "firetoad.goatcounter.com"])
        count = urllib.parse.urlparse(net.calls[1]["url"])
        self.assertEqual(f"{count.scheme}://{count.netloc}{count.path}", updates.COUNT)
        q = urllib.parse.parse_qs(count.query)
        self.assertEqual(set(q), {"p", "t", "e", "rnd"})
        self.assertEqual(q["p"], ["app-open-1.2.0"])
        self.assertNotIn("b", q)                                 # 1..149 is refused, 150+ is a bot

    def test_counting_without_updates(self):
        updates.set_auto(self.ws, False)
        updates.set_count(self.ws, True)
        net = Net()
        self.check(net)
        self.assertEqual(hosts(net), ["firetoad.goatcounter.com"])

    def test_user_agent_is_not_a_bot_to_goatcounter(self):
        ua = updates.agent("1.2.0")
        self.assertGreaterEqual(len(ua), 10)
        self.assertIn(" ", ua)
        self.assertIn("/", ua)
        for lib in ("Python-urllib/", "python-requests/", "curl/", "Go-http-client/"):
            self.assertNotIn(lib, ua)
        self.assertNotRegex(ua.lower(), "bot|crawler|spider|://")
        updates.set_count(self.ws, True)
        net = Net()
        self.check(net)
        self.assertTrue(all(c["ua"] == ua for c in net.calls))

    def test_once_a_day(self):
        net = Net()
        self.check(net)
        self.check(net)
        self.assertEqual(len(net.calls), 1)
        self.check(net, day="2026-11-29")
        self.assertEqual(len(net.calls), 2)

    def test_a_failure_is_logged_and_waits_for_tomorrow(self):
        net = Net(fail=("api.github.com",))
        st = self.check(net)
        self.assertIsNone(st["latest"])
        self.assertFalse(st["newer"])
        self.assertFalse(st["history"][0]["ok"])
        self.check(net)
        self.assertEqual(len(net.calls), 1)

    def test_off_hides_the_newer_version_and_what_was_downloaded(self):
        self.check(Net())
        updates.staged_result(self.ws, "1.3.0", True)
        self.assertTrue(updates.status(self.ws, "1.2.0")["staged"])
        updates.set_auto(self.ws, False)
        st = updates.status(self.ws, "1.2.0")
        self.assertFalse(st["newer"])
        self.assertFalse(st["staged"])

    def test_the_notice_and_the_question_are_each_said_once(self):
        updates.notice_seen(self.ws)
        self.assertTrue(updates.status(self.ws)["noticed"])
        self.assertFalse(updates.status(self.ws)["countAsked"])
        updates.decline_count(self.ws)
        st = updates.status(self.ws)
        self.assertTrue(st["countAsked"])
        self.assertFalse(st["count"])

    def test_turning_updates_off_counts_as_seeing_the_notice(self):
        updates.set_auto(self.ws, False)
        self.assertTrue(updates.status(self.ws)["noticed"])

    def test_same_or_older_is_not_newer(self):
        self.assertFalse(updates.is_newer("1.2.0", "1.2.0"))
        self.assertFalse(updates.is_newer("1.1.9", "1.2.0"))
        self.assertTrue(updates.is_newer("1.10.0", "1.9.0"))
        self.assertFalse(updates.is_newer("nightly", "1.2.0"))

    def test_settings_keep_the_other_keys(self):
        p = os.path.join(self.ws, ".firetoad", "settings.json")
        os.makedirs(os.path.dirname(p))
        json.dump({"lang": "zh", "ai": {"provider": "none"}}, open(p, "w"))
        updates.set_count(self.ws, True)
        s = json.load(open(p))
        self.assertEqual(s["lang"], "zh")
        self.assertEqual(s["ai"], {"provider": "none"})
        self.assertTrue(s["updates"]["count"])


if __name__ == "__main__":
    unittest.main()
