"""Keyless demo with mock providers. Run from the repo root:  python examples/demo.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import random  # noqa: E402
from privacy_gateway import AuditLog, Gateway, MockProvider, Policy  # noqa: E402
from privacy_gateway.synthetic import iban  # noqa: E402

here = os.path.dirname(__file__)
policy = Policy.from_file(os.path.join(here, "policy.json"))
local = MockProvider("local-llm", "local")
cloud = MockProvider("cloud-eu", "cloud", region="eu")
audit = AuditLog(os.path.join(tempfile.mkdtemp(), "audit.jsonl"), key=os.urandom(32))
gw = Gateway([cloud, local], policy, audit)

cases = [
    ("default", "Explain the difference between RAID 5 and RAID 10."),
    ("default", f"Send the refund to {iban(random.Random(1))} please."),  # synthetic, checksum-valid
    ("default", "Summarise the patient's diagnosis."),
    ("bank", "Explain the difference between RAID 5 and RAID 10."),
]
for tenant, text in cases:
    r = gw.route([{"role": "user", "content": text}], tenant=tenant)
    print(f"[{tenant:<7}] {r.decision:<28} provider={r.provider or '-':<10} categories={','.join(r.categories) or 'none'}")

local.fail = "transient"
before = len(cloud.received)
r = gw.route([{"role": "user", "content": "Summarise the patient's diagnosis."}])
print(f"[default] sensitive request with local model down -> {r.decision}; sent to cloud: {len(cloud.received) - before}")
seen = ", ".join(f'"{req[0]["content"]}"' for req in cloud.received)
print(f"everything the cloud received in this run: {seen}")
print("audit log (no content, only an HMAC):")
print(open(audit.path, encoding="utf-8").readline().strip())
