"""What was inspected is what is sent."""
import enum
import json
import random
import unittest

from privacy_gateway import ProviderError
from privacy_gateway.synthetic import iban
from tests.helpers import build, msg

IBAN = iban(random.Random(1))


class Prompt(str, enum.Enum):
    REFUND = "Refund to " + IBAN


class SnapshotTests(unittest.TestCase):
    def test_str_subclass_is_not_trusted_as_text(self):
        gw, local, us, eu, _ = build()
        r = gw.route([{"role": "user", "content": Prompt.REFUND}])
        self.assertEqual(us.received + eu.received, [])
        self.assertIn("uninspected_field", r.categories)

    def test_history_changed_during_a_failing_call_is_not_forwarded(self):
        gw, local, us, eu, _ = build()
        history = msg("Explain RAID 10.")

        def slow_failure(messages):
            history.append({"role": "user", "content": "Refund to " + IBAN})
            history[0]["content"] = messages[0]["content"] = IBAN
            raise ProviderError("transient", "timeout")

        us.call = slow_failure
        r = gw.route(history, preferred="cloud-us")
        self.assertEqual(r.provider, "cloud-eu")
        self.assertEqual(eu.received, [msg("Explain RAID 10.")])

    def test_one_shot_iterable_is_classified(self):
        gw, local, us, eu, _ = build()
        r = gw.route(m for m in msg("Refund to " + IBAN))
        self.assertEqual((r.provider, us.received + eu.received), ("local-llm", []))
        self.assertEqual(local.received, [msg("Refund to " + IBAN)])

    def test_text_with_a_lone_surrogate_still_gets_an_audit_line(self):
        gw, *_, audit = build()
        self.assertTrue(gw.route(msg("RAID \ud800")).ok)
        with open(audit.path, encoding="utf-8") as f:
            self.assertEqual(json.loads(f.read())["decision"], "answered")


if __name__ == "__main__":
    unittest.main()
