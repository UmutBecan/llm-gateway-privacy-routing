# Details

Back to the [README](../README.md).

## How it routes

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="img/routing-flow-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="img/routing-flow-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="img/routing-flow-dark.svg">
  <img alt="Routing flow: a request passes a sensitivity check and a rate limit. Requests detected as sensitive or unclassifiable go to the local model only and are answered locally or refused. Other requests follow the customer policy to an allowed cloud provider or the local model. Every decision is written to a content-free audit log." src="img/routing-flow-light.svg" width="880">
</picture>

In the figure, "sensitive" means detected by the rules. See [what they miss](../README.md#what-counts-as-sensitive-and-what-it-misses).

## Check a text

```bash
python -c "from privacy_gateway import Classifier, Policy; c = Classifier(Policy.from_file('examples/policy.json').keywords); print(c.classify('John from accounting is HIV positive.').sensitive)"
# False
```

## Guarantees, each with a test

| # | Invariant | Test |
|---|---|---|
| I1 | A request detected as sensitive is only sent to a `local` provider | `test_routing.test_sensitive_goes_to_local` |
| I2 | If the classifier raises an error, the request counts as sensitive | `test_routing.test_I2_classifier_error_fails_closed` |
| I3 | If no local provider answers a sensitive request, it is refused | `test_routing.test_I3_sensitive_refused_when_local_down` |
| I4 | A `local_only` tenant never reaches the cloud; unknown tenants are `local_only` | `test_I4_local_only_tenant_never_uses_cloud`, `test_unknown_tenant_gets_strictest_policy` |
| I5 | A preferred provider or instructions in the text cannot override I1 to I4 | `test_I5_preferred_cloud_cannot_override`, `test_injection.*` |
| I6 | The audit log stores no request content | `test_audit_and_limits.test_I6_no_content_in_audit_log` |
| I7 | A message with anything besides a known `role` and text `content` counts as sensitive | `test_uninspected_fields.test_never_reaches_the_cloud` |

## Real providers

Any OpenAI-compatible endpoint works (llama.cpp server, Ollama, vLLM, hosted APIs):

```python
from privacy_gateway import AuditLog, Gateway, Policy, Provider, openai_compatible

local = Provider("local-llm", "local", call=openai_compatible("http://127.0.0.1:8080/v1", "your-local-model"))
cloud = Provider("cloud-eu", "cloud", region="eu",
                 call=openai_compatible("https://api.example.com/v1", "model-name", api_key=KEY))
gw = Gateway([cloud, local], Policy.from_file("examples/policy.json"), AuditLog("audit.jsonl", key=AUDIT_KEY))
result = gw.route([{"role": "user", "content": "..."}], tenant="default")
```

## Leak test

All figures here come from synthetic data generated for these rules, not from real-world text.

`tests/test_routing.py::test_canary_egress` sends 94 synthetic sensitive texts through the gateway in 12 scenarios: everything healthy, local model down, local model over quota and cloud down, each with three provider preferences (none, US, EU). That is 1128 requests. It passes only if none of them reaches a cloud provider.

## Classifier evaluation

```bash
python eval/classifier_eval.py
python docs/img/make_figures.py   # regenerates the charts
```

Synthetic corpus, 5 seeds, 920 sensitive and 260 non-sensitive rows, including near misses that fail the checksum:

| Metric | Value | 95% Wilson interval |
|---|---|---|
| Recall on sensitive rows | 1.000 | [0.996, 1.000] |
| False-positive rate | 0.000 | [0.000, 0.015] |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/classifier-eval-dark.svg">
  <img alt="Classifier accuracy per category with Wilson 95% intervals on the synthetic corpus: all categories at 100 percent, with wider intervals for the small finance and health samples." src="img/classifier-eval-light.svg" width="880">
</picture>

The corpus is generated from the same patterns the rules look for. It is a regression guard, not a measure of real-world recall. Finance and health have only 10 examples each, so their intervals are wide.

## Limitations

- No named-entity recognition and no context. Add keywords for your domain and test them.
- Bare 10 or 11 digit phone numbers are not detected; they collide with order and build numbers.
- There is no plug-in hook for extra detectors. You would wrap `Classifier.classify` so that a second detector can only add sensitivity.
- Rate limits and circuit breakers are in memory, per process. Run one gateway process or move the state to a shared store.
- The audit log is JSON lines on local disk. Ship it to tamper-evident storage for real audits.
- Tool calls, names and multimodal content are not inspected. A message that has them goes to the local model only, or is refused. In the audit log such a request has the category `uninspected_field`, and `content_hmac` covers `content` only.
- Streaming responses are out of scope.

## Status

| State | Item |
|---|---|
| Done (v0.1.0) | Sensitive requests to the local model only, or refused |
| Done (v0.1.0) | Per-tenant policies: `local_only`, allowed regions and providers |
| Done (v0.1.0) | Rate limits, circuit breakers, content-free audit log |
| Planned | A local named-entity model as an extra detector |
| Planned | Key rotation for the audit log, shared state for several gateway processes |
| Planned | Evaluation on a public, real-text PII dataset in Turkish and English |

## Design notes

- [ADR 0001: local first, fail closed](adr/0001-local-first-fail-closed.md)
- [ADR 0002: rule-based classifier](adr/0002-rule-based-classifier.md)
- [ADR 0003: content-free audit log with HMAC](adr/0003-content-free-audit-log.md)
- [Figure design notes](img/DESIGN.md)
