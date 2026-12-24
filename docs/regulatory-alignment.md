# Regulatory alignment notes

These notes explain which design choices answer which regulatory concern. They are not legal advice. **The code is not certified, audited or "compliant" with any regulation**; compliance is a property of an organisation and its processes, not of a library.

| Concern | Where it comes from | Design answer | Still your job |
|---|---|---|---|
| Keep personal data to what is needed; protect it by design | GDPR Art. 5(1)(c), Art. 25; KVKK Art. 4 and 12 | Sensitive requests stay local; content-free audit log | DPIA, records of processing, retention |
| Cross-border transfer of personal data | GDPR Chapter V; KVKK Art. 9 (amended 2024) | Detected sensitive data is not sent to cloud providers; `allowed_regions` pins non-sensitive traffic | Transfer mechanism (SCCs or equivalent) and notifications for cloud providers you enable |
| Data residency for banks | National banking rules (for example BDDK's information systems regulation in Turkey) | Run regulated tenants with `mode: local_only`; nothing leaves the network | Confirm residency obligations with your regulator and legal team |
| Record keeping for AI systems | EU AI Act Art. 12 (high-risk systems); Art. 26 deployer duties | Every decision is logged with time, tenant, decision, provider, categories and a keyed hash | Decide whether your use is high-risk, retention period, tamper-evident storage |
| Human oversight | EU AI Act Art. 14 | Refusals are explicit and visible to the user; no silent fallback | Escalation and override procedures |
| ICT third-party and concentration risk | EU DORA (financial entities) | Provider chain with per-provider circuit breakers; allowlist per tenant; local model as an exit path | Register of third-party providers, exit plans, contracts |
| Availability vs confidentiality trade-off | ISO/IEC 27001:2022 Annex A, ISO/IEC 42001 | Documented in ADR 0001: confidentiality wins for sensitive data | Your risk acceptance and monitoring of the local model |

Last reviewed: 2026-12-12. Regulations change; check the current text before relying on any row.
