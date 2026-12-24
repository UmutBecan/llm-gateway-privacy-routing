"""Every example in the README "Not detected" table must really be missed.

When a rule starts to catch one, this test fails: remove that row from the README.
"""
import os
import re
import unittest

from privacy_gateway import Classifier, Policy

ROOT = os.path.join(os.path.dirname(__file__), "..")


class ReadmeMisses(unittest.TestCase):
    def test_listed_examples_are_not_detected(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            table = f.read().split("**Not detected.**")[1].split("What to do:")[0]
        examples = re.findall(r"^\| `([^`]+)` \|", table, re.M)
        self.assertGreaterEqual(len(examples), 10)
        classifier = Classifier(Policy.from_file(os.path.join(ROOT, "examples", "policy.json")).keywords)
        for text in examples:
            with self.subTest(text=text):
                self.assertFalse(classifier.classify(text).sensitive)


if __name__ == "__main__":
    unittest.main()
