from datetime import UTC, datetime

from app.executor.events import Event
from app.monitoring.models import HealthSnapshot, MetricSnapshot


class MonitoringService:

    def __init__(
        self,
    ):
        self._counters: dict[str, int] = {}
        self._last_event_at: datetime | None = None

    def increment(
        self,
        name: str,
        amount: int = 1,
    ):

        self._counters[name] = self._counters.get(name, 0) + amount
        self._last_event_at = datetime.now(UTC)

    def handle_executor_event(
        self,
        event: Event,
    ):

        self.increment(f"executor.{event.type}")

    def snapshot(
        self,
    ) -> MetricSnapshot:

        return MetricSnapshot(
            counters=dict(self._counters),
            last_event_at=self._last_event_at,
        )

    def health(
        self,
    ) -> HealthSnapshot:

        return HealthSnapshot(
            status="ok",
            metrics=self.snapshot(),
        )

    def clear(
        self,
    ):

        self._counters.clear()
        self._last_event_at = None


monitoring_service = MonitoringService()
