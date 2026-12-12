"""Synthetic test data. Every value is generated and checksum-valid; none belongs to a real person.

Used by the tests and by eval/classifier_eval.py. Deterministic for a given seed.
"""
from __future__ import annotations

import random


def national_id(rng: random.Random) -> str:
    d = [rng.randint(1, 9)] + [rng.randint(0, 9) for _ in range(8)]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    d.append(d10)
    d.append(sum(d) % 10)
    return "".join(map(str, d))


def iban(rng: random.Random, country: str = "TR") -> str:
    bban = "".join(str(rng.randint(0, 9)) for _ in range(22))
    num = "".join(str(int(c, 36)) for c in bban + country + "00")
    check = 98 - int(num) % 97
    raw = f"{country}{check:02d}{bban}"
    return " ".join(raw[i:i + 4] for i in range(0, len(raw), 4))


def card(rng: random.Random) -> str:
    body = [4] + [rng.randint(0, 9) for _ in range(14)]
    total = 0
    for i, x in enumerate(reversed(body)):
        if i % 2 == 0:
            x *= 2
            if x > 9:
                x -= 9
        total += x
    body.append((10 - total % 10) % 10)
    s = "".join(map(str, body))
    return " ".join(s[i:i + 4] for i in range(0, 16, 4))


def email(rng: random.Random) -> str:
    return f"user{rng.randint(100, 999)}@example.com"


def phone(rng: random.Random) -> str:
    return f"+90 555 {rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}"


def secret(rng: random.Random) -> str:
    return "sk-" + "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(32))


SENSITIVE_TEMPLATES = [
    ("national_id", "Kimlik numaram {v}, başvuruyu kontrol eder misin?"),
    ("national_id", "Check this record: {v}"),
    ("iban", "Please send the refund to {v} today."),
    ("iban", "Havaleyi {v} hesabına yap."),
    ("payment_card", "My card {v} was charged twice."),
    ("email", "Write a reply to {v} about the invoice."),
    ("phone", "Call me back on {v} after five."),
    ("credential", "Here is the key {v}, why does the request fail?"),
    ("credential", "db password={v}"),
    ("health", "Summarise the patient's diagnosis and prescription."),
    ("health", "Hastanın teşhis notunu özetle."),
    ("finance", "Explain the deductions on my payslip and salary."),
    ("finance", "Hesap ekstremdeki harcamaları grupla."),
]

BENIGN = [
    "Explain the difference between RAID 5 and RAID 10.",
    "Write a short welcome message for new team members.",
    "What is a good naming convention for VLANs?",
    "Draft an agenda for a 30 minute vendor review.",
    "Bir değişiklik yönetimi sürecinin adımlarını sırala.",
    "Explain what a circuit breaker does in a distributed system.",
    "Summarise ITIL incident management in five bullet points.",
    "Order 12345 was shipped on 2026-03-04.",
    "The build number is 20261212001.",
    "Room 4111 is booked for the meeting at 14:00.",
    "Convert 1500 meters to miles.",
    "Yedekleme politikası için bir kontrol listesi hazırla.",
]

_GEN = {"national_id": national_id, "iban": iban, "payment_card": card, "email": email,
        "phone": phone, "credential": secret}


def labelled_corpus(n_per_template: int = 20, seed: int = 7) -> list[tuple[str, bool, str]]:
    """Returns (text, is_sensitive, category) rows."""
    rng = random.Random(seed)
    rows: list[tuple[str, bool, str]] = []
    for cat, tpl in SENSITIVE_TEMPLATES:
        for _ in range(n_per_template if "{v}" in tpl else 1):
            v = _GEN[cat](rng) if "{v}" in tpl else ""
            rows.append((tpl.format(v=v), True, cat))
    for text in BENIGN:
        rows.append((text, False, "benign"))
    # Near misses: digit strings that look like IDs/cards but fail the checksum.
    for _ in range(n_per_template):
        nid = national_id(rng)
        bad = nid[:10] + str((int(nid[10]) + 1) % 10)
        rows.append((f"Ticket reference {bad} is closed.", False, "near_miss"))
        c = card(rng).replace(" ", "")
        badc = c[:15] + str((int(c[15]) + 1) % 10)
        rows.append((f"Serial {badc} passed QA.", False, "near_miss"))
    return rows
