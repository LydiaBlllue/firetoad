"""The panel names what it knows — the file, the account, the bank, the kind of file, the day,
the amount, the merchant, the folder, the version — and never points at it with "this kind",
"these accounts", 「这种」「该账户」 (2026-12-18, the maintainer: 「不要写死文字。读取前后文件格式。
不要这个 那个的」, and of 「改用这种」: 「不要这种」).

The words are checked in every language, and the values come from the data: panel.py for the
rows it draws, the page's own script for what it says after a press."""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

import _paths
import identify

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402
import strings  # noqa: E402

# the lines the maintainer's rule was asked of, and the ones beside them said the same way
KEYS = ("fmt_ask", "fmt_yes", "fmt_done", "fmt_running", "why_new_format", "why_new_format_na",
        "why_not_yet", "why_no_ofx_doc", "why_no_ofx_doc_na", "why_empty", "refused_format", "refused_format_na",
        "attach_q", "file_not_removed", "attach_running", "attach_new_running", "attach_added", "bal_go", "bal_go0",
        "q_same_day1", "q_same_days", "q_same_day_acct", "q_same_day_acct_na", "q_do_money", "q_do_money_one",
        "ai_ask", "ai_ask1", "held_reopen", "h_closed", "tool_newer", "tool_migrate", "tool_differs",
        "refresh_running", "welcome", "w_refused_format", "w_refused_format_na", "w_ofx_q", "none_waiting", "capture_where")
# spoken Chinese the app does not write (2026-12-18, the maintainer: 「一起改成正式说法」)
SPOKEN = re.compile("读不了|只收|不认得|还付了|还有|吧|去检查|手填|拿不到")
POINTERS = {"zh": re.compile("这个|那个|这种|那种|这些|那些|这几|那几|那天|该|(?<!因)此|其(?!他)|它"),
            "en": re.compile(r"\b(this|that|these|those|it|its)\b", re.I),
            "fr": re.compile(r"\bce\b(?! qu)|\b(cet|cette|ces|celui|celle)\b|-là", re.I)}      # « tout ce que » points at nothing
ROWS = {**strings.S, **strings.HOLD, **strings.W}


class TheWords(unittest.TestCase):
    def test_no_line_points_at_what_it_could_name(self):
        for k in KEYS:
            for lang, bad in POINTERS.items():
                text = ROWS[k][lang]
                # 「这台电脑」 is the computer the user is looking at: the welcome may say it
                text = text.replace("这台电脑", "").replace("this computer", "").replace("cet ordinateur", "")
                self.assertIsNone(bad.search(text), f"{k} [{lang}]: {ROWS[k][lang]}")

    def test_the_chinese_is_formal(self):
        for k in KEYS:
            self.assertIsNone(SPOKEN.search(ROWS[k]["zh"]), f"{k}: {ROWS[k]['zh']}")

    def test_every_chinese_line_is_formal_and_names_what_it_means(self):
        # the whole table, the panel's, the setup's and the app's dialogs: written Chinese, the
        # register of a bank's or a tax app's, and no pointer word (2026-12-18, the maintainer:
        # 「甲：先改再发」). Lines the dashboard lends (strings.json) are the dashboard's to check.
        spoken = re.compile("放进|放到|认出|手填|看不出|没写|进了|(?<!识)别的|自己的|没认|读不了|只收|不认得|还付了"
                            "|还有|吧|去检查|得人来|东西|没能|好了|先不用|不用了|过完|拿(?!大)|啥|咋")
        pointer = re.compile("这|那|该|(?<!因)此|它|其(?!他|余)")
        lent = {id(v) for v in getattr(strings, "_PAGE", {}).values()}
        bad = []
        for table in (strings.S, strings.HOLD, strings.W):
            for k, v in table.items():
                z = v.get("zh") if isinstance(v, dict) and id(v) not in lent else None
                if isinstance(z, str) and (spoken.search(z) or pointer.search(z)):
                    bad.append(f"{k}: {z}")
        self.assertEqual(bad, [])

    def test_every_language_takes_the_same_names(self):
        names = lambda x: set(re.findall(r"\{(\w+)\}", x))
        for k in KEYS:
            self.assertEqual(names(ROWS[k]["zh"]), names(ROWS[k]["en"]), k)
            self.assertEqual(names(ROWS[k]["fr"]), names(ROWS[k]["en"]), k)

    def test_the_welcome_names_no_one_computer(self):
        # Windows users see it too: not "this Mac"
        for lang in ("en", "zh", "fr"):
            self.assertNotIn("Mac", ROWS["welcome"][lang])


