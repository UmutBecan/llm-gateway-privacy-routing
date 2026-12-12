# ADR 0001: Local first, fail closed

**Status:** accepted, 2026-12-12

## Context

A gateway sits in front of one or more self-hosted models and several cloud providers. Cloud providers are faster and better at most tasks; the local model is slower but keeps data inside the network. Availability and privacy pull in opposite directions when the local model is down.

## Decision

- Sensitive requests are eligible for `local` providers only. This is enforced twice: when building the candidate list and again in the routing loop.
- When no local provider answers a sensitive request, the gateway returns `refused_sensitive_no_local`. It does not degrade to the cloud, and it does not mask-and-send as a fallback.
- Classification errors count as sensitive.
- Unknown tenants get `local_only`, the strictest policy.

## Consequences

- Sensitive work stops when the local model is down. That is visible and recoverable; a leak is neither.
- Operations must monitor the local model as a dependency with its own availability target.
- Callers must handle a refusal and tell the user why. The demo shows the message.

## Alternatives considered

- **Mask and send to the cloud on fallback.** Rejected: masking only removes what the rules recognise. The rest of a sensitive message (names in free text, context) still leaves.
- **Ask the user each time.** Rejected for the default path; users approve prompts without reading them. A tenant could add an explicit override flow later, logged in the audit trail.
