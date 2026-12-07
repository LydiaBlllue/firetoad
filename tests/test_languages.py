"""languages.py — the one table of languages: which one a screen speaks, which count is singular,
how a user's typed label is read in a language, and what a translation must keep.
"""
import unittest

import _paths  # noqa: F401
import languages


class Table(unittest.TestCase):
    def test_every_row_has_every_field(self):
        need = {"name", "tag", "locale", "money", "percent", "collate", "letters", "one", "mac", "site", "status"}
        for code, row in languages.LANGS.items():
            self.assertEqual(set(row), need, code)
            self.assertIn(row["status"], ("full", "draft"), code)
            self.assertIn("{n}", row["money"]); self.assertIn("{sym}", row["money"])
            self.assertIn("{n}", row["percent"])

    def test_english_is_the_base_and_full(self):
        self.assertEqual(languages.BASE, "en")
        self.assertEqual(languages.full()[0], "en")
        self.assertIn("zh", languages.full())

    def test_french_is_full(self):
        self.assertIn("fr", languages.full())

    def test_a_draft_is_known_but_not_in_the_list(self):
        from unittest import mock
        with mock.patch.dict(languages.LANGS["fr"], {"status": "draft"}):
            self.assertTrue(languages.known("fr"))
            self.assertNotIn("fr", languages.full())
            self.assertIsNone(languages.match("fr-CA"))
        self.assertFalse(languages.known("de"))

    def test_the_page_is_not_handed_the_mac_name(self):
        self.assertNotIn("mac", languages.page_table()["en"])


class Choose(unittest.TestCase):
    def test_the_users_choice_wins(self):
        self.assertEqual(languages.choose("zh"), "zh")
        self.assertEqual(languages.choose("fr"), "fr")

    def test_no_choice_is_the_systems(self):
        from unittest import mock
        with mock.patch.object(languages, "system", return_value="zh"):
            self.assertEqual(languages.choose(None), "zh")
            self.assertEqual(languages.choose("xx"), "zh")

    def test_a_system_tag_names_a_full_language_only(self):
        self.assertEqual(languages.match("zh-Hans-CA"), "zh")
        self.assertEqual(languages.match("en_CA.UTF-8"), "en")
        self.assertEqual(languages.match("fr_CA.UTF-8"), "fr")
        self.assertIsNone(languages.match("de-DE"))
        self.assertIsNone(languages.match(""))

    def test_a_page_tag_names_any_known_language(self):
        self.assertEqual(languages.of_tag("fr-CA"), "fr")
        self.assertEqual(languages.of_tag("zh-CN"), "zh")
        self.assertEqual(languages.of_tag("de"), "en")
        self.assertEqual(languages.of_tag(None), "en")


class Plural(unittest.TestCase):
    def test_each_language_says_which_counts_are_one(self):
        self.assertEqual(languages.plural("en", 1), "one")
        self.assertEqual(languages.plural("en", 0), "many")
        self.assertEqual(languages.plural("fr", 0), "one")
        self.assertEqual(languages.plural("fr", 2), "many")
        self.assertEqual(languages.plural("xx", 1), "one")
        self.assertEqual(languages.plural("en", "?"), "many")


class Numbers(unittest.TestCase):
    def test_each_language_writes_money_its_way(self):
        self.assertEqual(languages.cash("en", 1234.5), "$1,234.50")
        self.assertEqual(languages.cash("zh", -48.15), "\u2212$48.15")
        self.assertEqual(languages.cash("fr", -1234.5), "\u22121\u00a0234,50\u00a0$")
        self.assertEqual(languages.number("fr", 0.5, 1), "0,5")
        self.assertEqual(languages.number("en", 1e6), "1,000,000")


class Own(unittest.TestCase):
    rec = {"name": "Bonds", "translations": {"zh": {"name": "债券"}, "fr": {"name": ""}}}

    def test_a_translation_is_read_in_its_language(self):
        self.assertEqual(languages.own(self.rec, "name", "zh"), "债券")

    def test_otherwise_as_typed(self):
        self.assertEqual(languages.own(self.rec, "name", "en"), "Bonds")
        self.assertEqual(languages.own(self.rec, "name", "fr"), "Bonds")   # empty is not a translation
        self.assertEqual(languages.own({"name": "X"}, "name", "zh"), "X")

    def test_editor_only_fields(self):
        self.assertTrue(languages.editor_only("note"))
        self.assertTrue(languages.editor_only("zh_why"))
        self.assertFalse(languages.editor_only("name"))
        self.assertFalse(languages.editor_only("translations"))


class Placeholders(unittest.TestCase):
    def test_a_translation_keeps_the_english_placeholders(self):
        self.assertTrue(languages.same_placeholders("k", "{n} files in {month}", "{month} 有 {n} 份文件"))
        self.assertFalse(languages.same_placeholders("k", "{n} files in {month}", "{n} 份文件"))

    def test_a_singular_row_may_say_its_count(self):
        self.assertTrue(languages.same_placeholders("k_one", "One file", "{n} fichier"))
        self.assertFalse(languages.same_placeholders("k_many", "Files", "{n} fichiers"))

    def test_an_empty_string_is_a_value(self):
        self.assertFalse(languages.missing({"en": " ", "zh": ""}, "zh"))
        self.assertTrue(languages.missing({"en": " "}, "fr"))
        self.assertEqual(languages.text({"en": "a"}, "fr"), "a")
        self.assertEqual(languages.gaps({"a": {"en": "x"}, "b": {"en": "y", "fr": "z"}}, "fr"), ["a"])


if __name__ == "__main__":
    unittest.main()
