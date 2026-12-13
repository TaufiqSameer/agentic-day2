"""Small in-process sliding-window limiter for the initial single-instance app."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from collections.abc import Mapping


class SlidingWindowRateLimiter:
    """Atomically enforce request quotas per key within a rolling time window."""

    def __init__(self) -> None:
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def admit(self, limits: Mapping[str, int], window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        async with self._lock:
            queues: dict[str, deque[float]] = {}
            retry_after = 0
            for key, limit in limits.items():
                queue = self._requests[key]
                while queue and now - queue[0] >= window_seconds:
                    queue.popleft()
                queues[key] = queue
                if len(queue) >= limit:
                    retry_after = max(retry_after, int(window_seconds - (now - queue[0])) + 1)
            if retry_after:
                return False, max(1, retry_after)
            for queue in queues.values():
                queue.append(now)
            return True, 0


def client_ip(request_client_host: str | None) -> str:
    """Use the socket peer address; forwarded headers are deliberately untrusted."""
    return request_client_host or "unknown"
