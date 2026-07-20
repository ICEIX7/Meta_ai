from app.context.models import DesktopState
from app.providers.desktop import desktop_provider
from app.events.bus import event_bus
from app.events.event import create_event
from app.events.types import EventType


class DesktopScanner:

    async def scan(
        self,
    ) -> DesktopState:

        return DesktopState(
            focused_app=await desktop_provider.focused_app(),
            running_apps=await desktop_provider.running_apps(),
        )

    async def publish(
        self,
    ):

        desktop = await self.scan()

        await event_bus.publish(
            create_event(
                EventType.DESKTOP_CHANGED,
                {
                    "desktop": desktop,
                },
            )
        )
