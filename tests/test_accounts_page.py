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
from unittest import mock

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
        self.assertIn('fetch("api/account/close"', PAGE)
        look, write = fn("acctLook"), fn("acctWrite")
        self.assertNotIn("write", look)                       # the first press is a look only
        self.assertIn("write: true", write)
        self.assertIn("location.reload()", write)             # the answer is a rebuilt page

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
        for name in ("renderTracker",):
            self.assertIn("!docOwes(r, ym)", fn(name), name)
        self.assertIn("!docDone(r)", fn("headerLine"))

    def test_the_grids_last_column_is_the_date_alone(self):
        # its age in amber said what the ring in the next month says (2026-12-10)
        trk = fn("renderTracker")
        self.assertNotIn("src.age_days", trk)
        self.assertNotIn("#c98500", trk)

    def test_the_page_does_not_decide_which_documents_ended(self):
        self.assertRegex(PAGE, r"(?m)^const DOC_ENDED = \{\};$")          # rebuild.py fills it (live.py)
        self.assertNotIn("covers.every", PAGE)
        self.assertNotIn("r.until", PAGE)                                 # nor reads a document's last month itself
        self.assertEqual(PAGE.count("DOC_ENDED["), 4)                     # the two questions, and "closed" after a name

    def test_an_empty_card_is_not_shown(self):
        self.assertIn('$("secGaps").hidden = !GAPS.length', PAGE)
        self.assertNotIn("acct.gaps_empty", WORDS)


class NothingToSay(unittest.TestCase):
    """What takes a place and says nothing is not drawn (the maintainer, 2026-12-06; DESIGN.md §4, 5c).
    How each of these looks for a user with no bank statement, with typed balances only and with
    everything in is walked in a browser; here the parts are held in place."""

    def test_the_bank_rows_are_there_only_when_there_is_a_row(self):
        self.assertIn('$("secRows").hidden = !CHEQUING.length', fn("renderChq"))
        self.assertNotIn("acct.no_statement", WORDS)

    def test_the_sidebar_lists_pages_never_a_pages_sections(self):
        # under Accounts the list read as a drop-down (the maintainer, 2026-12-10)
        nav = fn("drawNav")
        for gone in ("secsOf", "PAGE_SECS", 'class="subs"', "button.sub", "markSection"):
            self.assertNotIn(gone, PAGE, gone)
        self.assertIn("'</button>';", nav)

    def test_no_sentence_lists_what_is_still_to_bring(self):
        # the amber rings say it; a sentence naming the same sources said it twice (2026-12-10)
        trk = fn("renderTracker")
        self.assertIn('$("trackBring").hidden = !typed;', trk)            # only the typed-by-hand sentence
        for k in ("src.still_to_bring", "src.all_in", "src.legend"):
            self.assertNotIn(k, WORDS, k)
        self.assertNotIn("function missingSources", PAGE)

    def test_the_key_is_drawn_above_the_grid_with_the_grids_own_marks(self):
        html = PAGE[PAGE.index('<section data-pg="src"'):]
        self.assertLess(html.index('id="trackKey"'), html.index('id="tracker"'))
        trk = fn("renderTracker")
        for cls, key in (("done", "src.key_done"), ("miss", "src.key_miss"), ("na", "src.key_na")):
            self.assertIn('["%s", "%s"]' % (cls, key), trk)
            self.assertIn('cell(ym,"%s",nowYM)' % cls, trk)               # a mark the grid really draws
            for lang in ("en", "zh", "fr"):
                self.assertTrue(WORDS[key][lang], (key, lang))

    def test_with_no_statement_owed_the_card_is_one_sentence(self):
        trk = fn("renderTracker")
        said, grid = trk.index('T("src.none_typed"); return;'), trk.index('<table class="trk">')
        self.assertLess(said, grid)                                       # said, and nothing drawn after it
        self.assertIn('["srcYears", "tracker", "trackKey"].forEach(id => { $(id).hidden = typed; })', trk)
        # the sentence stands alone, so it names no table (the maintainer, 2026-12-06)
        self.assertNotIn("table", WORDS["src.none_typed"]["en"])
        self.assertNotIn("此表", WORDS["src.none_typed"]["zh"])
        # typed by hand means no document at all, not documents whose accounts are all closed
        self.assertIn("const typed = !SOURCES.some(r => !r.optional);", trk)

    def test_a_grey_dot_means_not_due_yet_and_nothing_else(self):
        """A month the source has no statement for (before its first, after its last, its accounts
        closed) is an empty cell: the key above the grid gives the grey dot one meaning."""
        trk = fn("renderTracker")
        self.assertEqual(trk.count('cell(ym,"na",nowYM)'), 1)
        self.assertIn('else if(pending)       cells += cell(ym,"na",nowYM);', trk)
        gone = trk.index("if(before || !docOwes(r, ym))")
        self.assertLess(gone, trk.index("else if(pending)"))              # asked first: empty wins over "not due yet"
        self.assertIn("""cells += '<td class="'+(ym === nowYM ? "now" : "")+'"></td>';""", trk[gone:])
        self.assertEqual(WORDS["src.key_na"]["en"], "Not due yet")        # the key gives it that one meaning

    def test_the_page_no_longer_asks_for_the_sentences_taken_out(self):
        for k in ("acct.gaps_empty", "acct.no_statement", "src.all_in"):
            self.assertNotIn('"' + k + '"', PAGE, k)


