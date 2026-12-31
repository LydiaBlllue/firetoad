"""The month's import is one page (2026-12-30, the maintainer; DESIGN.md 6a): a list, a bank a
block, its files under its accounts; the check says beside each file what it adds or why it cannot
be imported; Import is the one button; and what was imported, and what is left, is said in place
of the list. No question about a category is asked there, and the import leaves them open.

What the page does in a browser is walked by the selftest (panel_words_check, panel_stays_check).
"""
import json
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import _paths
import _month
import identify
import layout
import panel
import server
import strings
import update

PAGE = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
GAP = {"id": "SAV:2026-06-06", "from": "2026-06-06", "to": "2026-07-05"}
TWO = dict(_month.NOTHING, statements=[
    {"bank": "BMO", "state": "todo", "docs": [
        {"key": "Chequing 4471", "shown": "Primary Chequing ·4471", "missing": ["2026-10", "2026-11"], "gaps": [], "accounts": ["chq"]},
        {"key": "Savings 9032", "shown": "Savings ·9032", "missing": [], "gaps": [GAP], "accounts": ["sav"]}]},
    {"bank": "Tangerine", "state": "ok", "docs": [{"key": "Savings 1", "shown": "Savings ·0001", "missing": [], "gaps": []}]}])
REG = {"accounts": [{"key": "chq", "inst": "BMO", "name": "Primary Chequing", "id": "4471", "kind": "Chequing"},
                    {"key": "sav", "inst": "BMO", "name": "Savings", "id": "9032", "kind": "Savings"}],
       "documents": [{"key": "Chequing 4471", "ep": "BMO", "covers": ["chq"], "parser": "bmo_banking"},
                     {"key": "Savings 9032", "ep": "BMO", "covers": ["sav"], "parser": "bmo_banking"},
                     {"key": "Pay stub", "ep": "Pay stub", "covers": [], "parser": "paystub"}]}


def read_as(name, key=None, code=None, pending=False, **more):
    """What the folder's reading says of one file (identify.inbox)."""
    doc = next((d for d in REG["documents"] if d["key"] == key), None)
    return {"name": name, "path": "/nowhere/" + name, "doc": doc, "key": key, "label": key, "code": code, "kind": "pdf",
            "pending": pending, "end": "2026-10-05", **more}


class Page(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="ft_month_")
        self.addCleanup(shutil.rmtree, self.root, True)
        layout.ensure(self.root)
        with open(layout.path(self.root, "accounts.json"), "w", encoding="utf-8") as fh:
            json.dump(REG, fh)

    def month(self, *inbox, **kw):
        with mock.patch.object(identify, "inbox", return_value=list(inbox)):
            return _month.month(self.root, **kw)


class TheList(Page):

    def test_each_bank_is_a_block_with_its_own_way_to_add_files(self):
        h = self.month(st=TWO)
        self.assertEqual(re.findall(r'<section class="bank" data-bank="([^"]*)" data-takes', h), ["BMO", "Tangerine"])
        self.assertEqual(re.findall(r'data-add="([^"]*)"', h), ["BMO", "Tangerine", "", ""])     # and two at the foot
        for word in ("+ 添加工资单", "+ 添加其他银行或券商", "从银行下载文件，然后拖到对应银行，或点「添加文件」。"):
            self.assertIn(word, h)

    def test_a_bank_with_nothing_missing_is_one_line(self):
        h = self.month(st=TWO)
        block = h[h.index('data-bank="Tangerine"'):].split("</section>")[0]
        self.assertIn("已是最新", block)
        self.assertNotIn("<li", block)
        self.assertNotIn("Savings ·0001", block)

    def test_only_a_stretch_with_no_statement_can_be_said_not_to_be_had(self):
        q = {"items": [{"kind": "statement", "key": "g:SAV:2026-06-06"}]}
        h = self.month(st=TWO, q=q)
        self.assertEqual(re.findall(r'data-none="([^"]*)"', h), ["g:SAV:2026-06-06"])
        self.assertIn("无法获取", h)
        self.assertNotIn("data-none", self.month(st=TWO))         # no question open: nothing to settle

    def test_with_no_file_there_is_no_import_button(self):
        self.assertNotIn('id="go"', self.month(st=TWO))
        self.assertIn('data-look="0"', self.month(st=TWO))

    def test_nothing_missing_says_when_the_import_comes_next(self):
        self.assertIn("下次导入日：1月1日", self.month())


