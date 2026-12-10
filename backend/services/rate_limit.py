"""Per-client sliding-window rate limiter, kept in process memory.

Best-effort protection for the public demo (the LLM calls are paid): the state
resets when the process restarts and is not shared between workers.
"""

import os
import time
from collections import deque
from collections.abc import Callable
from threading import Lock

_SWEEP_THRESHOLD = 10_000


class RateLimiter:
    def __init__(
        self,
        max_requests: int,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    @property
    def enabled(self) -> bool:
        return self.max_requests > 0

    def hit(self, key: str) -> float | None:
        """Record one request for ``key``.

        Returns ``None`` when the request is allowed, otherwise the number of
        seconds to wait before the next request will be accepted.
        """
        if not self.enabled:
            return None

        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._hits) > _SWEEP_THRESHOLD:
                self._sweep(cutoff)

            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()

            if len(hits) >= self.max_requests:
                return max(hits[0] + self.window_seconds - now, 0.0)

            hits.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _sweep(self, cutoff: float) -> None:
        stale = [key for key, hits in self._hits.items() if not hits or hits[-1] <= cutoff]
        for key in stale:
            del self._hits[key]


def client_key(forwarded_for: str | None, remote_host: str | None) -> str:
    """Identify the caller: first X-Forwarded-For entry (set by the hosting proxy), else the socket peer."""
    if forwarded_for:
        first = forwarded_for.split(",")[0].strip()
        if first:
            return first
    return remote_host or "unknown"


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default