REG = {"accounts": [{"key": "chq", "name": "Primary Chequing", "id": "000123454471"},
                    {"key": "sav", "name": "Savings", "id": "9032"}],
       "documents": [{"key": "BMO", "parser": "bmo_banking", "covers": ["chq", "sav"], "file": "a.pdf"}]}


class TheReasons(unittest.TestCase):
    def test_a_download_not_read_yet_names_its_bank(self):
        r = {"name": "ws.csv", "code": "not_yet", "about": {"bank": "Wealthsimple"}}
        self.assertEqual(panel.why_said("zh", r, REG), "FIRE蛙 暂不支持读取 Wealthsimple 的下载文件。")

    def test_an_ofx_with_no_document_names_the_accounts_and_their_kind(self):
        r = {"name": "dl.ofx", "code": "no_ofx_doc", "about": {"accts": ["chq", "sav"]}}
        said = panel.why_said("zh", r, REG)
        self.assertIn("Primary Chequing ·4471", said)
        self.assertIn("Savings ·9032", said)
        self.assertIn("PDF 对账单", said)                    # read from the register, not assumed
        self.assertIn("dl.ofx", said)

    def test_no_kind_is_said_when_none_can_be_read(self):
        reg = {**REG, "documents": [{"key": "X", "parser": "by_hand", "covers": ["chq"]}]}
        said = panel.why_said("en", {"name": "dl.ofx", "code": "no_ofx_doc", "about": {"accts": ["chq"]}}, reg)
        self.assertNotIn("PDF", said)
        self.assertIn("Primary Chequing", said)

    def test_a_reason_with_nothing_to_name_says_none(self):
        # kept before the reading named the bank: the row says its own line, never a guess
        self.assertEqual(panel.why_said("en", {"name": "ws.csv", "code": "not_yet"}, REG), "")


class FromTheFile(unittest.TestCase):
    """The bank a download not read yet comes from is the file's reading's, kept with it; one kept
    before the reading named it is read again."""
    CARD = ("transaction_date,account_name,transaction_type,status,merchant,amount,currency,category\n"
            "2026-11-03,Credit card,Purchase,Completed,CORNER BAKERY,12.50,CAD,Dining\n")

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="firetoad-named-")
        self.addCleanup(shutil.rmtree, self.root, True)
        for d in ("findata", "templates"):
            shutil.copytree(os.path.join(_paths.ROOT, d), os.path.join(self.root, d))
        os.makedirs(os.path.join(self.root, "inbox"))
        open(os.path.join(self.root, "inbox", "card.csv"), "w", encoding="utf-8").write(self.CARD)

    def test_the_bank_is_named(self):
        r = identify.inbox(self.root, read=True)[0]
        self.assertEqual((r["code"], r.get("about")), ("not_yet", {"bank": "Wealthsimple"}))
        self.assertEqual(panel.why_said("en", r, identify.load_register(self.root)), "FIRE Toad does not read Wealthsimple downloads yet.")

    def test_a_reading_kept_without_the_bank_is_read_again(self):
        identify.inbox(self.root, read=True)
        p = os.path.join(self.root, ".firetoad", "identified.json")
        st = json.load(open(p, encoding="utf-8"))
        for v in st["files"].values():
            v.pop("about", None)                         # as an older FIRE Toad kept it
        json.dump(st, open(p, "w", encoding="utf-8"))
        self.assertTrue(identify.inbox(self.root, read=False)[0]["pending"])     # "Reading…", not a reason with no bank
        self.assertEqual(identify.inbox(self.root, read=True)[0].get("about"), {"bank": "Wealthsimple"})


class TheRows(unittest.TestCase):
    def test_the_question_names_the_file(self):
        self.assertEqual(strings.t("zh", "attach_q", file="mar.pdf"), "mar.pdf 属于哪个账户？")

    def test_the_folder_and_the_version_are_named(self):
        for st in ("differs", "migrate", "newer"):
            said = panel.tool_notice("zh", {"state": st, "changed": ["x"], "version": "1.11.4"}, os.path.join("w", "Documents", "FIRE Toad"))
            self.assertIn("「FIRE Toad」", said, st)
            self.assertIn("1.11.4", said, st)
        said = panel.tool_notice("en", {"state": "differs", "changed": ["x"], "version": "1.11.4"}, "/w/FIRE Toad")
        self.assertIn('data-folder="FIRE Toad"', said)        # the page names it while it updates


