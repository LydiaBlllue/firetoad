"""Accounts on the screen: an account opened beside the list, closed and reopened (DESIGN.md §4),
and the two places the monthly panel leads there from (DESIGN.md 6a).

No browser here, so these hold the parts in place: the page asks the app before it writes, every
reader of "what is still owed" passes a document whose accounts are all closed, the words are the
ones the maintainer agreed (2026-12-06), and the panel's link names the account by its key. What the
screens look like is walked by hand in a browser; what the rule does is tests/test_live.py and
tests/test_close_account.py.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _month
import _paths
for _skill in ("local-app", "fetch-statements", "monthly-import"):
    sys.path.insert(0, os.path.join(_paths.SKILLS, _skill, "scripts"))
import close_account  # noqa: E402
import panel  # noqa: E402
import server  # noqa: E402
import strings  # noqa: E402

PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
WORDS = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
PANEL = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()


def fn(name):
    """The source of one function of the page, to its closing brace at the start of a line."""
    m = re.search(r"^function " + name + r"\(.*?^}", PAGE, re.M | re.S)
    return m.group(0) if m else ""


class ThePage(unittest.TestCase):
    def test_it_asks_the_app_what_would_change_before_it_writes(self):
        self.assertIn('const acctCall = body => appPost("api/account/close", body);', PAGE)
        look, write = fn("acctLook"), fn("acctWrite")
        self.assertNotIn("write", look)                       # the first press is a look only
        self.assertIn("write: true", write)
        self.assertIn("appRefresh()", write)                  # the answer is what the files now say

    def test_the_button_is_there_only_when_the_app_serves_the_page(self):
        side = fn("renderAcctSide")
        self.assertIn('SET_MODE === "save"', side)
        self.assertIn('T("set.need_app")', side)

    def test_closed_accounts_are_in_no_sum_on_the_page_and_listed_last(self):
        acc = fn("renderAccounts")
        self.assertIn("A = ALL.filter(a => !a.closed)", acc)
        self.assertIn("SHUT = ALL.filter(a => a.closed)", acc)
        self.assertLess(acc.index('class="tot"'), acc.index('T("acct.closed_group")'))

    def test_every_reader_of_what_is_owed_passes_an_ended_document(self):
        # month by month for what is missing; whether it reports anything further for the header
        self.assertIn("docOwes(r, ym)", fn("docMonth"))
        self.assertIn("!docDone(r)", fn("headerLine"))

    def test_the_page_does_not_decide_which_documents_ended(self):
        self.assertRegex(PAGE, r"(?m)^let DOC_ENDED = \{\};$")          # rebuild.py fills it (live.py)
        self.assertNotIn("covers.every", PAGE)
        self.assertNotIn("r.until", PAGE)                                 # nor reads a document's last month itself
        self.assertEqual(PAGE.count("DOC_ENDED["), 3)                     # the two questions, each asking it

    def test_an_empty_card_is_not_shown(self):
        self.assertIn('$("secGaps").hidden = !GAPS.length', PAGE)
        self.assertNotIn("acct.gaps_empty", WORDS)


class NothingToSay(unittest.TestCase):
    """What takes a place and says nothing is not drawn (the maintainer, 2026-12-06; DESIGN.md §4, 5c).
    How each of these looks for a user with no bank statement, with typed balances only and with
    everything in is walked in a browser; here the parts are held in place."""

    def test_the_bank_rows_are_there_only_when_there_is_a_row(self):
        self.assertIn('$("secRows").hidden = !ACCT_ROWS.length', fn("renderRows"))
        self.assertNotIn("acct.no_statement", WORDS)

    def test_the_sidebar_lists_pages_never_a_pages_sections(self):
        # under Accounts the list read as a drop-down (the maintainer, 2026-12-10)
        nav = fn("drawNav")
        for gone in ("secsOf", "PAGE_SECS", 'class="subs"', "button.sub", "markSection"):
            self.assertNotIn(gone, PAGE, gone)
        self.assertIn("'</button>';", nav)

    def test_no_sentence_lists_what_is_still_to_bring(self):
        # what is missing is said once, on the account's row (2026-12-11; a sentence naming the same
        # sources said it twice, 2026-12-10)
        for k in ("src.still_to_bring", "src.all_in", "src.legend", "src.none_typed"):
            self.assertNotIn(k, WORDS, k)
        self.assertNotIn("function missingSources", PAGE)
        self.assertIn("missLine(a) + '</td></tr>'", PAGE)
        self.assertIn('if(!ms.length) return "";', PAGE)                  # nothing missing, nothing said

    def test_the_list_is_grouped_by_what_the_money_is_for(self):
        # 2026-12-16, the maintainer: by purpose, not by bank; the columns in reading order —
        # account, balance, share, date — and no column saying the purpose again
        acc = fn("renderAccounts")
        self.assertIn('const ROLES = [["grow", T("fire.portfolio")], ["set-aside"], ["buffer"], ["owed"]];', acc)
        self.assertIn('term("liabilities", T("acct.grp_owed"))', acc)
        self.assertNotIn("new Set(A.map(a => a.inst))", acc)
        heads = re.findall(r'T\("acct\.th_(\w+)"\)', acc.split("let out = ", 1)[1].split(";", 1)[0])
        self.assertEqual(heads, ["account", "balance", "share", "as_of"])
        # how soon the money is reached, only where the purpose does not say it already
        facts = re.search(r"const factsOf = .*?;\n", acc, re.S).group(0)
        self.assertIn('["costs", "abroad"]', facts)
        for said in ('"spoken"', '"lent"', '"locked"'):
            self.assertNotIn(said, facts)
        for k in ("acct.th_share", "acct.grp_owed", "acct.share_owned_tip"):
            self.assertEqual(set(WORDS[k]), {"en", "zh", "fr"}, k)

    def test_the_accounts_year_is_drawn_with_the_grids_own_marks_and_its_key(self):
        yr = fn("acctYear")
        for cls, key in (("done", "src.key_done"), ("miss", "src.key_miss"), ("na", "src.key_na")):
            self.assertIn('["%s", "%s"]' % (cls, key), yr)
            self.assertIn('"%s"' % cls, fn("docMonth"))                    # a mark the rule really gives
            for lang in ("en", "zh", "fr"):
                self.assertTrue(WORDS[key][lang], (key, lang))

    def test_an_account_no_statement_carries_shows_no_year_and_nothing_missing(self):
        # set up from typed balances alone (2026-11-29): no statement is owed, so nothing is drawn
        self.assertIn('if(!docsOf(a).length) return "";', fn("acctYear"))
        self.assertIn("const docsOf = a => SOURCES.filter(r => !r.optional && (r.covers || []).includes(a.key)\n"
                      "  && !!r.brokerFile === (a.value === \"export\"));", PAGE)

    def test_an_account_is_counted_by_the_documents_that_carry_its_balance(self):
        # a broker's export lists a cash account and carries none of its balance: the account's
        # year, its missing months and its age are its own downloads', never the export's (2026-12-15)
        side = fn("renderAcctSide")
        self.assertIn("const last = docsOf(a)", side)
        self.assertNotIn("SOURCES.filter", side)
        self.assertNotIn('T("acct.statements"), last ? dFull(last) + (age', side)     # no line of its own
        self.assertIn('[T("acct.th_as_of"), a.asof ? dFull(a.asof) + (age > 30', side)  # the age is the as-of's
        self.assertIn("a.asof && docsOf(a).length ?", side)                            # and only for a file's balance

    def test_the_page_is_told_which_documents_are_a_brokers_export(self):
        import rebuild
        src = open(rebuild.__file__, encoding="utf-8").read()
        self.assertIn("brokerFile=bool(identify.export_of(x))", src)
        import identify
        self.assertTrue(identify.export_of({"into": "broker_activities.csv"}))
        self.assertTrue(identify.export_of({"into": "holdings_latest.csv"}))
        self.assertFalse(identify.export_of({"into": "ws_chq.csv", "parser": "csv"}))

    def test_a_grey_dot_means_not_due_yet_and_nothing_else(self):
        """A month the document has no statement for (before its first, after its last, its accounts
        closed) is no mark at all: the key gives the grey dot one meaning."""
        dm = fn("docMonth")
        self.assertIn('return ym > o.through && docOwes(r, ym) ? "na" : "";', dm)
        self.assertEqual(WORDS["src.key_na"]["en"], "Not due yet")

    def test_the_page_no_longer_asks_for_the_sentences_taken_out(self):
        for k in ("acct.gaps_empty", "acct.no_statement", "src.all_in"):
            self.assertNotIn('"' + k + '"', PAGE, k)


class TheWords(unittest.TestCase):
    AGREED = {
        "acct.close_btn": ("Close {account}", "停用 {account}"),
        "acct.close_title": ("Close {account}", "停用 {account}"),
        "acct.close_from": ("From", "停用日期"),
        "acct.close_has": ("Once {account} is closed, the last balance of {amount} counts as 0, and net worth goes down by {change}.",
                           "{account} 停用后，最终余额 {amount} 按 0 计，净值将减少 {change}。"),
        "acct.close_owes": ("Once {account} is closed, the {amount} still owed counts as 0, and net worth goes up by {change}.",
                            "{account} 停用后，最终欠款 {amount} 按 0 计，净值将增加 {change}。"),
        "acct.close_zero": ("The balance of {account} is 0, so closing {account} does not change net worth.",
                            "{account} 余额为 0，停用后净值不变。"),
        "acct.close_after": ("Months before {day} stay as they are. From {day}, statements for {account} are no longer asked for.",
                             "{day}之前各月的记录保持不变。自{day}起，不再需要 {account} 的对账单。"),
        "acct.close_cancel": ("Cancel", "取消"),
        "acct.close_do": ("Close", "停用"),
        "acct.closed_group": ("Closed", "已停用"),
        "acct.closed_on": ("Closed on", "停用日期"),
        "acct.closed_before": ("Balance before", "停用前的余额"),
        "acct.statements": ("Statements", "对账单"),
        "acct.reopen_btn": ("Reopen {account}", "重新启用 {account}"),
        "acct.close_tied": ("Before {account} can be closed, move {what} to another account.",
                            "停用 {account} 前，请先将{what}改为关联其他账户。"),
        "acct.close_range": ("The day must be between {from} and today", "停用日期须在 {from} 至今天之间"),
    }

    def test_the_page_says_what_was_agreed(self):
        for k, (en, zh) in self.AGREED.items():
            self.assertEqual((WORDS[k]["en"], WORDS[k]["zh"]), (en, zh), k)
            self.assertIn('"' + k + '"', PAGE, k)
        # named by the page as "acct.tied_" + kind, so the key itself is not in the page code
        self.assertEqual((WORDS["acct.tied_flow"]["en"], WORDS["acct.tied_flow"]["zh"]), ("the Budget line “{name}”", "月度计划中的「{name}」"))
        self.assertIn('"acct.tied_" + ', PAGE)

    def test_the_panel_says_what_was_agreed(self):
        said = lambda k: {lang: strings.S[k][lang] for lang in ("en", "zh")}      # the wording agreed for these lines
        self.assertEqual(said("no_longer"), {"en": "An account you no longer use?", "zh": "有账户不再使用？"})
        self.assertEqual(said("no_longer_go")["zh"], "在「账户」页停用账户")      # shortened 2026-12-30
        # the account named, never "it", "this account" (2026-12-18, the maintainer)
        self.assertEqual(said("h_closed"), {"en": "{acct} is closed, but a statement for {acct} was dropped in.",
                                            "zh": "{acct} 已停用，但收到了 {acct} 的对账单。"})
        self.assertEqual(said("held_reopen"), {"en": "Reopen {acct}", "zh": "重新启用 {acct}"})
        self.assertEqual(said("file_remove"), {"en": "Remove", "zh": "移除"})       # the other way on, as beside any file


class TheStatementsMoved(unittest.TestCase):
    """Statements is part of Accounts (2026-12-11): no page of its own, no fold, no cards above."""
    def test_there_is_no_statements_page(self):
        self.assertNotIn('data-pg="src"', PAGE)
        self.assertNotIn('{k:"src"', PAGE)
        self.assertIn('src:"acct"', PAGE)                                    # an old link opens Accounts
        self.assertRegex(PAGE, r'setPage\("acct"\);\s*\};')                   # and so do the header's dates
        self.assertNotIn("nav.src", WORDS)

    def test_no_table_folds(self):
        # the triangle was ugly, and a fold hid what the table is for (the maintainer, 2026-12-11)
        for gone in ("foldGroups", "fitFolds", "fold-c", "\\u25be"):
            self.assertNotIn(gone, PAGE, gone)
        self.assertFalse([k for k in WORDS if k.startswith("common.fold_count")])

    def test_accounts_has_no_cards_above_the_table(self):
        # the header gives net worth, Home the rest (DESIGN.md: no page has a Net worth card)
        self.assertNotIn("acctStats", PAGE)
        self.assertFalse([k for k in WORDS if k.startswith("acct.card_")])


class ThePanel(unittest.TestCase):
    ST = {"today": "2026-12-06", "stated": [], "exports": [], "screenshots": [],
          "statements": [{"bank": "BMO", "state": "todo", "docs": [
              {"key": "MasterCard 5518", "last": "2026-07", "missing": ["2026-08", "2026-09"], "inbox": [], "gaps": [],
               "accounts": ["bmo-mc-5518"], "parser": "bmo_mastercard", "file": "x.pdf"},
              {"key": "Chequing 4471", "last": "2026-09", "missing": [], "inbox": [], "gaps": [],
               "accounts": ["bmo-chq-4471"], "parser": "bmo_banking", "file": "y.pdf"}]}],
          "balances": [{"account": "ws tfsa/1", "inst": "Wealthsimple", "name": "TFSA", "state": "todo", "asof": None, "age": None}]}

    def month(self, st):
        root = tempfile.mkdtemp(prefix="firetoad-close-")
        self.addCleanup(shutil.rmtree, root, True)
        return _month.month(root, st=st)

    def test_the_way_to_close_an_account_is_said_once_under_the_list(self):
        # it was a line under every row that asked (2026-12-06); said once since 2026-12-15
        html = self.month(self.ST)
        self.assertEqual(html.count('data-check-need="todo"'), 2)
        self.assertEqual(html.count("有账户不再使用？"), 1)
        self.assertIn('<a href="/t/x/?lang=zh#p=acct">在「账户」页停用账户</a>', html)
        self.assertGreater(html.index("有账户不再使用"), html.rindex("</ul>"))

    def test_nothing_asked_says_nothing_about_closing(self):
        st = dict(self.ST, balances=[], statements=[dict(self.ST["statements"][0], state="ok",
                  docs=[dict(d, missing=[]) for d in self.ST["statements"][0]["docs"]])])
        html = self.month(st)
        self.assertNotIn('data-check-need="todo"', html)
        self.assertNotIn("有账户不再使用", html)

    def test_the_page_opens_the_account_a_link_names(self):
        self.assertIn("let acctOpen = ST.ak || null;", PAGE)
        self.assertIn("if(acctOpen) st.ak = acctOpen;", PAGE)

    def test_a_statement_for_a_closed_account_carries_the_two_ways_on(self):
        res = {"held": [["old.pdf", "x"]], "held_t": [{"t": "h_closed", "key": "mc", "acct": "MasterCard ·5518"}]}
        line = panel.named_file("zh", {"name": "old.pdf"}, {}, res, "", False, True)
        self.assertIn('data-reopen="mc">重新启用 MasterCard ·5518</button>', line)
        self.assertIn('class="lnk rm-file" data-file="old.pdf"', line)
        self.assertIn("'/api/account/close', {key: b.getAttribute('data-reopen'), reopen: true, write: true}", PANEL)


class TheCloseScreen(unittest.TestCase):
    """What the screen before a closing says, where the review of 2026-12-07 found it wrong."""

    def test_a_balance_the_register_does_not_have_is_not_called_zero(self):
        self.assertIn("const unknown = r && (r.balance === null || r.balance === undefined) && !r.delta;", PAGE)
        self.assertIn(': range || unknown ? ""', PAGE)                    # nothing is said about a balance nobody knows
        zero = PAGE.index('T("acct.close_zero", {account})')
        self.assertLess(PAGE.index(': range || unknown ? ""'), zero)       # asked before "its balance is 0"
        # what closing does from then on is still said
        self.assertIn("""(!r || tied || range ? "" : '<p class="fine">' + T("acct.close_after", {account, day: dFull(ask.day)}) + '</p>')""", PAGE)

    def test_a_refusal_the_screen_has_no_words_for_is_said_and_the_screen_left(self):
        look = PAGE[PAGE.index("function acctLook(){"):PAGE.index("function acctWrite(")]
        self.assertIn('if(res.refused && !["tied", "date", "future", "early"].includes(res.refused)){', look)
        self.assertIn("acctToast({text: res.why || res.refused})", look)

    def test_the_account_pay_lands_in_is_one_still_in_use(self):
        self.assertIn('find(a => !a.closed && /Income/.test(a.feeds||""))', PAGE)

    def test_the_closed_rows_name_no_currency_of_their_own(self):
        closed = PAGE[PAGE.index("if(SHUT.length){"):PAGE.index("function acctWrite(")]
        self.assertNotIn('"CAD"', closed)
        self.assertIn("money2(0, HOME)", closed)


class TheRoute(unittest.TestCase):
    """POST /api/account/close: a look takes no lock and writes nothing; a write is one at a time."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="firetoad-route-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.tmp, d))
        os.makedirs(os.path.join(self.tmp, "inbox"))
        self.app = server.App(self.tmp)

    def row(self, key="bmo-mc-5518"):
        reg = json.load(open(os.path.join(self.tmp, "findata", "register", "accounts.json"), encoding="utf-8"))
        return next(a for a in reg["accounts"] if a["key"] == key)

    def test_a_look_says_what_would_change_and_writes_nothing(self):
        res, busy = self.app.do_close("bmo-mc-5518")
        self.assertIsNone(busy)
        self.assertFalse(res["written"])
        self.assertGreater(res["delta"], 0)                        # the card owes: closing it raises net worth
        self.assertEqual((res["earliest"], res["today"]), (self.row()["asof"], res["closed"]))
        self.assertIsNone(self.row().get("closed"))
        self.assertIsNone(self.app.lock.acquire("test")); self.app.lock.release()     # no lock left behind

    def test_a_look_at_a_refusal_carries_its_code(self):
        self.assertEqual(self.app.do_close("bmo-sav-9032")[0]["refused"], "tied")
        self.assertEqual(self.app.do_close("bmo-mc-5518", date="2026-01-01")[0]["refused"], "early")

    def test_a_write_closes_and_a_second_reopens(self):
        with _paths.after_write():
            res, busy = self.app.do_close("bmo-mc-5518", write=True)
            self.assertTrue(res["written"] and busy is None)
            self.assertEqual(self.row()["closed"], res["closed"])
            res, _ = self.app.do_close("bmo-mc-5518", reopen=True, write=True)
            self.assertTrue(res["written"])
        self.assertIsNone(self.row().get("closed"))

    def test_a_write_waits_while_something_else_runs(self):
        self.assertIsNone(self.app.lock.acquire("import"))
        try:
            res, busy = self.app.do_close("bmo-mc-5518", write=True)
        finally:
            self.app.lock.release()
        self.assertIsNone(res)
        self.assertEqual(busy, "import")
        self.assertIsNone(self.row().get("closed"))

    def test_no_key_is_refused(self):
        with self.assertRaises(ValueError):
            self.app.do_close("")



