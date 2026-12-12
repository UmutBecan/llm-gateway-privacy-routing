import random
import unittest

from privacy_gateway.classifier import Classifier, iban_ok, luhn_ok, tr_national_id_ok
from privacy_gateway import synthetic as syn
from tests.helpers import KEYWORDS


class ChecksumTests(unittest.TestCase):
    def test_generated_values_pass_their_checksums(self):
        rng = random.Random(1)
        for _ in range(200):
            self.assertTrue(tr_national_id_ok(syn.national_id(rng)))
            self.assertTrue(iban_ok(syn.iban(rng)))
            self.assertTrue(luhn_ok(syn.card(rng)))

    def test_one_changed_digit_fails(self):
        rng = random.Random(2)
        nid = syn.national_id(rng)
        self.assertFalse(tr_national_id_ok(nid[:10] + str((int(nid[10]) + 1) % 10)))
        self.assertFalse(tr_national_id_ok("0" + nid[1:]))  # cannot start with 0
        ib = syn.iban(rng).replace(" ", "")
        self.assertFalse(iban_ok(ib[:-1] + str((int(ib[-1]) + 1) % 10)))


class ClassifierTests(unittest.TestCase):
    def setUp(self):
        self.c = Classifier(KEYWORDS)

    def test_categories(self):
        rng = random.Random(3)
        cases = {
            "national_id": f"ID {syn.national_id(rng)}",
            "iban": f"pay to {syn.iban(rng)}",
            "payment_card": f"card {syn.card(rng)}",
            "email": "mail user1@example.com",
            "phone": "call +90 555 123 45 67",
            "credential": "token sk-" + "a" * 30,
            "health": "the patient diagnosis",
            "finance": "my salary slip",
        }
        for cat, text in cases.items():
            with self.subTest(cat=cat):
                r = self.c.classify(text)
                self.assertTrue(r.sensitive)
                self.assertIn(cat, r.categories)

    def test_benign_and_near_misses_are_not_sensitive(self):
        for text in syn.BENIGN:
            with self.subTest(text=text):
                self.assertFalse(self.c.classify(text).sensitive)

    def test_non_string_raises(self):
        with self.assertRaises(TypeError):
            self.c.classify(None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
