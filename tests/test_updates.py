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
        # up to date is said, with the day (2026-12-01)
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
        json.dump({"lang": "zh", "ai": {"provider": "none"}}, open(p, "w", encoding="utf-8"))
        updates.set_count(self.ws, False)
        s = json.load(open(p, encoding="utf-8"))
        self.assertEqual(s["lang"], "zh")
        self.assertEqual(s["ai"], {"provider": "none"})
        self.assertFalse(s["updates"]["count"])



class Bug(unittest.TestCase):
    """A bug the flag shows is counted: its code and the version, under the same switch."""
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_bug_")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def sent(self, net):
        return [urllib.parse.parse_qs(urllib.parse.urlparse(c["url"]).query) for c in net.calls]

    def test_the_code_and_the_version_and_nothing_else(self):
        net = Net()
        self.assertTrue(updates.count_bug(self.ws, "1.9.0", "FT-IMPORT-KeyError", opener=net))
        q = self.sent(net)[0]
        self.assertEqual(q["p"], ["bug-FT-IMPORT-KeyError-1.9.0"])
        self.assertEqual(set(q), {"p", "t", "e", "rnd"})
        log = open(os.path.join(self.ws, ".firetoad", "log", "updates.jsonl"), encoding="utf-8").read()
        self.assertIn('"what": "bug"', log)

    def test_counting_off_counts_no_bug(self):
        updates.set_count(self.ws, False)
        net = Net()
        self.assertFalse(updates.count_bug(self.ws, "1.9.0", "FT-IMPORT-KeyError", opener=net))
        self.assertEqual(net.calls, [])

    def test_only_a_code_the_app_made(self):
        net = Net()
        for code in ("FT-IMPORT-KeyError ", "FT-IMPORT-Key/../x", "Lunch at Joe's", "", None):
            self.assertFalse(updates.count_bug(self.ws, "1.9.0", code, opener=net), code)
        self.assertFalse(updates.count_bug(self.ws, None, "FT-IMPORT-KeyError", opener=net))
        self.assertEqual(net.calls, [])

    def test_offline_counts_nothing(self):
        self.assertFalse(updates.count_bug(self.ws, "1.9.0", "FT-IMPORT-KeyError"))


if __name__ == "__main__":
    unittest.main()


BODY = ("**FIRE Toad has its own window.** Your data's shape is unchanged.\n\n"
        "- **One window**: the panel and the dashboard open in it.\n"
        "- **Today again**: the dashboard counts from today.\n\n"
        "<!-- zh -->\n**FIRE蛙 有了自己的窗口。**\n<!-- /zh -->\n\n"
        "The full list is in [CHANGELOG.md](https://github.com/lydiablllue/firetoad/blob/v1.4.1/CHANGELOG.md).\n\n"
        "**Install**: download the file for your Mac.\n\nSHA-256:\n- `FIRE-Toad.dmg`: `f4e1`\n")


class Release(Net):
    """GitHub's whole answer for the newest release: the version, its notes, the day, the page."""
    def __init__(self, latest="v1.4.1", body=BODY, **kw):
        super().__init__(latest, **kw)
        self.body = body

    def __call__(self, req, timeout=None):
        url = req.full_url
        if url.startswith(updates.LATEST) and not any(f in url for f in self.fail):
            self.calls.append({"url": url, "ua": req.get_header("User-agent")})
            return io.BytesIO(json.dumps({"tag_name": self.latest, "body": self.body, "published_at": "2026-12-08T10:00:00Z",
                                          "html_url": f"https://github.com/lydiablllue/firetoad/releases/tag/{self.latest}"}).encode())
        return super().__call__(req, timeout)


