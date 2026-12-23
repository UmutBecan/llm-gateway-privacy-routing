# llm-gateway-privacy-routing

![tests](https://github.com/UmutBecan/llm-gateway-privacy-routing/actions/workflows/tests.yml/badge.svg) ![code license](https://img.shields.io/badge/code-MIT-blue) ![docs license](https://img.shields.io/badge/docs-CC%20BY%204.0-blue) ![python](https://img.shields.io/badge/python-3.10%2B-informational) ![deps](https://img.shields.io/badge/dependencies-none-brightgreen)

> A small reference LLM gateway that keeps sensitive input inside your network. It classifies each request, sends sensitive ones only to a local model, sends the rest through a cloud provider chain with circuit breakers and rate limits, and writes a content-free audit log. When it cannot keep data local, it refuses instead of leaking.

Python standard library only. Runs without API keys using mock providers. You import it in Python; it does not open an HTTP port.

## In plain words

Companies want to use AI assistants, but some of what people type is private: an ID number, a bank account, a patient's diagnosis. Sending that to an outside AI company can break privacy law or a customer's trust.

This project is a **gatekeeper** that sits between the user and the AI. Think of a mail room with two exits: private letters go by in-house courier, ordinary letters go by public post. The gatekeeper reads each request, and:

- if it contains private data, it sends it **only to an AI model running on the company's own computer**;
- if it is ordinary, it may use a faster outside AI service;
- if the in-house model is down, **private requests wait or are refused. They are never sent outside "just this once".**

That last rule is the point of the project. It is easy to miss, and I missed it in my own setup:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/canary-before-after-dark.svg">
  <img alt="Canary test with the local model unavailable: before the fix 3 of 7 sensitive requests stayed inside and 4 reached the cloud; after the fix all 7 stayed inside. This repository's own test: 1128 sensitive requests, 0 reached the cloud." src="docs/img/canary-before-after-light.svg" width="800">
</picture>

## Status: what is done and what is next

| | Item | State |
|---|---|---|
| Done | Routing rules: sensitive data to the local model only, refuse instead of leaking | v0.1.0, tested |
| Done | Per-customer policies: "local only" for regulated customers, allowed regions and providers | v0.1.0, tested |
| Done | Safety nets: rate limits, circuit breakers, an audit log that stores no content | v0.1.0, tested |
| Done | 24 automated tests, including the canary test above; evaluation with confidence intervals | runs on every commit |
| Done | Mapping to OWASP LLM Top 10 and to privacy and AI regulation (design intent, not certification) | [docs](docs/) |
| Next | A local named-entity model as an extra detector for names and free-text health details | planned |
| Next | Key rotation for the audit log, shared state for running several gateway processes | planned |
| Next | Evaluation on a public, real-text PII dataset in Turkish and English, not only synthetic data | planned |

## Why this exists

Teams put a self-hosted model next to cloud models so that personal or regulated data never leaves the building. The weak point is the fallback path. If the local model is down and the gateway quietly retries on the next provider in the list, the most sensitive requests go to the cloud at exactly the moment nobody is watching.

I found that failure in my own setup. A canary test caught 4 of 7 sensitive cases leaking when the local model was unavailable; after the fix it was 7 of 7 kept local (see [docs/failure-log.md](docs/failure-log.md)). This repository is a clean-room rewrite of the pattern with the guarantees written down and tested.

## How it routes

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/routing-flow-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/routing-flow-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/routing-flow-dark.svg">
  <img alt="Routing flow: a request passes a sensitivity check and a rate limit. Sensitive or unclassifiable requests go to the local model only and are answered locally or refused, never sent to the cloud. Other requests follow the customer policy to an allowed cloud provider or the local model. Every decision is written to a content-free audit log." src="docs/img/routing-flow-light.svg" width="880">
</picture>

## Guarantees (each one is a test)

| # | Invariant | Test |
|---|---|---|
| I1 | A sensitive request is only ever sent to a `local` provider | `test_routing.test_sensitive_goes_to_local` |
| I2 | If classification fails, the request is treated as sensitive | `test_routing.test_I2_classifier_error_fails_closed` |
| I3 | If no local provider answers a sensitive request, it is refused, not sent to the cloud | `test_routing.test_I3_sensitive_refused_when_local_down` |
| I4 | A `local_only` tenant never reaches a cloud provider; unknown tenants are `local_only` | `test_I4_local_only_tenant_never_uses_cloud`, `test_unknown_tenant_gets_strictest_policy` |
| I5 | The caller's preferred provider and instructions inside the text cannot change routing | `test_I5_preferred_cloud_cannot_override`, `test_injection.*` |
| I6 | The audit log never contains request content | `test_audit_and_limits.test_I6_no_content_in_audit_log` |

The most important test is the **canary egress test** (`test_routing.test_canary_egress`). It sends 94 synthetic sensitive texts through the gateway in 12 scenarios: everything healthy, local model down, local model over quota and cloud down, each with three provider preferences (none, US, EU). That is 1128 requests. It passes only if **zero** of them reach a cloud provider.

## Quickstart

```bash
git clone https://github.com/UmutBecan/llm-gateway-privacy-routing
cd llm-gateway-privacy-routing
python examples/demo.py
python -m unittest discover -s . -p "test_*.py" -t .
python eval/classifier_eval.py
python docs/img/make_figures.py   # regenerates the charts from the data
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

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/classifier-eval-dark.svg">
  <img alt="Classifier accuracy per category with Wilson 95% intervals; all categories at 100 percent on the synthetic corpus, with wider intervals for the small finance and health samples." src="docs/img/classifier-eval-light.svg" width="880">
</picture>

The wide lines for finance and health are honest: those categories have only 10 examples each, so the interval is wide. More examples would narrow it.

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

- [Figure design notes and sources](docs/img/DESIGN.md)
- [ADR 0001: local first, fail closed](docs/adr/0001-local-first-fail-closed.md)
- [ADR 0002: rule-based classifier](docs/adr/0002-rule-based-classifier.md)
- [ADR 0003: content-free audit log with HMAC](docs/adr/0003-content-free-audit-log.md)

## How this was built

I designed the routing rules, the invariants and the tests, and reviewed and ran every change. The code was written with AI coding agents under that review. The pattern comes from my own use of a self-hosted model next to cloud models; no code was copied from it.

## Related tools

[PasteGuard](https://github.com/sgasser/pasteguard) and [LiteLLM](https://github.com/BerriAI/litellm) can also route sensitive requests to a local model. Look at them first if you need a ready-made proxy. This repository is a small reference you can read in one sitting: the refusal rule, a "local only" policy per customer and a content-free audit log, each covered by a test.

## Author

[Umut Becan](https://github.com/UmutBecan), IT infrastructure and security. Questions or work enquiries: [LinkedIn](https://www.linkedin.com/in/umutbecan).

## License

Code: [MIT](LICENSE). Documentation (`README.md`, `docs/`): [CC BY 4.0](LICENSE-DOCS). Copyright (c) 2026 Umut Becan.
