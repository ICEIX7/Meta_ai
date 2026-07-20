from dataclasses import dataclass
from typing import Any, Callable


@dataclass(slots=True)
class Event:
    type: str
    data: dict[str, Any]


class EventBus:

    def __init__(self):
        self._subscribers: list[Callable[[Event], None]] = []

    def subscribe(
        self,
        callback: Callable[[Event], None],
    ) -> None:
        self._subscribers.append(callback)

    def publish(
        self,
        event_type: str,
        data: dict[str, Any],
    ) -> None:

        event = Event(
            type=event_type,
            data=data,
        )

        for subscriber in self._subscribers:
            subscriber(event)