class NoScreenshots(unittest.TestCase):
    """Screenshots are not read as files yet: no line listing what the import reads names them
    (2026-12-18, the maintainer: 「目前还不支持截图。」)."""

    def test_the_lists_name_pdf_csv_and_ofx_only(self):
        # the list is the drop zone's; a refusal names the kind refused and lists nothing (2026-12-30)
        for k in ("none_waiting", "refused_format", "refused_format_na", "w_refused_format", "w_refused_format_na"):
            for lang, shot in (("en", "screenshot"), ("zh", "截图"), ("fr", "capture")):
                self.assertNotIn(shot, ROWS[k][lang], f"{k} [{lang}]")
                self.assertEqual("OFX" in ROWS[k][lang], k == "none_waiting", f"{k} [{lang}]")
        self.assertNotIn("none_waiting_files", strings.S)          # one list, said one way

    def test_the_server_says_the_same(self):
        src = open(os.path.join(_paths.SKILLS, "local-app", "scripts", "server.py"), encoding="utf-8").read()
        self.assertIn("(PDF, CSV or OFX)", src)
        self.assertNotIn("or a screenshot)", src)


class NoScreenshotReading(unittest.TestCase):
    """The app reads no screenshot: no button, no image upload for an account, no reader behind
    them; an account kept from a phone app's screen is typed (2026-12-18, the maintainer: 「一并去掉」)."""

    def test_the_balance_form_takes_a_typed_amount_only(self):
        form = panel.balance_form("zh", "n26", "2026-12-18")
        self.assertNotIn('type="file"', form)
        self.assertIn('class="amt"', form)

    def test_nothing_is_left_of_the_reader(self):
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        src = open(os.path.join(_paths.SKILLS, "local-app", "scripts", "server.py"), encoding="utf-8").read()
        for gone in ("/api/ocr", ".shot input", "cands_note"):
            self.assertNotIn(gone, page)
        self.assertNotIn("/api/ocr", src)
        self.assertNotIn("import ocr", src)
        for k in ("read_shot", "cands_note", "cands_none", "why_no_shot_doc"):
            self.assertNotIn(k, strings.S)

    def test_nothing_reads_a_picture(self):
        # Claude reads a screenshot by eye: no reader in the tool, the chat's included, and none
        # bundled (2026-12-18, the maintainer: 「显然Claude 不需要。 claude 更智能」)
        words = re.compile("ocr" + "mac|ocr" + r"\.py|text_" + "boxes|import " + r"ocr\b|Vision\b")
        found = []
        # .claude/worktrees holds other sessions' checkouts of other branches (git ignores it):
        # not this tool's code, and one made before 2026-12-18 still has the reader
        other = os.path.join(_paths.ROOT, ".claude", "worktrees")
        for top in (".claude", "build", "tests", "tools", "templates/panel"):
            for dp, ds, fs in os.walk(os.path.join(_paths.ROOT, top)):
                ds[:] = [d for d in ds if os.path.join(dp, d) != other]
                for f in fs:
                    p = os.path.join(dp, f)
                    if f.endswith((".py", ".md", ".html")) and os.path.abspath(p) != os.path.abspath(__file__):
                        if words.search(open(p, encoding="utf-8", errors="ignore").read()):
                            found.append(os.path.relpath(p, _paths.ROOT))
        for f in ("app.py", "CLAUDE.md"):
            if words.search(open(os.path.join(_paths.ROOT, f), encoding="utf-8").read()):
                found.append(f)
        self.assertEqual(found, [])


class ThePage(unittest.TestCase):
    """What the page says after a press is formatted there, with the values it has."""
    page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()

    def test_each_line_is_given_its_names(self):
        for said in ("fmtS(T.held_reopen, {acct:", "fmtS(T.bal_go, {amount:", "fmtS(T.ai_ask1, {merchant:",
                     "fmtS(T.q_same_day1, {date:", "fmtS(T.q_same_days, {dates:", "T.q_same_day_acct : T.q_same_day_acct_na, {acct:",
                     "TN('q_do_money'", "fmtS(T.file_not_removed, {file:",
                     "var names = {acct: box.getAttribute('data-acct')", "fmtS(T.fmt_running, names)", "fmtS(T.attach_running, {file: file, acct:", "fmtS(T.attach_new_running, {file:",
                     "fmtS(T.attach_added, {acct:", "fmtS(T.refresh_running, {folder:"):
            self.assertIn(said, self.page)
        for bare in ("esc(T.held_reopen)", "esc(T.bal_go)", "T.ai_ask1 :", "esc(T.q_same_day_acct)",
                     "msg.textContent = T.attach_running", "T.attach_added;", "{}, T.refresh_running,"):
            self.assertNotIn(bare, self.page)

    def test_new_names_reach_the_page(self):
        js = strings.js_strings("zh")
        for k in ("attach_new_running", "fmt_running", "bal_go0", "q_same_day_acct_na", "q_do_money_one"):
            self.assertIn(k, js, k)


if __name__ == "__main__":
    unittest.main()
