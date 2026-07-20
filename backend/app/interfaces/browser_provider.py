from abc import ABC
from abc import abstractmethod
from app.models.browser import BrowserPage

class BrowserProvider(ABC):

    @abstractmethod
    async def current_page(
        self,
    ) -> BrowserPage | None: ...

    @abstractmethod
    async def pages(
        self,
    ) -> list[BrowserPage]: ...