class CheckByHand(unittest.TestCase):
    """Settings › Software Update › Check for Updates (2026-12-06): up to date, a new version with what it changes, or GitHub
    not reached — each said with when it was checked; GitHub only, and never in place of the
    day's requests."""

    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_upd_")

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def test_up_to_date_is_said_with_when_it_was_checked(self):
        net = Release(latest="v1.4.0")
        st = updates.check_now(self.ws, "1.4.0", opener=net)
        self.assertEqual((st["reached"], st["newer"], st["latest"]), (True, False, "1.4.0"))
        self.assertRegex(st["checkedAt"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertNotIn("notes", st)      # nothing to show for the version already running

    def test_a_new_version_comes_with_what_it_changes(self):
        st = updates.check_now(self.ws, "1.4.0", opener=Release())
        self.assertEqual((st["reached"], st["newer"], st["latest"]), (True, True, "1.4.1"))
        self.assertTrue(st["notes"]["en"].startswith("**FIRE Toad has its own window.**"))
        self.assertIn("- **Today again**", st["notes"]["en"])
        for gone in ("The full list", "Install", "SHA-256", "<!--", "FIRE蛙"):
            self.assertNotIn(gone, st["notes"]["en"])
        self.assertEqual(st["notes"]["zh"], "**FIRE蛙 有了自己的窗口。**")
        self.assertEqual(st["published"], "2026-12-08")
        self.assertEqual(st["url"], "https://github.com/lydiablllue/firetoad/releases/tag/v1.4.1")

    def test_a_release_with_no_chinese_notes_has_none(self):
        st = updates.check_now(self.ws, "1.4.0", opener=Release(body="- One thing.\n\n**Install**: x"))
        self.assertEqual(st["notes"], {"en": "- One thing."})

    def test_a_block_in_a_language_we_do_not_have_is_left_out(self):
        body = "- One thing.\n<!-- fr -->\n- Une chose.\n<!-- /fr -->\n<!-- xx -->\n- ?\n<!-- /xx -->"
        st = updates.check_now(self.ws, "1.4.0", opener=Release(body=body))
        self.assertEqual(st["notes"], {"en": "- One thing.", "fr": "- Une chose."})

    def test_offline_is_said_and_what_was_found_before_is_kept(self):
        updates.check_now(self.ws, "1.4.0", opener=Release())
        net = Release(fail=("api.github.com",))
        st = updates.check_now(self.ws, "1.4.0", opener=net)
        self.assertIs(st["reached"], False)
        self.assertTrue(st["checkedAt"])
        self.assertEqual(st["latest"], "1.4.1")      # the last answer GitHub gave still stands
        self.assertTrue(st["newer"])
        with open(os.path.join(self.ws, ".firetoad", "log", "updates.jsonl"), encoding="utf-8") as fh:
            log = fh.read().splitlines()
        last = json.loads(log[-1])
        self.assertEqual((last["to"], last["ok"], last["how"]), ("GitHub", False, "manual"))

    def test_offline_never_raises_whatever_goes_wrong(self):
        def broken(req, timeout=None):
            raise OSError("no route to host")
        st = updates.check_now(self.ws, "1.4.0", opener=broken)
        self.assertIs(st["reached"], False)
        self.assertFalse(st["newer"])

    def test_under_firetoad_offline_nothing_is_sent(self):
        old = os.environ.get("FIRETOAD_OFFLINE")
        os.environ["FIRETOAD_OFFLINE"] = "1"
        try:
            st = updates.check_now(self.ws, "1.4.0")
        finally:
            if old is None:
                os.environ.pop("FIRETOAD_OFFLINE", None)
            else:
                os.environ["FIRETOAD_OFFLINE"] = old
        self.assertIs(st["reached"], False)
        self.assertTrue(st["checkedAt"])

    def test_it_asks_github_only_and_leaves_the_days_requests_due(self):
        net = Release()
        updates.check_now(self.ws, "1.4.0", opener=net)
        self.assertEqual(hosts(net), ["api.github.com"])
        self.assertTrue(updates.due(self.ws, "2026-12-06"))
        updates.check(self.ws, "1.4.0", opener=net, today="2026-12-06")
        self.assertIn("firetoad.goatcounter.com", hosts(net))

    def test_it_works_with_automatic_updates_off(self):
        updates.set_auto(self.ws, False)
        st = updates.check_now(self.ws, "1.4.0", opener=Release())
        self.assertFalse(st["auto"])
        self.assertTrue(st["newer"])
        # turned off again: what that check found is not said
        updates.set_auto(self.ws, False)
        st = updates.status(self.ws, "1.4.0")
        self.assertFalse(st["newer"])
        self.assertIsNone(st["checkedAt"])

    def test_it_works_in_a_folder_still_waiting_for_its_121_answer(self):
        p = os.path.join(self.ws, ".firetoad", "settings.json")
        os.makedirs(os.path.dirname(p))
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"updates": {"on": False, "declined": "2026-11-29"}}, fh)
        st = updates.check_now(self.ws, "1.4.0", opener=Release())
        self.assertTrue(st["ask"])            # still asked; checking by hand is not an answer
        self.assertTrue(st["newer"])

    def test_the_days_check_keeps_the_notes_too(self):
        st = updates.check(self.ws, "1.4.0", opener=Release(), today="2026-12-06")
        self.assertTrue(st["newer"])
        self.assertTrue(st["notes"])
        self.assertTrue(st["checkedAt"])


class SaidNoIn121(unittest.TestCase):
    """A user who said no to 1.2.1's "Check for new versions" is asked once more in Settings
    (2026-12-02, the maintainer's decision): both switches off, and no request of either kind, until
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
