from abc import ABC, abstractmethod


class DesktopProvider(ABC):

    @abstractmethod
    async def focused_app(self) -> str: ...

    @abstractmethod
    async def running_apps(self) -> list[str]: ...
