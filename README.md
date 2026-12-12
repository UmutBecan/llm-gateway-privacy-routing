# llm-gateway-privacy-routing

![tests](https://github.com/UmutBecan/llm-gateway-privacy-routing/actions/workflows/tests.yml/badge.svg) ![code license](https://img.shields.io/badge/code-MIT-blue) ![docs license](https://img.shields.io/badge/docs-CC%20BY%204.0-blue) ![python](https://img.shields.io/badge/python-3.10%2B-informational) ![deps](https://img.shields.io/badge/dependencies-none-brightgreen)

> A small reference LLM gateway that keeps sensitive input inside your network. It classifies each request, sends sensitive ones only to a local model, sends the rest through a cloud provider chain with circuit breakers and rate limits, and writes a content-free audit log. When it cannot keep data local, it refuses instead of leaking.

Python standard library only. Runs without API keys using mock providers.

## Why this exists

Teams put a self-hosted model next to cloud models so that personal or regulated data never leaves the building. The weak point is the fallback path. If the local model is down and the gateway quietly retries on the next provider in the list, the most sensitive requests go to the cloud at exactly the moment nobody is watching.

I found that failure in my own setup. A canary test caught 4 of 7 sensitive cases leaking when the local model was unavailable; after the fix it was 7 of 7 kept local (see [docs/failure-log.md](docs/failure-log.md)). This repository is a clean-room rewrite of the pattern with the guarantees written down and tested.

## How it routes

```mermaid
flowchart LR
    A[Request + tenant] --> L{Rate limit OK?}
    L -- no --> R1[Refuse: rate limit]
    L -- yes --> C{Classifier<br/>rules + checksums}
    C -- error --> S
    C -- sensitive --> S[Local providers only]
    C -- not sensitive --> P{Tenant policy}
    P -- local_only --> S
    P -- local_first --> K[Allowed cloud providers<br/>region + allowlist<br/>then local]
    S --> B1{Circuit breaker}
    K --> B2{Circuit breaker}
    B1 -- answered --> OK[Answer]
    B1 -- none left --> R2[Refuse: sensitive, no local model<br/>never retried in the cloud]
    B2 -- answered --> OK
    B2 -- none left --> R3[Refuse: no provider]
    OK & R1 & R2 & R3 --> AU[(Audit log<br/>decision + HMAC, no content)]
```

## Guarantees (each one is a test)

| # | Invariant | Test |
|---|---|---|
| I1 | A sensitive request is only ever sent to a `local` provider | `test_routing.test_sensitive_goes_to_local` |
| I2 | If classification fails, the request is treated as sensitive | `test_routing.test_I2_classifier_error_fails_closed` |
| I3 | If no local provider answers a sensitive request, it is refused, not sent to the cloud | `test_routing.test_I3_sensitive_refused_when_local_down` |
| I4 | A `local_only` tenant never reaches a cloud provider; unknown tenants are `local_only` | `test_I4_local_only_tenant_never_uses_cloud`, `test_unknown_tenant_gets_strictest_policy` |
| I5 | The caller's preferred provider and instructions inside the text cannot change routing | `test_I5_preferred_cloud_cannot_override`, `test_injection.*` |
| I6 | The audit log never contains request content | `test_audit_and_limits.test_I6_no_content_in_audit_log` |

The most important test is the **canary egress test** (`test_routing.test_canary_egress`). It pushes a few hundred synthetic sensitive values through the gateway under every failure mode (local down, local over quota, cloud down) and with every preferred provider. It passes only if **zero** values reach a cloud provider.

## Quickstart

```bash
git clone https://github.com/UmutBecan/llm-gateway-privacy-routing
cd llm-gateway-privacy-routing
python examples/demo.py
python -m unittest discover -s . -p "test_*.py" -t .
python eval/classifier_eval.py
```

Demo output:

```text
[default] answered                     provider=cloud-eu   categories=none
[default] answered                     provider=local-llm  categories=iban
[default] answered                     provider=local-llm  categories=health
[bank   ] answered                     provider=local-llm  categories=none
[default] local model down -> refused_sensitive_no_local; cloud received 1 request(s) in total
```

Using real providers (any OpenAI-compatible endpoint: llama.cpp server, Ollama, vLLM, hosted APIs):

```python
from privacy_gateway import AuditLog, Gateway, Policy, Provider, openai_compatible

local = Provider("local-llm", "local", call=openai_compatible("http://127.0.0.1:8080/v1", "your-local-model"))
cloud = Provider("cloud-eu", "cloud", region="eu",
                 call=openai_compatible("https://api.example.com/v1", "model-name", api_key=KEY))
gw = Gateway([cloud, local], Policy.from_file("examples/policy.json"), AuditLog("audit.jsonl", key=AUDIT_KEY))
result = gw.route([{"role": "user", "content": "..."}], tenant="default")
```

## What counts as sensitive

Deterministic rules, no model in the loop (see [ADR 0002](docs/adr/0002-rule-based-classifier.md)):

- **With checksums** (low false positives): IBAN (mod-97), payment cards (Luhn), Turkish national ID (official check digits).
- **Patterns:** e-mail addresses, phone numbers with `+` or national `0` prefix, API keys and tokens with known prefixes, `password=` style assignments.
- **Keywords per category** from the policy file (health, finance, customer data, and anything you add, in any language).

Classifier evaluation on the synthetic corpus (5 seeds, 920 sensitive and 260 non-sensitive rows, including near misses that fail the checksum):

| Metric | Value | 95% Wilson interval |
|---|---|---|
| Recall on sensitive rows | 1.000 | [0.996, 1.000] |
| False-positive rate | 0.000 | [0.000, 0.015] |

Read this honestly: the corpus is generated from the same patterns the rules look for, so it is a **regression guard**, not a measure of real-world recall. Free text that mentions a person's health without a listed keyword will not be caught. That is why the design does not rely on the classifier alone: tenants with regulated data should run `local_only`.

## Mapping to OWASP and regulation

- [OWASP Top 10 for LLM Applications 2025](docs/owasp-llm-top10.md): LLM01 prompt injection, LLM02 sensitive information disclosure, LLM06 excessive agency, LLM10 unbounded consumption.
- [Regulatory alignment notes](docs/regulatory-alignment.md): GDPR and Turkish KVKK (data minimisation, cross-border transfer), EU AI Act Art. 12 (record keeping), DORA (third-party concentration), bank data-residency rules.

These notes describe design intent. **This code is not certified or audited against any of them.**

## Known limitations

- The classifier is rule-based: no named-entity recognition, no context. Add keywords for your domain and test them.
- Bare 10 or 11 digit phone numbers without a prefix are not detected (they collide with order and build numbers).
- Rate limits and circuit breakers are in-memory, per process. Run one gateway process or move the state to a shared store.
- The audit log is append-only JSON lines on local disk. Ship it to tamper-evident storage for real audits.
- Streaming responses, tool calls and multimodal input are out of scope.

## Architecture decisions

- [ADR 0001: local first, fail closed](docs/adr/0001-local-first-fail-closed.md)
- [ADR 0002: rule-based classifier](docs/adr/0002-rule-based-classifier.md)
- [ADR 0003: content-free audit log with HMAC](docs/adr/0003-content-free-audit-log.md)

## How this was built

I designed the routing rules, the invariants and the tests, and reviewed and ran every change. The code was written with AI coding agents under that review. The pattern comes from a gateway I run at home in front of a self-hosted model and several cloud providers; no code was copied from it.

## License

Code: [MIT](LICENSE). Documentation (`README.md`, `docs/`): [CC BY 4.0](LICENSE-DOCS). Copyright (c) 2026 Umut Becan.
