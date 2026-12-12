import os
import tempfile

from privacy_gateway import AuditLog, Gateway, MockProvider, Policy, TenantPolicy

KEY = b"test-key-0123456789abcdef"
# Same keyword lists as the shipped example policy, so the tests exercise what users copy.
KEYWORDS = Policy.from_file(os.path.join(os.path.dirname(__file__), "..", "examples", "policy.json")).keywords


class FakeClock:
    def __init__(self, t: float = 1_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, s: float) -> None:
        self.t += s


def build(local_fail=None, cloud_fail=None, tenants=None, clock=None, breaker_threshold=3):
    tmp = tempfile.mkdtemp(prefix="pgw-")
    local = MockProvider("local-llm", "local", fail=local_fail)
    cloud_a = MockProvider("cloud-us", "cloud", region="us", fail=cloud_fail)
    cloud_b = MockProvider("cloud-eu", "cloud", region="eu", fail=cloud_fail)
    pol = Policy(tenants=tenants or {"default": TenantPolicy("default", per_minute=1000, per_day=100000)},
                 keywords=KEYWORDS)
    audit = AuditLog(os.path.join(tmp, "audit.jsonl"), KEY)
    gw = Gateway([cloud_a, cloud_b, local], pol, audit, breaker_threshold=breaker_threshold, clock=clock)
    return gw, local, cloud_a, cloud_b, audit


def msg(text):
    return [{"role": "user", "content": text}]


def cloud_texts(*providers):
    return [m["content"] for p in providers for req in p.received for m in req]
