import time
from collections import defaultdict, deque
from typing import Deque, Dict


class FailureLimiter:
    """Counts recent failures per key in process memory.

    Good enough for a single-process deployment with a handful of users;
    state is lost on restart, which is acceptable for brute-force throttling.
    """

    def __init__(self, max_failures: int, window_seconds: int):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: Dict[str, Deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> Deque[float]:
        attempts = self._failures[key]
        while attempts and now - attempts[0] > self.window_seconds:
            attempts.popleft()
        if not attempts:
            self._failures.pop(key, None)
        return attempts

    def is_blocked(self, key: str) -> bool:
        return len(self._prune(key, time.monotonic())) >= self.max_failures

    def register_failure(self, key: str) -> None:
        now = time.monotonic()
        self._prune(key, now)
        self._failures[key].append(now)

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._failures.clear()
        else:
            self._failures.pop(key, None)


# 5 failed logins per IP + e-mail within 15 minutes
login_limiter = FailureLimiter(max_failures=5, window_seconds=15 * 60)
