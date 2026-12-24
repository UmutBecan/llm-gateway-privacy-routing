# llm-gateway-privacy-routing

![tests](https://github.com/UmutBecan/llm-gateway-privacy-routing/actions/workflows/tests.yml/badge.svg) ![python](https://img.shields.io/badge/python-3.10%2B-informational) ![deps](https://img.shields.io/badge/dependencies-none-brightgreen)

A readable reference pattern for one rule: **if a request is detected as sensitive and your local model cannot answer it, refuse it. Do not fall back to the cloud.**

It is not a product. It is a small Python library with no dependencies and no HTTP port. It runs without API keys. Read it and copy the idea.

## What counts as sensitive, and what it misses

Fixed rules decide, not a model. **Detected:**

- IBAN, payment card numbers and Turkish national ID, verified by checksum.
- E-mail addresses, phone numbers that start with `+` or a national `0`, API keys with known prefixes, `password=` style assignments.
- Keywords from your policy file. The example file lists a few health, finance and customer-list words in English and Turkish.

**Not detected.** These were run through the classifier with the example policy. A `local_first` tenant would send all of them to the cloud:

| Text | Why it is missed |
|---|---|
| `John from accounting is HIV positive.` | no listed keyword |
| `My SSN is 078-05-1120.` | no US SSN rule |
| `Jane Doe, 42 Oak Street, Springfield` | no name or address detection |
| `My phone is 415-555-0132.` | no `+` or `0` prefix |

What to do:

- If a tenant's data is sensitive as a whole, set it to `local_only`. Then nothing goes to the cloud, whatever the classifier says.
- For names, addresses or medical text, add a real detector such as [Presidio](https://github.com/data-privacy-stack/presidio). It [lists](https://presidio.dataprivacystack.org/supported_entities/) person, location and US SSN entities; its medical entities need an extra transformer model. Presidio says it cannot guarantee to find all sensitive information. This repository has no Presidio integration, and I have not tested it on the examples above.

## The rule that matters

The risk is the fallback. The local model times out, and the gateway retries the next provider, which is in the cloud. I made that mistake in my own setup ([failure log](docs/failure-log.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/canary-before-after-dark.svg">
  <img alt="Canary test with synthetic data and the local model unavailable: before the fix 3 of 7 sensitive requests stayed inside and 4 reached the cloud; after the fix all 7 stayed inside. This repository's test: 1128 synthetic sensitive requests, 0 reached the cloud." src="docs/img/canary-before-after-light.svg" width="800">
</picture>

**These leak test figures come from synthetic data generated for these rules, not from real-world text.** They do not show how much sensitive text the rules detect.

## Guarantees, each with a test

| # | Invariant | Test |
|---|---|---|
| I1 | A request detected as sensitive is only sent to a `local` provider | `test_routing.test_sensitive_goes_to_local` |
| I2 | If the classifier raises an error, the request counts as sensitive | `test_routing.test_I2_classifier_error_fails_closed` |
| I3 | If no local provider answers a sensitive request, it is refused | `test_routing.test_I3_sensitive_refused_when_local_down` |
| I4 | A `local_only` tenant never reaches the cloud; unknown tenants are `local_only` | `test_I4_local_only_tenant_never_uses_cloud`, `test_unknown_tenant_gets_strictest_policy` |
| I5 | A preferred provider or instructions in the text cannot override I1 to I4 | `test_I5_preferred_cloud_cannot_override`, `test_injection.*` |
| I6 | The audit log stores no request content | `test_audit_and_limits.test_I6_no_content_in_audit_log` |

## Try it

```bash
git clone https://github.com/UmutBecan/llm-gateway-privacy-routing
cd llm-gateway-privacy-routing
python examples/demo.py
python -m unittest discover -s . -p "test_*.py" -t .
```

Demo output (an audit log line follows):

```text
[default] answered                     provider=cloud-eu   categories=none
[default] answered                     provider=local-llm  categories=iban
[default] answered                     provider=local-llm  categories=health
[bank   ] answered                     provider=local-llm  categories=none
[default] sensitive request with local model down -> refused_sensitive_no_local; sent to cloud: 0
everything the cloud received in this run: "Explain the difference between RAID 5 and RAID 10."
```

## Use a proxy instead if you need one

Use [LiteLLM](https://github.com/BerriAI/litellm) or similar for an HTTP server, keys per user, spend tracking or many providers. LiteLLM documents a [sensitive data routing guardrail](https://docs.litellm.ai/docs/proxy/guardrails/sensitive_data_routing) and a [Presidio guardrail](https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2). [PasteGuard](https://github.com/sgasser/pasteguard) also has a route mode for local models. I have not tested either. Whatever you choose, turn your local model off and check where a sensitive request goes.

## More

[Details](docs/details.md) (routing, real providers, evaluation, limits), [OWASP mapping](docs/owasp-llm-top10.md), [regulatory notes](docs/regulatory-alignment.md) (design intent, not certification).

## How this was built

I designed the rules and tests and reviewed every change. AI coding agents wrote the code.

## Author and license

[Umut Becan](https://github.com/UmutBecan), IT infrastructure and security. [LinkedIn](https://www.linkedin.com/in/umutbecan).

Code: [MIT](LICENSE). Documentation (`README.md`, `docs/`): [CC BY 4.0](LICENSE-DOCS). Copyright (c) 2026 Umut Becan.
