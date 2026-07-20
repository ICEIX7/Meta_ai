from abc import ABC, abstractmethod


class BrowserProvider(ABC):

    @abstractmethod
    async def tabs(self): ...

    @abstractmethod
    async def active_tab(self): ...
