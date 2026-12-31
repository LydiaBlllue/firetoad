"""Which account a question's card names (2026-12-16, testing 1.11.2, #204).

An older open question said where it came from as "Chequing statement to Sep 5": the document's
key less its number. Once a Wealthsimple account also called Chequing was attached, the word named
two documents, the panel lost the account and said "Into your Chequing" — the other one's name.
A question now carries its account's key; an older one is named by the ledger its credit lands in;
and a word two documents share names none, rather than the wrong one."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths
import layout
import update

sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import panel  # noqa: E402


class TheCardsAccount(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="ft_qacct_")
        layout.ensure(self.ws)
        reg = {"accounts": [
            {"key": "bmo-chq", "inst": "BMO", "name": "Primary Chequing", "id": "0000004471", "kind": "Chequing", "ledger": "chequing.csv"},
            {"key": "ws-chq", "inst": "Wealthsimple", "name": "Chequing", "id": "WK1ABCD23CAD", "kind": "Chequing", "ledger": "ws_cash.csv"}],
            "documents": [{"key": "Chequing 4471", "covers": ["bmo-chq"], "file": "<Month D, YYYY>.pdf"},
                          {"key": "Chequing", "covers": ["ws-chq"], "file": "cash-activities-<date>.csv"}]}
        json.dump(reg, open(layout.path(self.ws, "accounts.json"), "w", encoding="utf-8"))
        self.names = panel.doc_names(self.ws)

    def tearDown(self):
        shutil.rmtree(self.ws, ignore_errors=True)

    def acct(self, item):
        return panel.qdata({"items": [dict({"n": 1, "kind": "transfer", "key": "t:x"}, **item)]}, "en", self.names, self.ws)["items"][0].get("acct")

    def test_a_word_two_documents_share_names_no_account(self):
        self.assertEqual(self.names.get("Chequing"), "")
        self.assertEqual(self.acct({"source": "Chequing statement to Sep 5, Aug 11"}), "")

    def test_an_older_credit_is_named_by_the_ledger_it_lands_in(self):
        self.assertEqual(self.acct({"source": "Chequing statement to Sep 5, Aug 11", "credit": {"ledger": "chequing.csv"}}),
                         "Primary Chequing ·4471")

    def test_money_in_with_no_row_is_still_named_by_its_words(self):
        # `credit` is the row a credit lands on, or only True: money in (choices_for)
        self.assertEqual(self.acct({"source": "Primary Chequing ·4471 statement to Sep 5", "credit": True}), "Primary Chequing ·4471")

    def test_a_question_names_its_account_by_key(self):
        ws = json.load(open(layout.path(self.ws, "accounts.json"), encoding="utf-8"))["accounts"][1]
        self.assertEqual(self.acct({"source": "Primary Chequing ·4471 statement to Dec 14, Dec 1", "account": "ws-chq"}),
                         panel.naming.account(ws))

    def test_a_source_that_already_says_the_account_is_kept(self):
        self.assertEqual(self.acct({"source": "Primary Chequing ·4471 statement to Sep 5, Aug 11"}), "Primary Chequing ·4471")

    def test_the_page_says_none_when_the_server_names_none(self):
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        self.assertIn("(it.acct != null ? it.acct : acctOf(it.source))", page)
        self.assertNotIn("(it.acct || acctOf(it.source))", page)

    def test_only_money_that_moved_is_said_to_go_in_or_out(self):
        # a missing statement read "Out of your Savings …, 2026-06-06 to 2026-07-05." over money in
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        said = [line for line in page.splitlines() if "T.q_out_of" in line]
        self.assertEqual(len(said), 1)
        self.assertIn("(it.kind === 'merchant' || it.kind === 'transfer')", said[0])

    def test_a_missing_statement_counts_as_nothing_meanwhile(self):
        # it read "Until you answer, it counts as I'll download it."
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        said = [line for line in page.splitlines() if "T.q_for_now" in line]
        self.assertEqual(len(said), 1)
        self.assertIn("(it.kind === 'transfer' || it.kind === 'fire')", said[0])

    def test_a_missing_statement_can_be_put_off_or_added_on_step_1(self):
        gap = {"kind": "statement", "n": 1, "facts": {"kind": "statement", "doc": "Savings ·9032", "from": "2026-06-06", "to": "2026-07-05", "diff": 1}}
        it = panel.qdata({"items": [gap]}, "zh", self.names, self.ws)["items"][0]
        self.assertEqual([it["labels"][c] for c in it["choices"]], ["稍后下载", "无法获取"])
        page = open(os.path.join(_paths.ROOT, "templates", "panel", "panel.html"), encoding="utf-8").read()
        self.assertIn("if (it.kind === 'statement' && !FIRST)", page)   # the first import has no step 1
        self.assertIn("b1.onclick = function(){ press(1); };", page)    # goes there; it is not an answer
        # Skip would say what "I'll download it" says: asked again at the next import
        self.assertIn("if (it.kind !== 'statement') {\n        var skip = ", page)

    def gaps_asked(self, *said):
        """What an import asks of one gap, after the decisions `said` (status, answer) about it."""
        g = {"id": "SAV:2026-06-06", "account": "sav", "from": "2026-06-06", "to": "2026-07-05", "before": 1.0, "after": 2.0, "diff": 1.0}
        old = [{"kind": "statement", "gap": dict(g), "status": s, **({"answer": a} if a else {})} for s, a in said]

        class Ws:
            root, by_key, decisions = None, {}, {"decisions": old}
            def doc_for_account(self, key): return None
        plan = update.Plan()
        with mock.patch.object(update, "statements_now", lambda ws, p: []), mock.patch.object(update.statements, "gaps", lambda recs: [g]):
            update.plan_gaps(Ws(), plan)
        return len(plan.decisions), plan.gaps_again == [d for d in old if d.get("answer") == "Download"]

    def test_a_missing_statement_is_asked_until_it_cannot_be_had(self):
        self.assertEqual(self.gaps_asked(), (1, True))
        self.assertEqual(self.gaps_asked(("confirmed", "Download")), (1, True))      # later, or skipped: again
        self.assertEqual(self.gaps_asked(("confirmed", "Unavailable")), (0, True))
        self.assertEqual(self.gaps_asked(("open", None)), (0, True))                 # still waiting: not twice

    def test_a_missing_statements_question_says_its_account_period_and_change(self):
        gap = {"kind": "statement", "source": "Savings ·9032, 2026-06-06 to 2026-07-05",
               "facts": {"kind": "statement", "doc": "Savings ·9032", "from": "2026-06-06", "to": "2026-07-05", "diff": 301.56}}
        for lang in ("en", "zh", "fr"):
            text = panel.qdata({"items": [dict(gap, n=1)]}, lang, self.names, self.ws)["items"][0]["text"]
            self.assertIn("Savings ·9032", text)
            self.assertIn("301", text)
            self.assertIn(panel.day_s(lang, "2026-06-06"), text)
            self.assertIn(panel.day_s(lang, "2026-07-05"), text)
            self.assertNotIn("2026-06-06", text)

    def test_the_import_writes_the_account_beside_the_question(self):
        src = open(os.path.join(_paths.SKILLS, "update-dashboard", "scripts", "update.py"), encoding="utf-8").read()
        self.assertIn('account=acc.get("key"))', src)
        self.assertIn('"gap", "account") if d.get(k)}', src)


if __name__ == "__main__":
    unittest.main()


class TheDocumentsWord(unittest.TestCase):
    """A broker's file is said in the user's language (2026-12-16, testing 1.11.2, #208): in
    Chinese step 1 said "Wealthsimple Activities" and "Holdings", which the tool named itself and
    never translated, and a register written before has no translations to say them by."""

    def test_the_tools_own_words_are_said_in_the_users_language(self):
        old = {"key": "Holdings", "ep": "Wealthsimple", "file": "holdings-report-<date>.csv", "into": "holdings_latest.csv",
               "covers": ["a", "b"]}
        self.assertEqual(panel.doc_word("zh", old, "holdings"), "持仓报告")
        self.assertEqual(panel.doc_word("zh", dict(old, key="Activities"), "activities"), "交易记录")
        self.assertEqual(panel.doc_word("en", old, "holdings"), "Holdings")
        acts = dict(old, key="Activities", file="activities-export-<date>.csv", into="broker_activities.csv")
        self.assertEqual(panel.doc_label("zh", acts, []), "Wealthsimple 交易记录")

    def test_a_word_the_user_typed_stays(self):
        typed = {"key": "My positions", "ep": "Wealthsimple", "covers": ["a", "b"]}
        self.assertEqual(panel.doc_word("zh", typed, "holdings"), "My positions")
        said = dict(typed, translations={"zh": {"key": "我的持仓"}})
        self.assertEqual(panel.doc_word("zh", said, "holdings"), "我的持仓")

    def test_every_word_the_tool_gives_a_broker_file_has_every_language(self):
        import add_account
        import languages
        for kind, d in add_account.EXPORT_DOCS.items():
            for lang in languages.LANGS:
                if lang != "en":
                    self.assertTrue(((d.get("translations") or {}).get(lang) or {}).get("key"), (kind, lang))
