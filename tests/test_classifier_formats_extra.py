"""Card numbers and IBANs next to other text, or with hyphens.

Values are published test or example numbers, or made up from them. None are real accounts.
"""
import unittest

from privacy_gateway.classifier import IBAN_LENGTHS, Classifier


class FormatTests(unittest.TestCase):
    def setUp(self):
        self.c = Classifier()

    def check(self, texts, category):
        for text in texts:
            with self.subTest(text=text):
                self.assertEqual((category,) if category else (), self.c.classify(text).categories)

    def test_card_followed_by_more_digits(self):
        self.check([
            "card 4111 1111 1111 1111 12/27",
            "card 4111-1111-1111-1111 12-27",
            "card 4111111111111111 12 27",
            "card 4111 1111 1111 1111 2027",
            "card 3782 822463 10005 12/27",
        ], "payment_card")

    def test_card_with_one_digit_changed_stays_undetected(self):
        self.check([
            "card 4111 1111 1111 1112 12/27",
            "card 4111-1111-1111-1112 12-27",
            "card 4111111111111112 12 27",
        ], None)

    def test_iban_followed_by_text_or_with_hyphens(self):
        self.check([
            "Pay BE68 5390 0754 7034 now",
            "Pay BE68 5390 0754 7034 to me",
            "pay be68 5390 0754 7034 now",
            "Pay BE68-5390-0754-7034-now",
            "Pay NO93 8601 1117 947 now",
            "Pay DE89 3704 0044 0532 0130 00 now",
            "TR33-0006-1005-1978-6457-8413-26",
            "TR33 0006 1005 1978 6457 8413 26 today",
        ], "iban")

    def test_iban_with_one_digit_changed_stays_undetected(self):
        self.check([
            "Pay BE68 5390 0754 7035 now",
            "TR33-0006-1005-1978-6457-8413-27",
            "Pay DE89 3704 0044 0532 0130 01 now",
        ], None)

    def test_reference_joined_by_hyphen_does_not_hide_the_iban(self):
        self.check(["PO12-BE68 5390 0754 7034"], "iban")

    def test_known_country_with_wrong_length_is_not_an_iban(self):
        # Passes mod-97 as a whole, but is one character longer than a Belgian IBAN.
        self.check(["BE70 5390 0754 7034 1"], None)

    def test_country_not_in_the_table_keeps_the_whole_match_check(self):
        self.assertNotIn("ZZ", IBAN_LENGTHS)
        self.check(["ZZ68 5390 0754 7034"], None)
        self.check(["ZZ80 5390 0754 7034"], "iban")
        self.check(["ZZ80 5390 0754 7034 now", "ZZ80-5390-0754-7034"], None)

    def test_order_numbers_and_dates_stay_undetected(self):
        self.check([
            "order 1234 5678 9012 3456 78",
            "order 100200300400500600700800",
            "order 1234567890123456 2026-12-27",
            "build 20261227 143005 on 2026-12-27",
            "part AB12-3456-7890-1234",
        ], None)


if __name__ == "__main__":
    unittest.main()
