from app.executor.events import Event
from app.monitoring.service import MonitoringService


def test_monitoring_service_records_executor_events():
    service = MonitoringService()

    service.handle_executor_event(
        Event(
            type="task.started",
            data={
                "task_id": 1,
            },
        )
    )

    snapshot = service.snapshot()

    assert snapshot.counters == {
        "executor.task.started": 1,
    }
    assert snapshot.last_event_at is not None


def test_monitoring_health_snapshot():
    service = MonitoringService()

    health = service.health()

    assert health.status == "ok"
    assert health.metrics.counters == {}
