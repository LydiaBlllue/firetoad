"""trash.py — Remove, beside a file: the file leaves the app for the computer's Trash.

Until 2026-12-08 a file added by mistake had no way out from the panel: one nothing named could
be marked "not to be imported" in a dropdown and then confirmed, and it stayed in the folder,
listed apart; one the import held back (a duplicate, a month already in) had nothing beside it,
was held again by every import, and kept the app opening on the import step. The maintainer:
delete the file, keep only that, and do not make the user think of a folder. These pin it: one
way to take a file away, it is never deleted for good, only a file the user added can go, and
not while an import is reading the files.

No test here sends anything to the real Trash: host.trash is replaced (and _paths makes the
real one fail a test that reaches it), or the folder is a temporary one.
"""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.parse
from unittest import mock

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
sys.path.insert(0, os.path.join(_paths.SKILLS, "monthly-import", "scripts"))
import identify  # noqa: E402
import jlock  # noqa: E402
import server  # noqa: E402
import strings  # noqa: E402
import host  # noqa: E402
import trash  # noqa: E402

TEMPLATES = os.path.join(_paths.ROOT, "templates", "panel")


class Folder(unittest.TestCase):
    """A workspace with nothing but files the user added, and a Trash that is a folder beside it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ft_trash_")
        self.ws = os.path.join(self.tmp, "ws")
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(os.path.join(self.ws, "inbox", "sub"))
        os.makedirs(os.path.join(self.ws, "findata"))
        os.makedirs(self.bin)
        self.put("inbox/wrong.pdf")
        self.put("inbox/sub/deep.csv")
        self.put("findata/kept.csv")
        self.patch = mock.patch.object(host, "trash", side_effect=lambda path: host.into_folder(path, self.bin))
        self.moved = self.patch.start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def put(self, rel, text="x"):
        with open(os.path.join(self.ws, rel), "w", encoding="utf-8") as fh:
            fh.write(text)

    def there(self, rel):
        return os.path.exists(os.path.join(self.ws, rel))


class Moves(Folder):
    def test_the_file_leaves_inbox_and_is_in_the_trash(self):
        res = trash.run(self.ws, "wrong.pdf")
        self.assertEqual((res["rc"], res["trashed"], res["why"]), (0, True, None))
        self.assertFalse(self.there("inbox/wrong.pdf"))
        self.assertEqual(os.listdir(self.bin), ["wrong.pdf"])
        self.assertTrue(self.there("inbox/sub/deep.csv"))             # the one asked for, and no other

    def test_a_file_in_a_folder_inside_inbox(self):
        self.assertTrue(trash.run(self.ws, os.path.join("sub", "deep.csv"))["trashed"])
        self.assertFalse(self.there("inbox/sub/deep.csv"))

    def test_nothing_is_remembered_about_it(self):
        # the mark it replaced was kept by the file's hash; a file taken away leaves no trace,
        # so the same file added again is read like any other
        trash.run(self.ws, "wrong.pdf")
        self.assertFalse(self.there(".firetoad/identified.json"))

    def test_the_command_line_says_where_it_went(self):
        said = []
        with mock.patch("builtins.print", side_effect=lambda *a, **k: said.append(" ".join(map(str, a)))):
            self.assertEqual(trash.main([self.ws, "wrong.pdf"]), 0)
        self.assertIn("Trash", "\n".join(said))


class Refuses(Folder):
    def kept(self, name, why):
        res = trash.run(self.ws, name)
        self.assertEqual((res["rc"], res["trashed"], res["why"]), (1, False, why))
        self.moved.assert_not_called()
        return res

    def test_a_file_that_is_not_there(self):
        self.kept("never-added.pdf", "missing")

    def test_no_name_at_all(self):
        self.kept("", "missing")
        self.kept(None, "missing")

    def test_only_a_file_the_user_added(self):
        # a name that climbs out of inbox/ reaches nothing: the data is not this command's to move
        self.kept(os.path.join("..", "findata", "kept.csv"), "missing")
        self.kept(os.path.join(self.ws, "findata", "kept.csv"), "missing")
        self.assertTrue(self.there("findata/kept.csv"))

    def test_a_link_in_inbox_that_points_outside(self):
        os.symlink(os.path.join(self.ws, "findata", "kept.csv"), os.path.join(self.ws, "inbox", "link.csv"))
        self.kept("link.csv", "missing")
        self.assertTrue(self.there("findata/kept.csv"))

    def test_a_folder_is_not_a_file(self):
        self.kept("sub", "missing")
        self.assertTrue(self.there("inbox/sub/deep.csv"))

    def test_while_another_window_is_importing(self):
        # an import is reading the files: the lock another live process holds (jlock.py)
        with open(jlock.path(self.ws), "w", encoding="utf-8") as fh:
            json.dump({"pid": os.getppid(), "verb": "import", "since": "2026-12-08T10:00:00"}, fh)
        res = self.kept("wrong.pdf", "busy")
        self.assertEqual(res["busy"], "import")
        self.assertTrue(self.there("inbox/wrong.pdf"))


class NeverForGood(Folder):
    def test_with_no_trash_to_reach_the_file_stays(self):
        self.moved.side_effect = OSError("no Trash here")
        res = trash.run(self.ws, "wrong.pdf")
        self.assertEqual((res["rc"], res["trashed"], res["why"]), (1, False, "trash"))
        self.assertTrue(self.there("inbox/wrong.pdf"))

    def test_a_system_with_no_trash_this_can_reach_moves_nothing(self):
        self.patch.stop()
        with mock.patch.object(host.sys, "platform", "linux"), \
             mock.patch.object(host, "trash", _paths.REAL_HOST["trash"]):   # the real one, on a system it cannot serve
            self.assertEqual(trash.run(self.ws, "wrong.pdf")["why"], "trash")
        self.assertTrue(self.there("inbox/wrong.pdf"))

    def test_the_script_has_no_way_to_delete_except_after_the_move(self):
        # the one os.remove is the second half of a move (the link is made first); nothing else
        # in the script or in host.py, where the move is, takes a file away
        src = "".join(open(m.__file__, encoding="utf-8").read() for m in (trash, host))
        self.assertEqual(src.count("os.remove("), 1)
        for word in ("os.unlink(", "shutil.rmtree(", "rmdir(", "send2trash"):
            self.assertNotIn(word, src)


class AsAFolder(Folder):
    """Without PyObjC the Trash is the folder ~/.Trash, which macOS does not let a program list."""

    def test_a_second_file_of_the_same_name_gets_a_number(self):
        open(os.path.join(self.bin, "wrong.pdf"), "w", encoding="utf-8").close()
        open(os.path.join(self.bin, "wrong 2.pdf"), "w", encoding="utf-8").close()
        dest = host.into_folder(os.path.join(self.ws, "inbox", "wrong.pdf"), self.bin)
        self.assertEqual(os.path.basename(dest), "wrong 3.pdf")
        self.assertEqual(open(dest, encoding="utf-8").read(), "x")
        self.assertEqual(os.path.getsize(os.path.join(self.bin, "wrong.pdf")), 0)     # the one already there is whole

    def test_a_name_it_cannot_see_is_still_not_written_over(self):
        # what os.path.exists says of ~/.Trash is not to be trusted; the name is taken, not asked about
        open(os.path.join(self.bin, "wrong.pdf"), "w", encoding="utf-8").close()
        with mock.patch.object(host.os.path, "lexists", return_value=False), \
             mock.patch.object(host.os.path, "exists", return_value=False):
            dest = host.into_folder(os.path.join(self.ws, "inbox", "wrong.pdf"), self.bin)
        self.assertEqual(os.path.basename(dest), "wrong 2.pdf")

    def test_no_trash_folder_moves_nothing(self):
        with self.assertRaises(OSError):
            host.into_folder(os.path.join(self.ws, "inbox", "wrong.pdf"), os.path.join(self.tmp, "not-there"))
        self.assertTrue(self.there("inbox/wrong.pdf"))

    def test_a_folder_that_cannot_take_it_moves_nothing(self):
        with mock.patch.object(host.os, "link", side_effect=PermissionError("not permitted")):
            with self.assertRaises(OSError):
                host.into_folder(os.path.join(self.ws, "inbox", "wrong.pdf"), self.bin)
        self.assertTrue(self.there("inbox/wrong.pdf"))


# ---------------------------------------------------------------- the app
def started(ws, **kw):
    u = {}
    threading.Thread(target=lambda: server.serve(ws, 0, ready=lambda url, a: u.update(u=url, a=a), **kw), daemon=True).start()
    for _ in range(200):
        if "u" in u:
            break
        time.sleep(0.05)
    p = urllib.parse.urlparse(u["u"])
    return u["a"], p.hostname, p.port, p.path.rsplit("/panel", 1)[0]


class App(unittest.TestCase):
    """The demo as somebody's own workspace, served; its Trash a folder beside it."""

    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="ft_trash_app_")
        cls.ws = os.path.join(cls.base, "ws")
        cls.bin = os.path.join(cls.base, "bin")
        for d in ("findata", "dashboards", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(cls.ws, d))
        os.makedirs(os.path.join(cls.ws, "inbox"))
        os.makedirs(cls.bin)
        prof = os.path.join(cls.ws, "findata", "register", "profile.json")
        p = json.load(open(prof, encoding="utf-8")); p["demo"] = False
        json.dump(p, open(prof, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        cls.patch = mock.patch.object(host, "trash", side_effect=lambda path: host.into_folder(path, cls.bin))
        cls.patch.start()
        cls.a, cls.host, cls.port, cls.root = started(cls.ws)

    @classmethod
    def tearDownClass(cls):
        cls.a.httpd.shutdown()
        cls.patch.stop()
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        inbox = os.path.join(self.ws, "inbox")
        for n in os.listdir(inbox):
            os.remove(os.path.join(inbox, n))
        for n in os.listdir(self.bin):
            os.remove(os.path.join(self.bin, n))
        with open(os.path.join(inbox, "somebody elses.csv"), "w", encoding="utf-8") as fh:
            fh.write("not,a,statement\n1,2,3\n")
        self.a.job = None
        jlock.release(self.ws)

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection(self.host, self.port, timeout=30)
        c.request(method, self.root + path, body=json.dumps(body) if body is not None else None,
                  headers={"Content-Type": "application/json", "Origin": f"http://{self.host}:{self.port}"})
        r = c.getresponse()
        out = r.status, r.read().decode("utf-8", "replace")
        c.close()
        return out

    def inbox(self):
        return sorted(os.listdir(os.path.join(self.ws, "inbox")))


class Route(App):
    def test_remove_takes_the_file_out(self):
        st, body = self.req("POST", "/api/trash", {"file": "somebody elses.csv"})
        self.assertEqual(st, 200, body)
        j = json.loads(body)
        self.assertTrue(j["ok"])
        self.assertTrue(j["data"]["trashed"])
        self.assertEqual(self.inbox(), [])
        self.assertEqual(os.listdir(self.bin), ["somebody elses.csv"])
        self.assertIsNone(jlock.holder(self.ws))                      # the lock it took is given back

    def test_a_file_that_is_not_there_is_an_error_the_page_can_say(self):
        st, body = self.req("POST", "/api/trash", {"file": "gone already.csv"})
        self.assertEqual(st, 400, body)
        err = json.loads(body)["error"]
        self.assertEqual((err["type"], err["why"]), ("BadRequest", "missing"))
        self.assertIsNone(jlock.holder(self.ws))

    def test_no_file_named(self):
        st, body = self.req("POST", "/api/trash", {})
        self.assertEqual(st, 400, body)

    def test_not_while_the_apps_own_import_is_running(self):
        self.a.job = types.SimpleNamespace(done=threading.Event(), verb="import")
        st, body = self.req("POST", "/api/trash", {"file": "somebody elses.csv"})
        self.assertEqual(st, 409, body)
        self.assertEqual(json.loads(body)["error"]["type"], "Busy")
        self.assertEqual(self.inbox(), ["somebody elses.csv"])

    def test_not_while_another_window_holds_the_lock(self):
        with open(jlock.path(self.ws), "w", encoding="utf-8") as fh:
            json.dump({"pid": os.getppid(), "verb": "import", "since": "2026-12-08T10:00:00"}, fh)
        try:
            st, body = self.req("POST", "/api/trash", {"file": "somebody elses.csv"})
        finally:
            os.remove(jlock.path(self.ws))
        self.assertEqual(st, 409, body)
        self.assertEqual(self.inbox(), ["somebody elses.csv"])

    def test_with_no_trash_the_file_stays_and_the_page_is_told(self):
        with mock.patch.object(host, "trash", side_effect=OSError("no Trash here")):
            st, body = self.req("POST", "/api/trash", {"file": "somebody elses.csv"})
        self.assertEqual(st, 400, body)
        self.assertEqual(json.loads(body)["error"]["why"], "trash")
        self.assertEqual(self.inbox(), ["somebody elses.csv"])

    def test_the_old_ways_are_gone(self):
        # "not to be imported" was an answer of /api/identify; the folder had a button of its own
        st, body = self.req("POST", "/api/identify", {"file": "somebody elses.csv", "choice": "skip"})
        self.assertEqual(st, 400, body)
        st, _ = self.req("POST", "/api/open-inbox", {})
        self.assertEqual(st, 404)


class Page(App):
    def page(self, lang="en"):
        st, body = self.req("GET", "/panel?lang=" + lang)
        self.assertEqual(st, 200)
        return body

    def test_every_file_added_has_remove_beside_it(self):
        with open(os.path.join(self.ws, "inbox", "second.csv"), "w", encoding="utf-8") as fh:
            fh.write("a,b\n")
        page = self.page()
        for name in ("somebody elses.csv", "second.csv"):
            self.assertIn(f'aria-label="Remove {name}" class="lnk rm-file" data-file="{name}"', page)
        self.assertEqual(page.count('class="lnk rm-file"'), 2)

    def test_the_word_is_the_agreed_one(self):
        for lang, word in (("en", "Remove"), ("zh", "移除"), ("fr", "Retirer")):
            self.assertIn(f'data-file="somebody elses.csv">{word}</button>', self.page(lang))

    def test_a_file_nothing_names_is_asked_which_account_and_nothing_else(self):
        with open(os.path.join(self.ws, "inbox", "unread.pdf"), "wb") as fh:
            fh.write(b"%PDF-1.4 not a statement")                 # a PDF the statements' readers could read
        identify.inbox(self.ws)                                       # read, as the server does behind the page
        page = self.page()
        self.assertIn('class="ask" data-file="unread.pdf"', page)
        self.assertNotIn('value="skip"', page)
        self.assertNotIn("undo-skip", page)
        self.assertNotIn("openinbox", page)

    def test_a_mark_an_earlier_version_kept_no_longer_hides_the_file(self):
        # marked "not to be imported" before the update, the file is in the list again, with Remove
        identify.inbox(self.ws)
        kept = os.path.join(self.ws, ".firetoad", "identified.json")
        st = json.load(open(kept, encoding="utf-8"))
        self.assertTrue(st["files"])
        st["user"] = {h: {"skip": True} for h in st["files"]}
        json.dump(st, open(kept, "w", encoding="utf-8"))
        page = self.page()
        self.assertIn('class="lnk rm-file" data-file="somebody elses.csv"', page)

    def test_a_csv_no_document_could_read_has_no_question_only_remove(self):
        # the broker's exports were offered for any CSV, and either answer stopped the import
        # (2026-12-14): a question with no right answer is not asked
        identify.inbox(self.ws)
        page = self.page()
        self.assertIn('class="lnk rm-file" data-file="somebody elses.csv"', page)
        self.assertNotIn('class="ask" data-file="somebody elses.csv"', page)

    def test_removed_it_is_gone_from_the_page(self):
        self.req("POST", "/api/trash", {"file": "somebody elses.csv"})
        self.assertNotIn("somebody elses.csv", self.page())


class Templates(unittest.TestCase):
    """What the two pages do with the button, read from their source."""

    def test_the_panel_sends_remove_to_the_one_route(self):
        src = open(os.path.join(TEMPLATES, "panel.html"), encoding="utf-8").read()
        self.assertIn("api('POST', '/api/trash', {file: file})", src)
        self.assertIn("data-rm=", src)                                # beside every file an import did not take
        self.assertNotIn("choice: 'skip'", src)
        self.assertNotIn("/api/open-inbox", src)

    def test_the_setup_lists_each_file_with_remove(self):
        src = open(os.path.join(TEMPLATES, "setup.html"), encoding="utf-8").read()
        self.assertIn("/api/trash", src)
        for key in ("w_file_remove", "w_file_removing", "w_file_busy", "w_file_not_removed"):
            self.assertIn("W." + key, src)
            for lang in ("en", "zh", "fr"):
                self.assertTrue(strings.W[key].get(lang), (key, lang))

    def test_the_setup_says_the_same_words_as_the_panel(self):
        for key in ("file_remove", "file_removing", "file_busy", "file_not_removed"):
            self.assertEqual(strings.W["w_" + key], strings.S[key])
            self.assertIn(key, strings.js_strings("en"))


if __name__ == "__main__":
    unittest.main()


class StandIn(Folder):
    """FIRETOAD_TEST_TRASH: the selftest's folder for the Trash (2026-12-15). Every copy it starts
    inherits it, so a check's import that bins a file never reaches the computer's Trash."""

    def test_a_file_goes_to_the_folder_named_and_the_trash_is_not_asked(self):
        with mock.patch.dict(os.environ, {"FIRETOAD_TEST_TRASH": self.bin}):
            res = trash.run(self.ws, "wrong.pdf")
        self.assertTrue(res["trashed"])
        self.assertFalse(self.there("inbox/wrong.pdf"))
        self.assertEqual(os.listdir(self.bin), ["wrong.pdf"])
        self.moved.assert_not_called()

    def test_without_it_the_trash_is_asked(self):
        env = {k: v for k, v in os.environ.items() if k != "FIRETOAD_TEST_TRASH"}
        with mock.patch.dict(os.environ, env, clear=True):
            trash.run(self.ws, "wrong.pdf")
        self.moved.assert_called_once()
