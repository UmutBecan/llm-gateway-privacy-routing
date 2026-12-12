# ADR 0002: Rule-based sensitivity classifier

**Status:** accepted, 2026-12-12

## Context

The routing decision must be explainable to an auditor, reproducible, cheap and impossible to talk out of. A language model can judge context better than rules, but it can be steered by the text it is judging (prompt injection), it is non-deterministic, and running it in front of every request adds latency and a second model to govern.

## Decision

- Use deterministic detectors: checksum-validated identifiers (IBAN mod-97, Luhn, Turkish national ID), well-known secret formats, e-mail and phone patterns, and per-category keyword lists from the tenant policy.
- Never let a model decide routing.
- Pair the classifier with policy: a tenant whose data is regulated as a whole runs `local_only` instead of trusting the classifier.

## Consequences

- High precision on structured identifiers; misses context-only cases (for example, a health condition described without any listed keyword).
- The classifier is a single point of failure for `local_first` tenants. This is documented in the README and mitigated by `local_only` and by fail-closed error handling.
- Evaluation uses a labelled synthetic corpus with Wilson intervals. It guards against regressions; it is not proof of real-world recall.

## Revisit when

A tenant needs `local_first` for data where context matters (for example, clinical notes). Then add a local NER model as an extra detector that can only add sensitivity, never remove it.
