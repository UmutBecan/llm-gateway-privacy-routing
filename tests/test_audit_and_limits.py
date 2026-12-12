import json
import random
import unittest

from privacy_gateway import AuditLog, CircuitBreaker, RateLimiter, TenantPolicy
from privacy_gateway import synthetic as syn
from tests.helpers import FakeClock, build, msg


class AuditTests(unittest.TestCase):
    def test_I6_no_content_in_audit_log(self):
        gw, local, us, eu, audit = build()
        rng = random.Random(9)
        canaries = [syn.national_id(rng), syn.iban(rng), syn.card(rng), "user77@example.com", "salary"]
        for v in canaries:
            gw.route(msg(f"value {v}"))
        gw.route(msg("Explain RAID 10."))
        raw = open(audit.path, encoding="utf-8").read()
        for v in canaries + ["RAID"]:
            self.assertNotIn(v, raw)
            self.assertNotIn(v.replace(" ", ""), raw)

    def test_every_request_is_recorded_with_decision(self):
        gw, local, us, eu, audit = build(local_fail="transient")
        gw.route(msg("Explain RAID 10."))
        gw.route(msg("the patient diagnosis"))
        lines = [json.loads(x) for x in open(audit.path, encoding="utf-8")]
        self.assertEqual([x["decision"] for x in lines], ["answered", "refused_sensitive_no_local"])
        self.assertEqual(lines[1]["categories"], ["health"])
        for x in lines:
            self.assertEqual(set(x), {"ts", "request_id", "tenant", "decision", "provider", "categories", "content_hmac"})

    def test_hmac_is_keyed(self):
        a = AuditLog("x.jsonl", b"k" * 16).fingerprint("+90 555 123 45 67")
        b = AuditLog("x.jsonl", b"j" * 16).fingerprint("+90 555 123 45 67")
        self.assertNotEqual(a, b)
        with self.assertRaises(ValueError):
            AuditLog("x.jsonl", b"short")


class LimitTests(unittest.TestCase):
    def test_rate_limit_per_minute_and_day(self):
        clock = FakeClock()
        rl = RateLimiter(per_minute=2, per_day=3, clock=clock)
        self.assertTrue(rl.try_acquire()); self.assertTrue(rl.try_acquire())
        self.assertFalse(rl.try_acquire())
        clock.advance(61)
        self.assertTrue(rl.try_acquire())
        clock.advance(61)
        self.assertFalse(rl.try_acquire())          # daily cap of 3 reached
        clock.advance(86400)
        self.assertTrue(rl.try_acquire())

    def test_gateway_refuses_over_limit_and_records_it(self):
        clock = FakeClock()
        tenants = {"default": TenantPolicy("default", per_minute=1, per_day=10)}
        gw, local, us, eu, audit = build(tenants=tenants, clock=clock)
        self.assertTrue(gw.route(msg("a")).ok)
        r = gw.route(msg("b"))
        self.assertEqual(r.decision, "refused_rate_limit")
        self.assertEqual(len(us.received), 1)

    def test_circuit_breaker_states(self):
        clock = FakeClock()
        br = CircuitBreaker(threshold=2, cooldown=30, clock=clock)
        br.failure(); self.assertEqual(br.state, "closed")
        br.failure(); self.assertEqual(br.state, "open"); self.assertFalse(br.allow())
        clock.advance(30); self.assertEqual(br.state, "half_open")
        br.failure(); self.assertEqual(br.state, "open")
        clock.advance(30); br.success(); self.assertEqual(br.state, "closed")

    def test_open_breaker_skips_provider(self):
        clock = FakeClock()
        gw, local, us, eu, _ = build(cloud_fail="transient", clock=clock, breaker_threshold=1)
        gw.route(msg("Explain RAID 10."))          # both clouds fail once -> open
        n_us = len(us.received)
        r = gw.route(msg("Explain RAID 10."))
        self.assertEqual(len(us.received), n_us)   # skipped while open
        self.assertEqual(r.provider, "local-llm")


if __name__ == "__main__":
    unittest.main()
