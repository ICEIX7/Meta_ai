from collections import defaultdict
from collections.abc import Awaitable
from collections.abc import Callable

from app.events.event import Event


class EventBus:

    def __init__(self):

        self._listeners = defaultdict(list)

    def subscribe(

        self,

        event_name: str,

        callback: Callable[[Event], Awaitable[None]],

    ):

        self._listeners[event_name].append(callback)

    async def publish(

        self,

        event: Event,

    ):

        listeners = self._listeners.get(

            event.name,

            [],

        )

        for listener in listeners:

            await listener(event)


event_bus = EventBus()