"""names.py — how an account and a document are named on every screen. One test per rule."""
import unittest
import _paths
import names


CHQ = {"key": "chq", "name": "Primary Chequing", "id": "…4471"}
TFSA = {"key": "tfsa", "name": "TFSA", "id": "HQ7TF4A21CAD"}


class Account(unittest.TestCase):

    def test_a_bank_number_adds_its_last_four_digits(self):
        self.assertEqual(names.account(CHQ), "Primary Chequing ·4471")

    def test_a_full_number_with_spaces_or_dashes_still_gives_four(self):
        self.assertEqual(names.account({"name": "Visa", "id": "4520 1234-5678 9012"}), "Visa ·9012")

    def test_an_id_with_letters_adds_nothing(self):
        self.assertEqual(names.account(TFSA), "TFSA")

    def test_no_number_adds_nothing(self):
        self.assertEqual(names.account({"name": "Home", "id": "—"}), "Home")
        self.assertEqual(names.account({"name": "Home"}), "Home")

    def test_the_name_is_never_translated(self):
        acc = dict(CHQ, translations={"zh": {"name": "支票账户"}})
        self.assertEqual(names.account(acc), "Primary Chequing ·4471")

    def test_two_cards_with_one_name_are_told_apart_by_their_digits(self):
        a = names.account({"name": "Visa", "id": "…1111"})
        b = names.account({"name": "Visa", "id": "…2222"})
        self.assertNotEqual(a, b)


class Document(unittest.TestCase):

    def test_a_one_account_document_is_that_account(self):
        doc = {"key": "Chequing 4471", "covers": ["chq"], "translations": {"zh": {"key": "支票 4471"}}}
        self.assertEqual(names.document(doc, [CHQ, TFSA], "zh"), "Primary Chequing ·4471")

    def test_a_document_of_several_accounts_keeps_its_own_name_in_the_language(self):
        doc = {"key": "Holdings", "covers": ["chq", "tfsa"], "translations": {"zh": {"key": "持仓报告"}}}
        self.assertEqual(names.document(doc, [CHQ, TFSA], "zh"), "持仓报告")
        self.assertEqual(names.document(doc, [CHQ, TFSA], "en"), "Holdings")

    def test_a_document_of_no_account_keeps_its_own_name(self):
        self.assertEqual(names.document({"key": "Pay stub", "covers": []}, [CHQ]), "Pay stub")


if __name__ == "__main__":
    unittest.main()