class TheFiles(Page):

    def test_a_file_is_under_its_account_and_says_it_is_being_checked(self):
        h = self.month(read_as("oct.pdf", "Chequing 4471"), st=TWO)
        li = h[h.index("Primary Chequing"):].split("</li>")[0]
        self.assertIn("oct.pdf", li)
        self.assertIn("正在检查", li)
        self.assertIn('data-look="1"', h)
        self.assertRegex(h, r'id="go"[^>]* disabled>导入 1 份文件<')

    def test_the_check_says_beside_each_file_what_it_adds_or_why_not(self):
        look = {"filed": 1, "held": [["sep.pdf", "x"]], "held_t": [{"t": "h_total"}], "per": {"oct.pdf": {"n": 12, "kind": "entries"}}}
        with mock.patch.object(panel, "held_said", return_value="余额不连续"):
            h = self.month(read_as("oct.pdf", "Chequing 4471"), read_as("sep.pdf", "Savings 9032"), st=TWO, look=look)
        self.assertIn("待入账 12 笔", _month.row(h, "oct.pdf"))
        self.assertIn("无法导入：余额不连续", _month.row(h, "sep.pdf"))
        self.assertRegex(h, r'id="go"[^>]*>导入 1 份文件<')        # the check's count: the file held is not promised
        self.assertNotRegex(h, r'id="go"[^>]* disabled')
        self.assertIn('data-look="0"', h)

    def test_a_file_added_under_another_bank_says_where_it_went(self):
        f = read_as("oct.pdf", "Chequing 4471")
        self.assertIn("从 Wealthsimple 入口添加，已归入 BMO", self.month(f, st=TWO, via={"oct.pdf": "Wealthsimple"}))
        self.assertNotIn("入口添加", self.month(f, st=TWO, via={"oct.pdf": "BMO"}))
        self.assertNotIn("入口添加", self.month(f, st=TWO, via={"oct.pdf": ""}))

    def test_a_missing_balance_is_asked_beside_its_file_and_the_rest_go_on(self):
        look = {"filed": 1, "held": [["cash.csv", "x"]], "per": {"oct.pdf": {"n": 3, "kind": "entries"}},
                "held_t": [{"t": "h_needs_balance", "accts": ["Savings ·9032"], "asks": [{"key": "sav", "acct": "Savings ·9032"}]}]}
        h = self.month(read_as("oct.pdf", "Chequing 4471"), read_as("cash.csv", "Savings 9032"), st=TWO, look=look)
        self.assertIn('data-key="sav"', _month.row(h, "cash.csv"))
        self.assertNotIn("bal-ask", _month.row(h, "oct.pdf"))
        self.assertRegex(h, r'id="go"[^>]*>导入 1 份文件<')

    def test_a_file_nothing_names_is_asked_above_the_banks(self):
        h = self.month(read_as("scan.pdf", code="unread"), st=TWO)
        self.assertLess(h.index("scan.pdf"), h.index('data-bank="BMO"'))
        self.assertIn('class="ask" data-file="scan.pdf"', h)
        self.assertNotIn('id="go"', h)

    def test_a_pay_stub_has_a_place_of_its_own_named_once(self):
        h = self.month(read_as("stub.pdf", "Pay stub"), read_as("scan.pdf", code="unread"), st=TWO)
        self.assertIn('data-bank="Pay stub"', h)
        self.assertNotIn("Pay stub Pay stub", h)

    def test_a_file_still_being_read_is_said_and_waited_for(self):
        h = self.month(read_as("new.pdf", pending=True), st=TWO)
        self.assertIn('data-pending="1"', h)
        self.assertIn("正在检查", _month.row(h, "new.pdf"))


class TheEnd(Page):
    def done(self, *inbox, st=None, **res):
        job = {"verb": "import", "write": True, "done": True, "result": {"filed": 2, "entries": 15, "written": True, **res}}
        return self.month(*inbox, st=st, job=job, done=True)

    def test_it_says_how_much_and_what_is_left(self):
        h = self.done(st=TWO)
        self.assertIn('data-check-done="short">已导入 2 份文件，共 15 笔<', h)
        self.assertIn("Primary Chequing ·4471", h)
        self.assertNotIn("Tangerine", h)                              # up to date: nothing left there
        self.assertIn("data-back", h)
        self.assertNotIn("toad", h)
        for press in ("data-add", "data-none", "rm-file", 'class="hq"', "data-takes"):
            self.assertNotIn(press, h)

    def test_a_file_not_imported_is_there_with_why(self):
        h = self.done(read_as("sep.pdf", "Savings 9032"), st=TWO, held=[["sep.pdf", "余额不连续"]], held_t=[None])
        self.assertIn("无法导入：余额不连续", _month.row(h, "sep.pdf"))

    def test_a_file_added_after_the_check_is_said_not_to_be_in_it(self):
        h = self.done(read_as("late.pdf", "Savings 9032"), st=TWO)
        self.assertIn(strings.t("zh", "im_late"), _month.row(h, "late.pdf"))

    def test_with_nothing_left_the_only_way_on_is_the_dashboard(self):
        h = self.done()
        self.assertIn('data-check-done="complete"', h)
        self.assertIn('<svg class="toad" ', h)
        self.assertNotIn("data-back", h)
        self.assertIn("data-dash>打开看板</a>", h)

    def test_no_category_is_asked_before_or_after(self):
        q = {"items": [{"kind": "merchant", "key": "m:CAFE", "facts": {"kind": "merchant", "merchant": "CAFE"}}]}
        for h in (self.month(st=TWO, q=q), self.month(st=TWO, q=q, done=True, job={"verb": "import", "write": True, "done": True, "result": {"filed": 1}})):
            self.assertNotIn("CAFE", h)
        whole = panel.render("/t/x", self.root, TWO, q, None, None, None, None, "zh")
        self.assertNotIn("CAFE", whole)
        self.assertNotIn("qdeck\"></div>", whole)


