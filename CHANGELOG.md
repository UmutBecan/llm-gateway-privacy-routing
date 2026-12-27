# Changelog

## Unreleased

- Fixed: a value in a field other than `content` (tool call arguments, `name`, content parts) was sent to the cloud without inspection. Such messages now count as sensitive: local model only, or refused.
- Fixed: a history that the caller changed while a call was running could reach the next cloud provider uninspected. The gateway now works on a copy.
- Fixed: text with a lone surrogate was answered but left no audit line.
- Fixed: a card number followed by more digits (`... 1111 12/27`), an IBAN followed by a word and an IBAN with hyphens were missed. IBANs are now checked at the official length for their country (IBAN Registry, release 103). Still missed, for example: digits before a card number, and dots or double spaces in either.
- Side effect: a number that starts like a card number (13 to 19 digits in one block, or groups such as 4-4-4-4) and continues with more digits is tested twice. In random tests about 19% of such numbers were treated as sensitive, up from 10%. An order number of 12 digits followed by a date is not affected.
- README: says that the library does not cover data pasted into a chat website.
- Demo: the outage line now says how many calls the refused request made to the cloud, and prints what the cloud did receive.
- README: shorter; lists examples the classifier misses; says the leak test uses synthetic data. Detail moved to docs/details.md.
- README: narrows the phone claim; lists card, IBAN and phone formats the rules miss. A test checks that each listed example is still missed.
- README: says more exactly who wrote the code, what the tests check and that there is no independent audit.
- README: names related tools, says that this is a library without an HTTP port, drops an unmeasured claim about other setups, adds an author section.
- Figures: routing flow redrawn with a phone layout; all figures use the page background in dark mode, an embedded font and a contrast check in the script.

## 0.1.0 (2026-12-12)

- First release: rule-based sensitivity classifier with checksum validation, tenant policies (`local_first`, `local_only`, region and provider allowlists), circuit breakers, rate limits, content-free audit log with HMAC.
- Invariants I1 to I6 with tests, including the canary egress test.
- Synthetic classifier evaluation with Wilson intervals.
- OWASP LLM Top 10 mapping, regulatory alignment notes, three ADRs, failure log.
