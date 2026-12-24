"""Content-free audit log.

Each routing decision is one JSON line: time, request id, tenant, decision,
provider, sensitivity categories and an HMAC-SHA256 of the content. The
content itself is never written. The HMAC (not a bare hash) stops anyone with
the log from confirming a guessed short value such as a phone number, while
the key holder can still prove which request a line belongs to.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
import uuid


class AuditLog:
    def __init__(self, path: str, key: bytes):
        if not key or len(key) < 16:
            raise ValueError("audit key must be at least 16 bytes")
        self.path, self._key = path, key
        self._lock = threading.Lock()

    def fingerprint(self, text: str) -> str:
        return hmac.new(self._key, text.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()

    def record(self, *, tenant: str, decision: str, provider: str | None, categories: tuple[str, ...],
               content: str, request_id: str | None = None) -> str:
        rid = request_id or uuid.uuid4().hex
        line = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "request_id": rid,
            "tenant": tenant,
            "decision": decision,
            "provider": provider,
            "categories": list(categories),
            "content_hmac": self.fingerprint(content),
        }
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with self._lock, open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        return rid