class TheServer(unittest.TestCase):

    def app(self):
        app = server.App(tempfile.mkdtemp(prefix="ft_month_"))
        self.addCleanup(shutil.rmtree, app.root, True)
        return app

    def test_an_import_answers_nothing(self):
        # the questions it leaves are the dashboard's: it carries no answer and confirms none
        app = self.app()
        with mock.patch.object(server.App, "start_job", side_effect=lambda verb, write, fn, *a, **k: (fn, None)), \
             mock.patch.object(update, "run", return_value={"rc": 0, "written": True, "lines": []}) as run:
            fn, _ = app.do_import(True)
            fn(lambda *_: None)
        self.assertTrue(run.called)
        self.assertFalse(run.call_args.kwargs.get("answers"))

    def test_where_a_file_was_added_is_kept_until_it_is_imported(self):
        app = self.app()
        app.fill_inbox = lambda: None
        app.save_inbox([("a.csv", b"x,y\n")], "Wealthsimple")
        self.assertEqual(app.via, {"a.csv": "Wealthsimple"})


class ThePage(unittest.TestCase):
    """The page takes the list again from the server and never loads again: what the browser walk
    rests on."""
    script = PAGE[PAGE.index("  // ---- the month's import (panel.month)"):PAGE.index("var sb = $('syncbtn')")]

    def test_every_press_ends_in_the_list_taken_again(self):
        self.assertNotIn("location.reload", self.script)
        self.assertNotIn("location.href", self.script)
        self.assertEqual(self.script.count("'/api/month?lang='"), 1)

    def test_nothing_is_pressed_while_it_writes_and_a_press_waits_for_the_check(self):
        change = re.search(r"function change\(b, fn\)\{.*?\n  \}", self.script, re.S).group(0)
        self.assertIn("if (writing || b.disabled) return;", change)
        self.assertIn("if (looking) queue.push(fn); else fn();", change)

    def test_a_check_that_broke_is_not_run_again_by_itself(self):
        self.assertIn("if (is('look') && !lost) look();", self.script)

    def test_every_press_the_list_offers_is_answered(self):
        src = open(panel.__file__, encoding="utf-8").read()
        for mark in ("data-add", "rm-file", "data-none", "data-reopen", "data-switch", "data-choice", "bal-ask", "data-back"):
            self.assertIn(mark, src)
            self.assertIn(mark, self.script, mark)


class ASecondCopy(unittest.TestCase):
    """A second copy of a statement in the same import is not imported, and says which file it
    repeats (#279): on the list beside it, and at the end, where it is no reason to come back."""
    COPIES = [("May (1).pdf", "May.pdf")]

    def test_beside_the_file(self):
        r = {"name": "May (1).pdf", "pending": False}
        said = panel.named_file("zh", r, {}, {"held": [], "per": {}, "copies": self.COPIES}, "", False, True)
        self.assertIn("与 May.pdf 重复，不导入", said)
        self.assertIn('data-check-file="never"', said)

    def test_at_the_end_it_is_said_and_nothing_is_left(self):
        job = {"verb": "import", "write": True, "done": True, "result": {"filed": 1, "entries": 35, "copies": self.COPIES}}
        with tempfile.TemporaryDirectory() as root:
            html = _month.month(root, "zh", job=job, done=True)
        self.assertIn('data-check-done="complete"', html)
        self.assertIn("与 May.pdf 重复，不导入", _month.row(html, "May (1).pdf"))


class ADownloadOfSeveralAccounts(unittest.TestCase):
    """A bank's download of several accounts is named by them: its document's key is the reader's
    own ("Cash 7777"), and beside it the page said "US dollars, Cash ·7777" (2026-12-30)."""

    def test_the_row_is_the_accounts(self):
        x = {"from": "Wealthsimple", "key": "Cash 7777", "shown": None, "holds": ["US dollars", "Cash \u00b77777"], "state": "ok"}
        said = lambda lang, x: panel.need_groups(lang, {"exports": [x]})["Wealthsimple"]["rows"][0]["name"]
        self.assertEqual(said("zh", x), "US dollars、Cash \u00b77777")
        self.assertEqual(said("en", x), "US dollars, Cash \u00b77777")
        self.assertEqual(said("zh", {"from": "Wealthsimple", "key": "Holdings", "kind": "holdings", "holds": [], "state": "ok"}), "持仓报告")


if __name__ == "__main__":
    unittest.main()
