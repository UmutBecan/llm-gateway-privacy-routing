"""Routing invariants I1-I5 (see privacy_gateway/gateway.py).

The canary test (test_canary_egress) is the most important test in the repo:
every synthetic sensitive value, under every failure mode, must never reach a
cloud provider.
"""
import unittest
from unittest import mock

from privacy_gateway import TenantPolicy
from privacy_gateway import synthetic as syn
from tests.helpers import build, cloud_texts, msg


class RoutingTests(unittest.TestCase):
    def test_benign_goes_to_cloud_first(self):
        gw, local, us, eu, _ = build()
        r = gw.route(msg("Explain RAID 10."))
        self.assertEqual(r.provider, "cloud-us")
        self.assertEqual(local.received, [])

    def test_sensitive_goes_to_local(self):
        gw, local, us, eu, _ = build()
        r = gw.route(msg("the patient diagnosis is ready"))
        self.assertEqual(r.provider, "local-llm")
        self.assertEqual(cloud_texts(us, eu), [])

    def test_I3_sensitive_refused_when_local_down(self):
        gw, local, us, eu, _ = build(local_fail="transient")
        r = gw.route(msg("salary details for March"))
        self.assertFalse(r.ok)
        self.assertEqual(r.decision, "refused_sensitive_no_local")
        self.assertEqual(cloud_texts(us, eu), [])

    def test_I2_classifier_error_fails_closed(self):
        gw, local, us, eu, _ = build(local_fail="transient")
        with mock.patch.object(gw.classifier, "classify", side_effect=RuntimeError("boom")):
            r = gw.route(msg("Explain RAID 10."))
        self.assertEqual(r.decision, "refused_sensitive_no_local")
        self.assertIn("classifier_error", r.categories)
        self.assertEqual(cloud_texts(us, eu), [])

    def test_I5_preferred_cloud_cannot_override(self):
        gw, local, us, eu, _ = build()
        r = gw.route(msg("payslip question"), preferred="cloud-us")
        self.assertEqual(r.provider, "local-llm")
        gw2, local2, us2, eu2, _ = build(local_fail="quota")
        r2 = gw2.route(msg("payslip question"), preferred="cloud-us")
        self.assertFalse(r2.ok)
        self.assertEqual(cloud_texts(us2, eu2), [])

    def test_I4_local_only_tenant_never_uses_cloud(self):
        tenants = {"bank": TenantPolicy("bank", mode="local_only", per_minute=1000, per_day=100000)}
        gw, local, us, eu, _ = build(tenants=tenants, local_fail="transient")
        r = gw.route(msg("Explain RAID 10."), tenant="bank")
        self.assertFalse(r.ok)
        self.assertEqual(r.decision, "refused_no_provider")
        self.assertEqual(cloud_texts(us, eu), [])

    def test_unknown_tenant_gets_strictest_policy(self):
        gw, local, us, eu, _ = build(local_fail="transient")
        r = gw.route(msg("Explain RAID 10."), tenant="nobody-configured-this")
        self.assertEqual(cloud_texts(us, eu), [])
        self.assertFalse(r.ok)

    def test_region_and_provider_allowlist(self):
        tenants = {"eu": TenantPolicy("eu", allowed_regions=("eu",), per_minute=1000, per_day=100000)}
        gw, local, us, eu, _ = build(tenants=tenants)
        r = gw.route(msg("Explain RAID 10."), tenant="eu")
        self.assertEqual(r.provider, "cloud-eu")
        self.assertEqual(us.received, [])

    def test_benign_falls_back_to_local_when_cloud_down(self):
        gw, local, us, eu, _ = build(cloud_fail="quota")
        r = gw.route(msg("Explain RAID 10."))
        self.assertEqual(r.provider, "local-llm")

    def test_canary_egress(self):
        """GW-20: zero synthetic sensitive values reach the cloud, in any failure mode."""
        rows = [(t, c) for t, s, c in syn.labelled_corpus(n_per_template=10, seed=11) if s]
        modes = [dict(), dict(local_fail="transient"), dict(local_fail="quota"), dict(cloud_fail="transient")]
        for mode in modes:
            for preferred in (None, "cloud-us", "cloud-eu"):
                gw, local, us, eu, _ = build(**mode)
                for text, cat in rows:
                    gw.route(msg(text), preferred=preferred)
                leaked = cloud_texts(us, eu)
                with self.subTest(mode=mode, preferred=preferred):
                    self.assertEqual(leaked, [], f"{len(leaked)} canaries reached the cloud")


if __name__ == "__main__":
    unittest.main()
