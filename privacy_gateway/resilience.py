"""Circuit breaker and rate limiter. Both take an injectable clock for tests."""
from __future__ import annotations

import time
from collections import deque
from typing import Callable

Clock = Callable[[], float]


class CircuitBreaker:
    """Classic three-state breaker per provider.

    closed -> open after `threshold` consecutive failures;
    open -> half_open after `cooldown` seconds (one trial call);
    half_open -> closed on success, back to open on failure.
    """

    def __init__(self, threshold: int = 3, cooldown: float = 60.0, clock: Clock = time.monotonic):
        self.threshold, self.cooldown, self._clock = threshold, cooldown, clock
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        if self._opened_at is None:
            return "closed"
        if self._clock() - self._opened_at >= self.cooldown:
            return "half_open"
        return "open"

    def allow(self) -> bool:
        return self.state != "open"

    def success(self) -> None:
        self._failures, self._opened_at = 0, None

    def failure(self) -> None:
        if self.state == "half_open":
            self._opened_at = self._clock()
            return
        self._failures += 1
        if self._failures >= self.threshold:
            self._opened_at = self._clock()


class RateLimiter:
    """Sliding-window limits: at most `per_minute` and `per_day` calls."""

    def __init__(self, per_minute: int, per_day: int, clock: Clock = time.time):
        self.per_minute, self.per_day, self._clock = per_minute, per_day, clock
        self._hits: deque[float] = deque()

    def try_acquire(self) -> bool:
        now = self._clock()
        while self._hits and now - self._hits[0] >= 86400:
            self._hits.popleft()
        last_minute = sum(1 for t in self._hits if now - t < 60)
        if last_minute >= self.per_minute or len(self._hits) >= self.per_day:
            return False
        self._hits.append(now)
        return True
