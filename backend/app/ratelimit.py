import time
from collections import deque
from threading import Lock
from typing import Deque, Dict

from .config import settings

# Simple in-memory sliding window rate limiter per key
class RateLimiter:
    def __init__(self):
        self._buckets: Dict[str, Deque[float]] = {}
        self._lock = Lock()

    def allow(self, key: str, limit: int, window_sec: int) -> bool:
        now = time.time()
        cutoff = now - window_sec
        with self._lock:
            dq = self._buckets.setdefault(key, deque())
            # drop old
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) < limit:
                dq.append(now)
                return True
            return False

limiter = RateLimiter()

def allow_c2b(ip: str) -> bool:
    limit = settings.rate_limit_c2b
    window = settings.rate_limit_window_sec
    return limiter.allow(f"c2b:{ip}", limit, window)

# Generic helper for named keys
def allow_key(key: str, limit: int, window: int) -> bool:
    return limiter.allow(key, limit, window)
