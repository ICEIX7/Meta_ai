from app.executor.events import EventBus


def test_event_bus():

    bus = EventBus()

    events = []

    bus.subscribe(lambda event: events.append(event))

    bus.publish(
        "task.started",
        {
            "id": 1,
        },
    )

    assert len(events) == 1

    assert events[0].type == "task.started"

    assert events[0].data["id"] == 1
