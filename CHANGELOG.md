# Changelog

## Unreleased

- Fixed: a value in a field other than `content` (tool call arguments, `name`, content parts) was sent to the cloud without inspection. Such messages now count as sensitive: local model only, or refused.
- Fixed: a history that the caller changed while a call was running could reach the next cloud provider uninspected. The gateway now works on a copy.
- Fixed: text with a lone surrogate was answered but left no audit line.
- Fixed: a card number followed by more digits (`... 1111 12/27`), an IBAN followed by a word and an IBAN with hyphens were missed. IBANs are now checked at the official length for their country (IBAN Registry, release 103). Digits before a card number and dots in an IBAN are still missed.
- Side effect: a card check may now test a number more than once, without its last groups. A long number written in groups is therefore more likely to pass the checksum by chance and be treated as sensitive.
- README: says that the library does not cover data pasted into a chat website.
- Demo: the outage line now says how many calls the refused request made to the cloud, and prints what the cloud did receive.
- README: shorter; lists examples the classifier misses; says the leak test uses synthetic data. Detail moved to docs/details.md.
- README: narrows the phone claim; lists card, IBAN and phone formats the rules miss. A test checks that each listed example is still missed.
- README: names related tools, says that this is a library without an HTTP port, drops an unmeasured claim about other setups, adds an author section.
- Figures: routing flow redrawn with a phone layout; all figures use the page background in dark mode, an embedded font and a contrast check in the script.

## 0.1.0 (2026-12-12)

- First release: rule-based sensitivity classifier with checksum validation, tenant policies (`local_first`, `local_only`, region and provider allowlists), circuit breakers, rate limits, content-free audit log with HMAC.
- Invariants I1 to I6 with tests, including the canary egress test.
- Synthetic classifier evaluation with Wilson intervals.
- OWASP LLM Top 10 mapping, regulatory alignment notes, three ADRs, failure log.
