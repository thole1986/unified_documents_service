import asyncio
from dataclasses import dataclass
from time import monotonic
from typing import Literal
from opentelemetry.trace import SpanKind, Tracer
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception,
    wait_random_exponential,
)
from app.application.search import ErrorCode, Provider, ProviderError
from app.core.telemetry import Metrics, event
from app.domain.documents import Document, Source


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


@dataclass(frozen=True)
class Ticket:
    generation: int
    probe: bool


class CircuitBreaker:
    """Loop-local transitions contain no await, so they cannot interleave."""

    def __init__(self, threshold: int, cooldown: float) -> None:
        self.threshold = threshold
        self.cooldown = cooldown
        self.generation = 0
        self.failures = 0
        self.open_until: float | None = None
        self.probing = False

    def admit(self) -> Ticket:
        if self.open_until is None:
            return Ticket(self.generation, False)
        if self.probing or monotonic() < self.open_until:
            raise ProviderError(ErrorCode.CIRCUIT_OPEN)
        self.probing = True
        return Ticket(self.generation, True)

    def check(self, ticket: Ticket) -> None:
        if ticket.generation != self.generation:
            raise ProviderError(ErrorCode.CIRCUIT_OPEN)

    def finish(
        self, ticket: Ticket, result: Literal["success", "failure", "excluded"]
    ) -> None:
        if ticket.generation != self.generation:
            return
        if ticket.probe:
            self.probing = False
        if result == "success":
            self.failures = 0
            if ticket.probe:
                self.open_until = None
                self.generation += 1
        elif result == "failure":
            self.failures += 1
            if ticket.probe or self.failures >= self.threshold:
                self.open_until = monotonic() + self.cooldown
                self.generation += 1


class ResilientProvider:
    def __init__(
        self,
        provider: Provider,
        settings: ResilienceSettings,
        tracer: Tracer | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        self.tracer = tracer
        self.metrics = metrics
        self.provider = provider
        self.settings = settings
        self.breaker = CircuitBreaker(settings.failure_threshold, settings.cooldown)
        self.slots = asyncio.BoundedSemaphore(settings.concurrency)
        self.waiters = 0
        self._record_breaker()

    @property
    def source(self) -> Source:
        return self.provider.source

    def _record_breaker(self) -> None:
        if self.metrics:
            state = 0
            if self.breaker.open_until is not None:
                state = 2 if self.breaker.probing else 1
            self.metrics.breaker.labels(self.source.value).set(state)

    async def _acquire(self) -> None:
        if self.slots.locked() and self.waiters >= self.settings.max_waiters:
            raise ProviderError(ErrorCode.OVERLOAD)
        self.waiters += 1
        queue = asyncio.timeout(self.settings.queue_timeout)
        try:
            async with queue:
                await self.slots.acquire()
        except TimeoutError as exc:
            if not queue.expired():
                raise
            raise ProviderError(ErrorCode.OVERLOAD) from exc
        finally:
            self.waiters -= 1

    async def _attempt(
        self, vin: str, ticket: Ticket, deadline: float
    ) -> list[Document]:
        self.breaker.check(ticket)
        await self._acquire()
        try:
            self.breaker.check(ticket)
            loop = asyncio.get_running_loop()
            now = loop.time()
            if now >= deadline:
                raise ProviderError(ErrorCode.TIMEOUT)
            attempt = asyncio.timeout_at(
                min(deadline, now + self.settings.attempt_timeout)
            )
            try:
                async with attempt:
                    return await self._upstream(vin)
            except TimeoutError as exc:
                if not attempt.expired():
                    raise
                raise ProviderError(ErrorCode.TIMEOUT, transient=True) from exc
        finally:
            self.slots.release()

    async def _upstream(self, vin: str) -> list[Document]:
        if self.tracer is None:
            return await self.provider.fetch_documents(vin)
        with self.tracer.start_as_current_span(
            "provider.attempt",
            kind=SpanKind.CLIENT,
            attributes={"provider": self.source.value},
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            outcome = "ERROR"
            if self.metrics:
                self.metrics.inflight.labels(self.source.value).inc()
            try:
                documents = await self.provider.fetch_documents(vin)
                outcome = "SUCCESS"
                return documents
            except ProviderError as exc:
                outcome = exc.code.value
                raise
            except asyncio.CancelledError:
                outcome = "CANCELLED"
                raise
            finally:
                span.set_attribute("provider.outcome", outcome)
                if self.metrics:
                    self.metrics.inflight.labels(self.source.value).dec()
                    self.metrics.attempts.labels(self.source.value, outcome).inc()

    async def fetch_documents(self, vin: str) -> list[Document]:
        if self.tracer is None:
            return await self._fetch(vin)
        source = self.source.value
        start = monotonic()
        with self.tracer.start_as_current_span(
            "provider.call",
            attributes={"provider": source},
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            outcome = "ERROR"
            try:
                documents = await self._fetch(vin)
                outcome = "SUCCESS" if documents else "EMPTY"
                return documents
            except ProviderError as exc:
                outcome = exc.code.value
                raise
            except asyncio.CancelledError:
                outcome = "CANCELLED"
                raise
            finally:
                elapsed = monotonic() - start
                span.set_attribute("provider.outcome", outcome)
                if self.metrics:
                    self.metrics.calls.labels(source, outcome).inc()
                    self.metrics.provider_latency.labels(source).observe(elapsed)
                event(
                    "provider_call",
                    "unified-documents-backend",
                    provider=source,
                    outcome=outcome,
                    duration_ms=int(elapsed * 1000),
                )

    async def _fetch(self, vin: str) -> list[Document]:
        ticket = self.breaker.admit()
        self._record_breaker()
        result: Literal["success", "failure", "excluded"] = "excluded"
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.settings.provider_timeout
        maximum = 1 if ticket.probe else self.settings.attempts

        def stop(state: RetryCallState) -> bool:
            return (
                state.attempt_number >= maximum
                or loop.time() + state.upcoming_sleep >= deadline
            )

        def before_sleep(_state: RetryCallState) -> None:
            if self.metrics:
                self.metrics.retries.labels(self.source.value).inc()

        retry = AsyncRetrying(
            before_sleep=before_sleep,
            retry=retry_if_exception(is_transient),
            wait=wait_random_exponential(
                multiplier=self.settings.backoff_multiplier,
                max=self.settings.backoff_cap,
            ),
            stop=stop,
            reraise=True,
        )
        budget = asyncio.timeout_at(deadline)
        try:
            try:
                async with budget:
                    documents: list[Document] = await retry(
                        self._attempt, vin, ticket, deadline
                    )
            except TimeoutError as exc:
                if not budget.expired():
                    raise
                raise ProviderError(ErrorCode.TIMEOUT) from exc
            result = "success"
            return documents
        except ProviderError as exc:
            if exc.code in {
                ErrorCode.TIMEOUT,
                ErrorCode.TRANSPORT,
                ErrorCode.CONTRACT,
            } or (exc.http_status is not None and 500 <= exc.http_status < 600):
                result = "failure"
            raise
        finally:
            self.breaker.finish(ticket, result)
            self._record_breaker()


def is_transient(error: BaseException) -> bool:
    return isinstance(error, ProviderError) and error.transient
