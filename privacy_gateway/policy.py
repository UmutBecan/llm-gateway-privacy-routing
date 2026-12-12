"""Tenant policy: what may leave the network, and where it may go.

modes
  local_first  sensitive requests stay local; others may use allowed cloud providers
  local_only   nothing leaves the network (e.g. a bank under data-residency rules)
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

MODES = ("local_first", "local_only")


@dataclass(frozen=True)
class TenantPolicy:
    tenant: str
    mode: str = "local_first"
    allowed_providers: tuple[str, ...] = ()   # empty = any configured provider
    allowed_regions: tuple[str, ...] = ()     # empty = any region
    per_minute: int = 20
    per_day: int = 500

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"unknown mode {self.mode!r}; use one of {MODES}")

    def cloud_allowed(self, name: str, region: str) -> bool:
        if self.mode == "local_only":
            return False
        if self.allowed_providers and name not in self.allowed_providers:
            return False
        if self.allowed_regions and region not in self.allowed_regions:
            return False
        return True


@dataclass(frozen=True)
class Policy:
    tenants: dict[str, TenantPolicy]
    keywords: dict[str, list[str]] = field(default_factory=dict)

    def for_tenant(self, tenant: str) -> TenantPolicy:
        # Unknown tenants get the strictest policy, not the loosest.
        return self.tenants.get(tenant) or TenantPolicy(tenant=tenant, mode="local_only")

    @classmethod
    def from_file(cls, path: str) -> "Policy":
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        tenants = {
            name: TenantPolicy(
                tenant=name,
                mode=t.get("mode", "local_first"),
                allowed_providers=tuple(t.get("allowed_providers", ())),
                allowed_regions=tuple(t.get("allowed_regions", ())),
                per_minute=int(t.get("per_minute", 20)),
                per_day=int(t.get("per_day", 500)),
            )
            for name, t in raw.get("tenants", {}).items()
        }
        return cls(tenants=tenants, keywords=raw.get("keywords", {}))
