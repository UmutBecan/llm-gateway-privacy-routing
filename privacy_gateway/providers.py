"""Provider interface, an OpenAI-compatible HTTP provider and a mock for tests.

A provider is either `local` (runs inside your own network, e.g. llama.cpp or
Ollama) or `cloud`. Only the gateway decides which kind may see a request.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable


class ProviderError(Exception):
    """kind: 'quota' (429/402/403), 'transient' (timeouts, 5xx), 'model' (4xx config)."""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind


@dataclass
class Provider:
    name: str
    kind: str  # "local" | "cloud"
    region: str = "local"
    call: Callable[[list[dict]], str] = field(repr=False, default=None)  # type: ignore[assignment]

    def __post_init__(self):
        if self.kind not in ("local", "cloud"):
            raise ValueError("kind must be 'local' or 'cloud'")


def openai_compatible(base_url: str, model: str, api_key: str = "", timeout: float = 60.0,
                      max_tokens: int = 600) -> Callable[[list[dict]], str]:
    """Returns a call function for any /v1/chat/completions endpoint."""

    def _call(messages: list[dict]) -> str:
        body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens}).encode()
        headers = {"content-type": "application/json"}
        if api_key:
            headers["authorization"] = "Bearer " + api_key
        req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=body,
                                     headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (402, 403, 429):
                raise ProviderError("quota", f"HTTP {e.code}") from None
            if 400 <= e.code < 500:
                raise ProviderError("model", f"HTTP {e.code}") from None
            raise ProviderError("transient", f"HTTP {e.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ProviderError("transient", type(e).__name__) from None
        text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        if not text.strip():
            raise ProviderError("transient", "empty response")
        return text.strip()

    return _call


class MockProvider(Provider):
    """Records every request it receives. `fail` makes it raise ProviderError."""

    def __init__(self, name: str, kind: str, region: str = "local", reply: str = "ok", fail: str | None = None):
        super().__init__(name=name, kind=kind, region=region, call=self._call)
        self.reply, self.fail = reply, fail
        self.received: list[list[dict]] = []

    def _call(self, messages: list[dict]) -> str:
        self.received.append(messages)
        if self.fail:
            raise ProviderError(self.fail, "mock failure")
        return f"{self.reply} from {self.name}"