class TheWords(unittest.TestCase):
    AGREED = {
        "acct.close_btn": ("Close this account", "停用该账户"),
        "acct.close_title": ("Close {account}", "停用 {account}"),
        "acct.close_from": ("From", "停用日期"),
        "acct.close_has": ("This account's last balance is {amount}. Closed, it counts as 0, and net worth goes down by {change}.",
                           "该账户最终余额为 {amount}。停用后按 0 计，净值将减少 {change}。"),
        "acct.close_owes": ("This account still owed {amount}. Closed, it counts as 0, and net worth goes up by {change}.",
                            "该账户最终欠款为 {amount}。停用后按 0 计，净值将增加 {change}。"),
        "acct.close_zero": ("This account's balance is 0. Closing it does not change net worth.", "该账户余额为 0，停用后净值不变。"),
        "acct.close_after": ("Earlier months stay as they are. Its statements are no longer asked for.", "此前各月的记录保持不变。此后不再需要该账户的对账单。"),
        "acct.close_cancel": ("Cancel", "取消"),
        "acct.close_do": ("Close", "停用"),
        "acct.closed_group": ("Closed", "已停用"),
        "acct.closed_on": ("Closed on", "停用日期"),
        "acct.closed_before": ("Balance before", "停用前的余额"),
        "acct.statements": ("Statements", "对账单"),
        "acct.reopen_btn": ("Reopen this account", "重新启用该账户"),
        "acct.close_tied": ("This account is still tied to {what}. Point that to another account first, then close this one.",
                            "该账户仍关联{what}。请先将这些项目改为其他账户，再停用。"),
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
        self.assertEqual(said("no_longer"), {"en": "No longer use this account?", "zh": "不再使用该账户？"})
        self.assertEqual(said("h_closed"), {"en": "{acct} is closed, but a statement for it was dropped in.",
                                            "zh": "{acct} 已停用，但收到了该账户的对账单。"})
        self.assertEqual(said("held_reopen"), {"en": "Reopen this account", "zh": "重新启用该账户"})
        self.assertEqual(said("file_remove"), {"en": "Remove", "zh": "移除"})       # the other way on, as beside any file
        for k in ("h_closed", "held_reopen", "file_remove"):
            self.assertIn(k, strings.js_strings("zh"), k)


class ThePanel(unittest.TestCase):
    ST = {"today": "2026-12-06", "stated": [], "exports": [], "screenshots": [],
          "statements": [{"bank": "BMO", "state": "todo", "docs": [
              {"key": "MasterCard 5518", "last": "2026-07", "missing": ["2026-08", "2026-09"], "inbox": [], "gaps": [],
               "accounts": ["bmo-mc-5518"], "parser": "bmo_mastercard", "file": "x.pdf"},
              {"key": "Chequing 4471", "last": "2026-09", "missing": [], "inbox": [], "gaps": [],
               "accounts": ["bmo-chq-4471"], "parser": "bmo_banking", "file": "y.pdf"}]}],
          "balances": [{"account": "ws tfsa/1", "inst": "Wealthsimple", "name": "TFSA", "state": "todo", "asof": None, "age": None}]}

    def test_a_row_that_asks_leads_to_its_account(self):
        html, need, _ = panel.need_table("zh", self.ST, "/t/abc")
        self.assertEqual(need, 2)
        self.assertIn('<a href="/t/abc/?lang=zh#p=acct&amp;ak=bmo-mc-5518">不再使用该账户？</a>', html)
        self.assertIn("ak=ws%20tfsa%2F1", html)                    # a typed balance asked for each month, too
        self.assertNotIn("bmo-chq-4471", html)                     # a row that asks for nothing has no link

    def test_the_page_opens_the_account_a_link_names(self):
        self.assertIn("let acctOpen = ST.ak || null;", PAGE)
        self.assertIn("if(acctOpen) st.ak = acctOpen;", PAGE)

    def test_a_statement_for_a_closed_account_carries_the_two_ways_on(self):
        self.assertIn("o.t === 'h_closed' && o.key", PANEL)
        self.assertIn("'/api/account/close', {key: b.getAttribute('data-reopen'), reopen: true, write: true}", PANEL)
        self.assertIn("data-rm=\"' + esc(h[0]) + '\">' + esc(T.file_remove)", PANEL)
        self.assertNotIn("data-aside", PANEL)


class TheCloseScreen(unittest.TestCase):
    """What the screen before a closing says, where the review of 2026-12-07 found it wrong."""

    def test_a_balance_the_register_does_not_have_is_not_called_zero(self):
        self.assertIn("const unknown = r && (r.balance === null || r.balance === undefined) && !r.delta;", PAGE)
        self.assertIn(': range || unknown ? ""', PAGE)                    # nothing is said about a balance nobody knows
        zero = PAGE.index('T("acct.close_zero")')
        self.assertLess(PAGE.index(': range || unknown ? ""'), zero)       # asked before "its balance is 0"
        # what closing does from then on is still said
        self.assertIn("""(!r || tied || range ? "" : '<p class="fine">' + T("acct.close_after") + '</p>')""", PAGE)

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
        done = mock.Mock(stdout="", returncode=0)
        with mock.patch.object(close_account.subprocess, "run", return_value=done):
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
        self.assertIn('fetch("api/account/role"', PAGE)
        self.assertIn("roleCall({key: ask.key, role: ask.role})", PAGE)        # the look, no write
        self.assertIn("write: true", fn("roleWrite"))

    def test_the_button_is_on_money_the_user_owns_and_only_in_the_app(self):
        self.assertIn('canRole = canWrite && a.side !== "liability" && !isLoan && !a.closed', PAGE)

    def test_the_four_purposes_are_the_net_worth_parts_names(self):
        for k in ("nw.part.cash", "nw.part.for_fire", "nw.part.set_aside", "nw.part.other"):
            self.assertIn('"' + k + '"', PAGE)

    def test_no_comparison_with_an_update_made_before_a_change_of_purpose(self):
        # that update counted the account the old way: the change would be the purpose's, not the market's
        self.assertIn("a.roleChanged >= HIST[HIST.length-2].date", PAGE)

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
        done = mock.Mock(stdout="", returncode=0)
        with mock.patch.object(close_account.subprocess, "run", return_value=done):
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
