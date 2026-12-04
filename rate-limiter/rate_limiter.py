"""Token bucket rate limiter.

Each key (user, IP, API token, ...) gets a bucket that holds up to
`capacity` tokens. Tokens refill continuously at `refill_rate` tokens per
second. A request is allowed when the bucket holds at least one token, and
consumes one. This smooths bursts: a client may spend saved tokens quickly,
but its sustained rate can never exceed the refill rate.

The limiter is a plain reusable class. `RateLimiter.allow(key)` is all a
middleware needs; the Flask demo in app.py shows it wired into a route.
"""

import threading
import time


class TokenBucket:
    def __init__(self, capacity, refill_rate, clock=time.monotonic):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if refill_rate <= 0:
            raise ValueError("refill_rate must be positive")
        self.capacity = float(capacity)
        self.refill_rate = float(refill_rate)
        self._clock = clock
        self._tokens = float(capacity)
        self._updated = clock()

    def _refill(self):
        now = self._clock()
        elapsed = now - self._updated
        if elapsed > 0:
            self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_rate)
            self._updated = now

    def allow(self, cost=1.0):
        """Take `cost` tokens if available; returns True when allowed."""
        self._refill()
        if self._tokens >= cost:
            self._tokens -= cost
            return True
        return False

    @property
    def tokens(self):
        self._refill()
        return self._tokens


class RateLimiter:
    """One token bucket per key, created lazily. Thread safe."""

    def __init__(self, capacity, refill_rate, clock=time.monotonic):
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._clock = clock
        self._buckets = {}
        self._lock = threading.Lock()

    def _bucket_for(self, key):
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = TokenBucket(self.capacity, self.refill_rate, clock=self._clock)
                self._buckets[key] = bucket
            return bucket

    def allow(self, key, cost=1.0):
        return self._bucket_for(key).allow(cost)

    def reset(self, key=None):
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)