class TheRoleScreen(unittest.TestCase):
    """What an account is for, changed beside the list (set_role.py, 2026-12-11)."""
    def test_it_asks_the_app_what_would_move_before_it_writes(self):
        self.assertIn('const roleCall = body => appPost("api/account/role", body);', PAGE)
        self.assertIn("roleCall({key: ask.key, role: ask.role})", PAGE)        # the look, no write
        self.assertIn("write: true", fn("roleWrite"))

    def test_the_button_is_on_money_the_user_owns_and_only_in_the_app(self):
        self.assertIn('canRole = canWrite && a.side !== "liability" && !isLoan && !a.closed', PAGE)

    def test_the_four_purposes_are_the_net_worth_parts_names(self):
        for k in ("nw.part.cash", "nw.part.for_fire", "nw.part.set_aside", "nw.part.other"):
            self.assertIn('"' + k + '"', PAGE)

    def test_no_comparison_with_an_update_made_before_a_change_of_purpose(self):
        # that update counted the account the old way: the change would be the purpose's, not the market's
        # (rebuild.py says which updates measured the same accounts: tests/test_tracked.py)
        self.assertIn("prev = last && last.same ? last : null", PAGE)

    def test_the_set_aside_card_is_not_shown_with_nothing_set_aside(self):
        self.assertIn('!EARMARK.length ? "" : stat(term("set_aside"', PAGE)


