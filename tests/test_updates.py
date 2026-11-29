"""updates.py — "Check for new versions", with the network stood in for: off means no request at
all, and off is what a folder starts as; asked once, either answer ends the asking; on, one day
sends one question to GitHub and one count to GoatCounter, the count carrying the version and
nothing else, under a User-Agent GoatCounter does not file as a bot; a second check the same day
sends nothing; a failure is logged and not retried that day; every request lands in the log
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

    def test_on_sends_one_question_and_one_count(self):
        updates.turn_on(self.ws)
        net = Net()
        st = updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 2)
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
        self.assertEqual([h["to"] for h in st["history"]], ["GoatCounter", "GitHub"])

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
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 2)
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-29")
        self.assertEqual(len(net.calls), 4)

    def test_a_failure_is_logged_and_waits_for_tomorrow(self):
        updates.turn_on(self.ws)
        net = Net(fail=("api.github.com",))
        st = updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 2)                     # the count still goes
        self.assertIsNone(st["latest"])
        self.assertFalse(st["newer"])
        self.assertFalse([h for h in st["history"] if h["to"] == "GitHub"][0]["ok"])
        updates.check(self.ws, "1.2.0", opener=net, today="2026-11-28")
        self.assertEqual(len(net.calls), 2)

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
