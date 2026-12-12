"""Rule-based sensitivity classifier.

Deterministic on purpose: the routing decision must be explainable and testable,
so it is made by code, never by a language model. Detectors with a checksum
(IBAN mod-97, Luhn, Turkish national ID) keep false positives low; keyword
categories come from the policy file.

The classifier fails closed: if anything inside it raises, the caller treats
the request as sensitive (see Gateway.route).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---- checksum helpers -------------------------------------------------------

def luhn_ok(digits: str) -> bool:
    d = [int(c) for c in digits if c.isdigit()]
    if not 13 <= len(d) <= 19:
        return False
    total = 0
    for i, x in enumerate(reversed(d)):
        if i % 2:
            x = x * 2
            if x > 9:
                x -= 9
        total += x
    return total % 10 == 0


def iban_ok(raw: str) -> bool:
    s = re.sub(r"\s+", "", raw).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", s):
        return False
    moved = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in moved)
    return int(num) % 97 == 1


def tr_national_id_ok(s: str) -> bool:
    if not re.fullmatch(r"[1-9]\d{10}", s):
        return False
    d = [int(c) for c in s]
    if ((sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10) != d[9]:
        return False
    return sum(d[:10]) % 10 == d[10]


# ---- detectors ---------------------------------------------------------------

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# Phones need an international "+" prefix or a national "0" prefix with separators.
# Bare 10-11 digit runs are NOT treated as phones (they collide with order and build
# numbers); see docs/limitations in README.
_PHONE = re.compile(
    r"(?<![\w+])\+\d{1,3}[\s-]?\(?\d{2,4}\)?(?:[\s-]?\d{2,4}){2,4}(?!\d)"
    r"|(?<![\w\d])0\(?\d{3}\)?[\s-]\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"
)
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b", re.I)
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_NATID = re.compile(r"(?<!\d)\d{11}(?!\d)")
_SECRET = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|AKIA[0-9A-Z]{16}|xox[abp]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,})"
)
_PASSWORD = re.compile(r"\b(password|passwd|pwd|parola|şifre|sifre)\s*[:=]\s*\S+", re.I)


@dataclass(frozen=True)
class Classification:
    sensitive: bool
    categories: tuple[str, ...] = field(default_factory=tuple)

    @property
    def reason(self) -> str:
        return ",".join(self.categories) if self.categories else "none"


class Classifier:
    """Classifies text as sensitive or not.

    keywords: mapping of category -> list of case-insensitive keywords or
    regular expressions (from the policy file).
    """

    def __init__(self, keywords: dict[str, list[str]] | None = None):
        self._kw = {
            cat: re.compile("|".join(f"(?:{w})" for w in words), re.I)
            for cat, words in (keywords or {}).items()
            if words
        }

    def classify(self, text: str) -> Classification:
        if not isinstance(text, str):
            raise TypeError("text must be str")
        found: list[str] = []
        if _SECRET.search(text) or _PASSWORD.search(text):
            found.append("credential")
        if any(iban_ok(m.group(0)) for m in _IBAN.finditer(text)):
            found.append("iban")
        if any(luhn_ok(m.group(0)) for m in _CARD.finditer(text)):
            found.append("payment_card")
        if any(tr_national_id_ok(m.group(0)) for m in _NATID.finditer(text)):
            found.append("national_id")
        if _EMAIL.search(text):
            found.append("email")
        if _PHONE.search(text):
            found.append("phone")
        for cat, rx in self._kw.items():
            if rx.search(text):
                found.append(cat)
        return Classification(bool(found), tuple(dict.fromkeys(found)))
