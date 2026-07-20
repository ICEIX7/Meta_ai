import asyncio

from app.events.bus import event_bus
from app.events.event import create_event


async def listener(event):

    print(event.name)

    print(event.payload)


async def main():

    event_bus.subscribe(
        "desktop.changed",
        listener,
    )

    await event_bus.publish(
        create_event(
            "desktop.changed",
            {"focused_app": "VSCode"},
        )
    )


asyncio.run(main())
