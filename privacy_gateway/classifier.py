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


# IBAN length by country code, from the IBAN Registry published by SWIFT, the
# ISO 13616 registration authority: release 103, September 2026.
# https://www.swift.com/standards/data-standards/iban
IBAN_LENGTHS = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16, "BG": 22, "BH": 22,
    "BI": 27, "BR": 29, "BY": 28, "CH": 21, "CR": 22, "CY": 28, "CZ": 24, "DE": 22, "DJ": 27,
    "DK": 18, "DO": 28, "EE": 20, "EG": 29, "ES": 24, "FI": 18, "FK": 18, "FO": 18, "FR": 27,
    "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27, "GT": 28, "HN": 28, "HR": 21, "HU": 28,
    "IE": 22, "IL": 23, "IQ": 23, "IS": 26, "IT": 27, "JO": 30, "KW": 30, "KZ": 20, "LB": 28,
    "LC": 32, "LI": 21, "LT": 20, "LU": 20, "LV": 21, "LY": 25, "MC": 27, "MD": 24, "ME": 22,
    "MK": 19, "MN": 20, "MR": 27, "MT": 31, "MU": 30, "NI": 28, "NL": 18, "NO": 15, "OM": 23,
    "PK": 24, "PL": 28, "PS": 29, "PT": 25, "QA": 29, "RO": 24, "RS": 22, "RU": 33, "SA": 24,
    "SC": 31, "SD": 18, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "SO": 23, "ST": 25, "SV": 28,
    "TL": 23, "TN": 24, "TR": 26, "UA": 29, "VA": 22, "VG": 24, "XK": 20, "YE": 30,
}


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
# Same shape with hyphens allowed. The lookahead lets a candidate start inside another
# one, so a reference such as "PO12-" in front does not hide the IBAN after it.
_IBAN_START = re.compile(r"\b(?=([A-Z]{2}\d{2}(?:[\s-]?[A-Z0-9]{4}){2,7}(?:[\s-]?[A-Z0-9]{1,4})?\b))", re.I)
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_NATID = re.compile(r"(?<!\d)\d{11}(?!\d)")
_SECRET = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|AKIA[0-9A-Z]{16}|xox[abp]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,})"
)
_PASSWORD = re.compile(r"\b(password|passwd|pwd|parola|şifre|sifre)\s*[:=]\s*\S+", re.I)


def _has_iban(text: str) -> bool:
    """One mod-97 test per candidate, so chance matches do not multiply."""
    for m in _IBAN_START.finditer(text):
        s = re.sub(r"[\s-]", "", m.group(1)).upper()
        length = IBAN_LENGTHS.get(s[:2])
        # Text after the IBAN may be part of the candidate: cut to the official length.
        if length and len(s) >= length and iban_ok(s[:length]):
            return True
    # Country codes without a known length: the whole match must pass.
    return any(
        m.group(0)[:2].upper() not in IBAN_LENGTHS and iban_ok(m.group(0))
        for m in _IBAN.finditer(text)
    )


# How card numbers are written in groups: 4-4-4-4 (and 4-4-4-4-3), 4-6-5, 4-6-4.
_CARD_GROUPS = {(4, 4, 4, 4), (4, 4, 4, 4, 3), (4, 6, 5), (4, 6, 4)}


def _card_ok(candidate: str) -> bool:
    """Luhn on the candidate, then without its last groups ("... 1111 12/27").

    The second step only accepts what is written like a card number, so an order
    number followed by a date does not get extra chances to pass by accident.
    """
    if luhn_ok(candidate):
        return True
    groups = re.split(r"[ -]", candidate)
    while len(groups) > 1:
        groups.pop()
        sizes = tuple(map(len, groups))
        if (sizes in _CARD_GROUPS or len(sizes) == 1) and luhn_ok("".join(groups)):
            return True
    return False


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
        if _has_iban(text):
            found.append("iban")
        if any(_card_ok(m.group(0)) for m in _CARD.finditer(text)):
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
