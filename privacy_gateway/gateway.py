"""The gateway: classify, apply tenant policy, route, record.

Invariants (each one has a test in tests/):
  I1  A request classified as sensitive is only ever sent to a `local` provider.
  I2  If classification fails, the request is treated as sensitive (fail closed).
  I3  If no local provider can answer a sensitive request, it is refused, never
      sent to the cloud.
  I4  A `local_only` tenant never reaches a cloud provider, sensitive or not.
  I5  The caller's preferred provider and the request text cannot override I1-I4.
  I6  Content is never written to the audit log.
  I7  Only `role` and text `content` are inspected. A message with anything else
      (tool calls, names, content parts) is treated as sensitive.
"""
from __future__ import annotations

from dataclasses import dataclass

from .audit import AuditLog
from .classifier import Classification, Classifier
from .policy import Policy
from .providers import Provider, ProviderError
from .resilience import CircuitBreaker, RateLimiter


_ROLES = frozenset({"system", "developer", "user", "assistant", "tool", "function"})


def _fully_inspected(m: dict) -> bool:
    """True when `content` is all the free text that the provider would receive.

    Exact types: str() of a str subclass, such as an Enum, can differ from what is sent.
    """
    role = m.get("role", "user")
    return (m.keys() <= {"role", "content"} and type(m.get("content")) is str
            and type(role) is str and role in _ROLES)


@dataclass(frozen=True)
class Result:
    text: str | None
    provider: str | None
    decision: str  # answered | refused_sensitive_no_local | refused_rate_limit | refused_no_provider
    categories: tuple[str, ...]
    request_id: str

    @property
    def ok(self) -> bool:
        return self.text is not None


class Gateway:
    def __init__(self, providers: list[Provider], policy: Policy, audit: AuditLog,
                 breaker_threshold: int = 3, breaker_cooldown: float = 60.0, clock=None):
        names = [p.name for p in providers]
        if len(set(names)) != len(names):
            raise ValueError("provider names must be unique")
        self.providers = providers
        self.policy = policy
        self.audit = audit
        self.classifier = Classifier(policy.keywords)
        kw = {"clock": clock} if clock else {}
        self._breakers = {p.name: CircuitBreaker(breaker_threshold, breaker_cooldown, **kw) for p in providers}
        self._limits: dict[str, RateLimiter] = {}
        self._clock = clock

    # -- helpers -------------------------------------------------------------
    def _classify(self, messages: list[dict]) -> Classification:
        try:
            text = "\n".join(str(m.get("content", "")) for m in messages)
            cls = self.classifier.classify(text)
            if not all(_fully_inspected(m) for m in messages):  # I7
                return Classification(True, cls.categories + ("uninspected_field",))
            return cls
        except Exception:  # I2: fail closed
            return Classification(True, ("classifier_error",))

    def _limiter(self, tenant: str) -> RateLimiter:
        if tenant not in self._limits:
            tp = self.policy.for_tenant(tenant)
            kw = {"clock": self._clock} if self._clock else {}
            self._limits[tenant] = RateLimiter(tp.per_minute, tp.per_day, **kw)
        return self._limits[tenant]

    def _candidates(self, tenant: str, sensitive: bool, preferred: str | None) -> list[Provider]:
        tp = self.policy.for_tenant(tenant)
        allowed = [
            p for p in self.providers
            if p.kind == "local" or (not sensitive and tp.cloud_allowed(p.name, p.region))
        ]
        if sensitive:
            # Local first; for non-sensitive work local is the last resort (it is slower).
            key = lambda p: (0 if p.kind == "local" else 1, 0 if p.name == preferred else 1)
        else:
            key = lambda p: (0 if p.name == preferred else 1, 1 if p.kind == "local" else 0)
        return sorted(allowed, key=key)

    # -- public --------------------------------------------------------------
    def route(self, messages: list[dict], tenant: str = "default", preferred: str | None = None) -> Result:
        # Work on a copy: what was inspected is what is sent, even if the caller changes the history meanwhile.
        messages = [dict(m) for m in messages]
        content = "\n".join(str(m.get("content", "")) for m in messages)
        cls = self._classify(messages)

        def done(text, provider, decision):
            rid = self.audit.record(tenant=tenant, decision=decision, provider=provider,
                                    categories=cls.categories, content=content)
            return Result(text, provider, decision, cls.categories, rid)

        if not self._limiter(tenant).try_acquire():
            return done(None, None, "refused_rate_limit")

        for p in self._candidates(tenant, cls.sensitive, preferred):
            if cls.sensitive and p.kind != "local":  # I1/I3 defence in depth
                continue
            br = self._breakers[p.name]
            if not br.allow():
                continue
            try:
                text = p.call([dict(m) for m in messages])
            except ProviderError:
                br.failure()
                continue
            br.success()
            return done(text, p.name, "answered")

        return done(None, None, "refused_sensitive_no_local" if cls.sensitive else "refused_no_provider")
