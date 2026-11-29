from dataclasses import dataclass


@dataclass(frozen=True)
class ResilienceSettings:
    overall_timeout: float = 3.0
    provider_timeout: float = 2.5
    attempt_timeout: float = 1.0
    attempts: int = 3
    backoff_multiplier: float = 0.1
    backoff_cap: float = 0.5
    failure_threshold: int = 5
    cooldown: float = 30.0
    concurrency: int = 10
    max_waiters: int = 10
    queue_timeout: float = 0.1

    def __post_init__(self) -> None:
        if not 1 <= self.attempts <= 3:
            raise ValueError("attempts must be between 1 and 3")
        if min(self.failure_threshold, self.concurrency) < 1 or self.max_waiters < 0:
            raise ValueError("invalid breaker or bulkhead capacity")
        positive = (
            self.overall_timeout,
            self.provider_timeout,
            self.attempt_timeout,
            self.cooldown,
            self.queue_timeout,
        )
        if any(not 0 < value < float("inf") for value in positive):
            raise ValueError("timeouts must be finite and positive")
        if not 0 <= self.backoff_multiplier <= self.backoff_cap < float("inf"):
            raise ValueError("invalid retry backoff")
