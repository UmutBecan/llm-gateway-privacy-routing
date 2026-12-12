# ADR 0003: Content-free audit log with a keyed hash

**Status:** accepted, 2026-12-12

## Context

Two needs conflict. Auditors and regulations ask for records of what an AI system did (for example EU AI Act Art. 12 for high-risk systems, and incident investigation in general). Privacy rules ask to minimise stored personal data, and a log of prompts is itself a store of sensitive data.

## Decision

Every routing decision writes one JSON line with: UTC time, request id, tenant, decision, provider, sensitivity categories and `content_hmac`, an HMAC-SHA256 of the content under a secret key. The content itself is never written.

A plain SHA-256 is not used. For short values such as a phone number, anyone holding the log could hash guesses and confirm a match. With a keyed HMAC, only the key holder can link a record to a given text, for example to prove in an investigation which request a line belongs to.

## Consequences

- The log answers "who, when, which decision, which provider, what kind of data" without becoming a copy of the data.
- It cannot answer "what exactly was asked". If that is required, store content separately under its own retention and access controls.
- Key management matters: rotate the key and record the key version if logs must stay verifiable across rotations (not implemented in v0.1).
