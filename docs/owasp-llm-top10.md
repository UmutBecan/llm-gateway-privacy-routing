# OWASP Top 10 for LLM Applications (2025): what this gateway covers

Source: [genai.owasp.org/llm-top-10](https://genai.owasp.org/llm-top-10/). A gateway sits between callers and models, so it covers some risks directly and leaves others to the application.

| Risk | Covered here | How | Test |
|---|---|---|---|
| LLM01 Prompt Injection | Partly: routing only | Routing is decided by code before any model reads the text; instructions in the text cannot change the destination. Injection against the model's answer is out of scope. | `test_injection.*` |
| LLM02 Sensitive Information Disclosure | Yes, outbound | Detected sensitive input does not reach cloud providers; the audit log stores no content | `test_canary_egress`, `test_I6_no_content_in_audit_log` |
| LLM03 Supply Chain | Partly | No third-party dependencies. Model provenance (weights, checksums) is the operator's job. | n/a |
| LLM04 Data and Model Poisoning | No | Out of scope for a gateway | n/a |
| LLM05 Improper Output Handling | No | The caller must treat model output as untrusted | n/a |
| LLM06 Excessive Agency | Partly | The gateway cannot call tools; the caller cannot widen which providers a tenant may use | `test_I5_preferred_cloud_cannot_override` |
| LLM07 System Prompt Leakage | No | Do not put secrets in prompts. A secret pasted into a prompt is classified as sensitive and stays local. | `test_classifier.test_categories` (credential) |
| LLM08 Vector and Embedding Weaknesses | No | No retrieval layer | n/a |
| LLM09 Misinformation | No | Application concern | n/a |
| LLM10 Unbounded Consumption | Yes | Per-tenant per-minute and per-day limits; circuit breakers stop retry storms against a failing provider | `test_rate_limit_per_minute_and_day`, `test_circuit_breaker_states` |
