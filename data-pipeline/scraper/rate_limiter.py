"""Token-bucket + crawl-delay rate limiter with exponential backoff on 429/503."""
import random
import time


class RateLimiter:
    def __init__(self, crawl_delay: float = 10.0, min_delay: float = 2.0,
                 max_delay: float = 5.0):
        self.crawl_delay = max(crawl_delay, min_delay)
        self._last_request = 0.0
        self.backoff_until = 0.0

    def wait(self):
        """Block until the next request is permitted."""
        now = time.monotonic()
        # honor an active backoff window
        if now < self.backoff_until:
            time.sleep(self.backoff_until - now)
            now = time.monotonic()
        elapsed = now - self._last_request
        if elapsed < self.crawl_delay:
            time.sleep(self.crawl_delay - elapsed)
        self._last_request = time.monotonic()

    def note_rate_limited(self, retry_after: float = None):
        """Exponential backoff: 60s, 120s, 240s... bounded by Retry-After if given."""
        base = 60.0
        if retry_after:
            try:
                base = max(base, float(retry_after))
            except (TypeError, ValueError):
                pass
        # grow the window each consecutive denial
        now = time.monotonic()
        current = self.backoff_until - now if self.backoff_until > now else 0.0
        self.backoff_until = now + max(base, current * 2 if current else base)

    def jittered(self, seconds: float):
        time.sleep(seconds + random.uniform(0, 1.5))
