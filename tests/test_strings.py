"""strings.py — the panel's words: every key in every full language, every placeholder a name
t() can take, and a missing translation falling back to English instead of raising.
"""
import re
import unittest

import _paths  # noqa: F401
import os, sys
sys.path.insert(0, os.path.join(_paths.SKILLS, "local-app", "scripts"))
import strings
import languages


class Table(unittest.TestCase):
    def test_every_key_has_every_full_language_and_no_unknown_one(self):
        for table in (strings.S, strings.W):
            for k, row in table.items():
                self.assertTrue(set(row) <= set(languages.CODES), k)
                for lang in languages.full():
                    self.assertIsNotNone(row.get(lang), (k, lang))
                self.assertIsInstance(row["en"], str, k)

    def test_no_key_is_written_twice(self):
        # A dict literal keeps the last of two equal keys and says nothing: the setup's "Not now"
        # read "Skip", the word of the button that leaves the setup, once both were w_skip (1.3.0)
        import ast
        tree = ast.parse(open(strings.__file__, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
                twice = sorted({k for k in keys if keys.count(k) > 1}, key=str)
                self.assertEqual(twice, [], f"line {node.lineno}")

    def test_no_placeholder_shadows_the_helpers_parameters(self):
        # t(lang, key, **kw): a placeholder called key or lang crashed the panel (2026-11-07)
        for table in (strings.S, strings.W):
            for k, row in table.items():
                for text in row.values():  # noqa: B007
                    for ph in re.findall(r"\{(\w+)\}", text):
                        self.assertNotIn(ph, ("lang", "key"), f"{k}: {{{ph}}}")

    def test_every_language_uses_the_english_placeholders(self):
        for table in (strings.S, strings.W):
            for k, row in table.items():
                for lang, text in row.items():
                    self.assertTrue(languages.same_placeholders(k, row["en"], text), (k, lang))

    def test_a_count_takes_the_form_its_language_says(self):
        self.assertEqual(strings.t("en", "done_files", n=1), "1 file")
        self.assertEqual(strings.t("en", "done_files", n=0), "0 files")
        self.assertEqual(strings.t("fr", "done_files", n=0), "0 fichier")
        self.assertEqual(strings.t("fr", "done_files", n=2), "2 fichiers")
        self.assertEqual(strings.t("zh", "done_files", n=3), "3 份文件")


class Lookup(unittest.TestCase):
    def test_formats_and_falls_back(self):
        self.assertEqual(strings.t("zh", "v_name_1"), "获取文件")
        self.assertIn("2", strings.t("en", "missing", doc="Chequing", n=2, months="Oct, Nov"))
        self.assertEqual(strings.t("xx", "v_name_1"), strings.t("en", "v_name_1"))
        self.assertEqual(strings.t("fr", "q_unsure"), "Je ne sais pas")
        self.assertEqual(strings.t("en", "no-such-key"), "no-such-key")

    def test_month_names(self):
        self.assertEqual(strings.months("en", ["2026-10", "2026-11"]), "Oct, Nov")
        self.assertEqual(strings.months("zh", ["2026-01"]), "1月")
        self.assertEqual(strings.months("zh", ["2026-01", "2026-02"]), "1月、2月")
        self.assertEqual(strings.day("fr", "2026-12-01"), "1er déc.")
        self.assertEqual(strings.day("en", "2026-12-01"), "Dec 1")
        self.assertEqual(strings.wday("zh", "2026-08-11"), "8月11日（周二）")



class SystemLanguage(unittest.TestCase):
    """The first launch speaks the first of the system's languages that is a full one here, else
    English, never two at once (languages.system)."""
    def lang_for(self, out):
        from unittest import mock
        import subprocess
        with mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, out, "")):
            return languages.system()

    def test_chinese_first_is_chinese(self):
        self.assertEqual(self.lang_for('(\n    "zh-Hans-CA",\n    "en-CA"\n)'), "zh")

    def test_english_first_is_english_even_with_chinese_after(self):
        self.assertEqual(self.lang_for('(\n    "en-CA",\n    "zh-Hans-CA"\n)'), "en")

    def test_french_first_is_french(self):
        self.assertEqual(self.lang_for('(\n    "fr-CA",\n    "en-CA"\n)'), "fr")

    def test_a_language_we_do_not_have_in_full_is_passed_over(self):
        self.assertEqual(self.lang_for('(\n    "de-DE",\n    "en-CA"\n)'), "en")
        self.assertEqual(self.lang_for('(\n    "de-DE",\n    "zh-Hans-CA"\n)'), "zh")

    def test_only_languages_we_have_is_english(self):
        self.assertEqual(self.lang_for('(\n    "de-DE",\n    "es-ES"\n)'), "en")

    def test_the_launcher_has_one_language_per_string(self):
        for k in ("welcome", "create_folder", "open_folder", "choose_again", "quit", "choose_prompt",
                  "not_a_folder", "your_folder"):
            self.assertNotIn("·", strings.t("en", k), k)
            self.assertFalse(re.search(r"[\u4e00-\u9fff]", strings.t("en", k)), k)
            self.assertTrue(re.search(r"[\u4e00-\u9fff]", strings.t("zh", k)), k)


if __name__ == "__main__":
    unittest.main()