class TheRoleRoute(unittest.TestCase):
    """POST /api/account/role: shaped like closing — a look takes no lock, a write is one at a time."""
    setUp, row = TheRoute.setUp, TheRoute.row
    def test_a_look_says_what_would_move_and_writes_nothing(self):
        res, busy = self.app.do_role("ws-tfsa", "set-aside")
        self.assertIsNone(busy)
        self.assertFalse(res["written"])
        self.assertLess(res["after"]["portfolio"], res["before"]["portfolio"])
        self.assertEqual(self.row("ws-tfsa")["role"], "grow")
        self.assertIsNone(self.app.lock.acquire("test")); self.app.lock.release()

    def test_a_write_changes_it_and_a_second_changes_it_back(self):
        with _paths.after_write():
            res, busy = self.app.do_role("ws-tfsa", "set-aside", write=True)
            self.assertTrue(res["written"] and busy is None)
            self.assertEqual((self.row("ws-tfsa")["role"], self.row("ws-tfsa")["reach"]), ("set-aside", "spoken"))
            self.app.do_role("ws-tfsa", "grow", write=True)
        self.assertEqual((self.row("ws-tfsa")["role"], self.row("ws-tfsa")["reach"]), ("grow", "today"))

    def test_a_role_write_waits_while_something_else_runs(self):
        self.assertIsNone(self.app.lock.acquire("import"))
        try:
            res, busy = self.app.do_role("ws-tfsa", "set-aside", write=True)
        finally:
            self.app.lock.release()
        self.assertEqual((res, busy), (None, "import"))
        self.assertEqual(self.row("ws-tfsa")["role"], "grow")

    def test_no_key_or_role_is_refused(self):
        with self.assertRaises(ValueError):
            self.app.do_role("ws-tfsa", "")


if __name__ == "__main__":
    unittest.main()
