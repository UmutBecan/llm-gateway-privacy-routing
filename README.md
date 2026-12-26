# llm-gateway-privacy-routing

![tests](https://github.com/UmutBecan/llm-gateway-privacy-routing/actions/workflows/tests.yml/badge.svg) ![python](https://img.shields.io/badge/python-3.10%2B-informational) ![deps](https://img.shields.io/badge/dependencies-none-brightgreen)

A readable reference pattern for one rule: **if a request is detected as sensitive and your local model cannot answer it, refuse it. Do not fall back to the cloud.**

It is not a product. It is a small Python library with no dependencies, no HTTP port and no need for API keys. Read it and copy the idea.

## What counts as sensitive, and what it misses

Fixed rules decide, not a model. **Detected:**

- IBAN, payment card numbers and Turkish national ID, verified by checksum.
- E-mail addresses, API keys with known prefixes, `password=` style assignments.
- Phone numbers written like `0532 123 45 67` (Turkish style, with separators), and some `+` numbers.
- Keywords from your policy file. The example file lists a few health, finance and customer-list words in English and Turkish.

**Not detected.** With the example policy, a `local_first` tenant would send each of these to the cloud:

| Text | Why it is missed |
|---|---|
| `John from accounting is HIV positive.` | no listed keyword |
| `My SSN is 078-05-1120.` | no US SSN rule |
| `Jane Doe, 42 Oak Street, Springfield` | no name or address detection |
| `My phone is 415-555-0132.` | no `+` or `0` prefix |
| `05321234567` | no separators |
| `020 7946 0958` | other national grouping |
| `+33 1 42 68 53 00` | unsupported `+` grouping |
| `card 4111 1111 1111 1111 12/27` | digits after the card number break the checksum |
| `Pay BE68 5390 0754 7034 now` | the next word is read as part of the IBAN |
| `TR33-0006-1005-1978-6457-8413-26` | hyphens in an IBAN |

The card and IBAN rows are bugs in the patterns, not yet fixed. So a checksum does not mean every such number is found.

What to do:

- If a tenant's data is sensitive as a whole, set it to `local_only`. Then nothing goes to the cloud, whatever the classifier says.
- For names, addresses or medical text, add a real detector such as [Presidio](https://github.com/data-privacy-stack/presidio). It [lists](https://presidio.dataprivacystack.org/supported_entities/) person, location and US SSN entities; its medical entities need an extra transformer model. Presidio says it cannot guarantee to find all sensitive information. This repository has no Presidio integration; I have not tested it.

## The rule that matters

The risk is the fallback. The local model times out, and the gateway retries the next provider, which is in the cloud. I made that mistake in my own setup ([failure log](docs/failure-log.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/canary-before-after-dark.svg">
  <img alt="Canary test with synthetic data and the local model unavailable: before the fix 3 of 7 sensitive requests stayed inside and 4 reached the cloud; after the fix all 7 stayed inside. This repository's test: 1128 synthetic sensitive requests, 0 reached the cloud." src="docs/img/canary-before-after-light.svg" width="800">
</picture>

**These leak test figures come from synthetic data generated for these rules, not from real-world text.** They do not show detection on real text.

Six routing invariants, such as refusing when the classifier fails, each [have a test](docs/details.md#guarantees-each-with-a-test).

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

I set the rules, decided what the tests must prove and decide what gets merged. AI coding agents wrote the code. The tests check the routing rules on synthetic data; this repository contains no independent audit of the code.

## Author and license

[Umut Becan](https://github.com/UmutBecan), IT infrastructure and security. [LinkedIn](https://www.linkedin.com/in/umutbecan).

Code: [MIT](LICENSE). Documentation (`README.md`, `docs/`): [CC BY 4.0](LICENSE-DOCS). Copyright (c) 2026 Umut Becan.
