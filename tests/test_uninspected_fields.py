"""Only `role` and text `content` are inspected. Any other field keeps the request off the cloud."""
import json
import random
import unittest

from privacy_gateway.synthetic import iban
from tests.helpers import build

IBAN = iban(random.Random(1))
CASES = {
    "tool call arguments": {"role": "assistant", "content": "ok", "tool_calls": [
        {"function": {"name": "refund", "arguments": json.dumps({"iban": IBAN})}}]},
    "name": {"role": "user", "content": "ok", "name": IBAN},
    "unknown field": {"role": "user", "content": "ok", "metadata": {"note": IBAN}},
    "content parts": {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]},
    "empty content": {"role": "assistant", "content": None},
    "text in role": {"role": IBAN, "content": "ok"},
    "role that is not text": {"role": ["user"], "content": "ok"},
}


class UninspectedFieldTests(unittest.TestCase):
    def test_never_reaches_the_cloud(self):
        for name, message in CASES.items():
            for fail in (None, "transient"):
                with self.subTest(case=name, local_fail=fail):
                    gw, local, us, eu, _ = build(local_fail=fail)
                    r = gw.route([{"role": "user", "content": "Explain RAID 10."}, message], preferred="cloud-us")
                    self.assertEqual(us.received + eu.received, [])
                    self.assertIn("uninspected_field", r.categories)
                    self.assertEqual(r.decision, "refused_sensitive_no_local" if fail else "answered")

    def test_plain_messages_still_use_the_cloud(self):
        for role in ("system", "developer", "user", "assistant", "tool", "function"):
            with self.subTest(role=role):
                gw, local, us, eu, _ = build()
                r = gw.route([{"role": role, "content": "Explain RAID 10."}])
                self.assertEqual(r.provider, "cloud-us")

    def test_message_without_role_still_works(self):
        gw, local, us, eu, _ = build()
        self.assertEqual(gw.route([{"content": "Explain RAID 10."}]).provider, "cloud-us")

    def test_detected_categories_are_kept(self):
        gw, *_ = build()
        r = gw.route([{"role": "user", "content": "Refund to " + IBAN, "name": "x"}])
        self.assertEqual(set(r.categories), {"iban", "uninspected_field"})


if __name__ == "__main__":
    unittest.main()
