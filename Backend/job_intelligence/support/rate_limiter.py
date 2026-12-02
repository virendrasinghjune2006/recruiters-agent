from collections import deque
from dataclasses import dataclass
import time


class DailyLimitReached(RuntimeError):
    pass


@dataclass(frozen=True)
class RateLimits:
    rpm: int
    rpd: int
    tpm: int
    tpd: int


class TokenRateLimiter:
    """Synchronous rolling-window request/token budget for one provider."""

    def __init__(self, limits: RateLimits, clock=time.time, sleeper=time.sleep):
        self.limits = limits
        self.clock = clock
        self.sleeper = sleeper
        self._requests: deque[float] = deque()
        self._tokens: deque[tuple[float, int]] = deque()

    def reserve(self, token_count: int) -> None:
        token_count = max(int(token_count), 1)
        if token_count > self.limits.tpm or token_count > self.limits.tpd:
            raise DailyLimitReached("A request exceeds the configured token budget.")

        while True:
            now = self.clock()
            self._prune(now)

            if len(self._requests) >= self.limits.rpd:
                raise DailyLimitReached("Provider daily request limit reached.")
            used_today = sum(tokens for _, tokens in self._tokens)
            if used_today + token_count > self.limits.tpd:
                raise DailyLimitReached("Provider daily token limit reached.")

            minute_requests = [timestamp for timestamp in self._requests if now - timestamp < 60]
            minute_tokens = sum(
                count for timestamp, count in self._tokens if now - timestamp < 60
            )
            if (
                len(minute_requests) < self.limits.rpm
                and minute_tokens + token_count <= self.limits.tpm
            ):
                self._requests.append(now)
                self._tokens.append((now, token_count))
                return

            waits = []
            if len(minute_requests) >= self.limits.rpm:
                waits.append(minute_requests[0] + 60 - now)
            if minute_tokens + token_count > self.limits.tpm:
                contributing = [
                    timestamp
                    for timestamp, count in self._tokens
                    if now - timestamp < 60 and count
                ]
                if contributing:
                    waits.append(contributing[0] + 60 - now)
            self.sleeper(max(min(waits or [1]), 0.01))

    def _prune(self, now: float) -> None:
        while self._requests and now - self._requests[0] >= 86400:
            self._requests.popleft()
        while self._tokens and now - self._tokens[0][0] >= 86400:
            self._tokens.popleft()

    @property
    def tokens_used_today(self) -> int:
        self._prune(self.clock())
        return sum(tokens for _, tokens in self._tokens)


def estimate_tokens(text: str) -> int:
    return max((len(text) + 3) // 4, 1)