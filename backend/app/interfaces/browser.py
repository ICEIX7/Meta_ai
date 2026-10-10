from abc import ABC, abstractmethod


class BrowserProvider(ABC):

    @abstractmethod
    async def tabs(self): ...

    @abstractmethod
    async def active_tab(self): ...

    async def inspect(self):
        raise NotImplementedError

    async def click(self, selector: str):
        raise NotImplementedError

    async def type_text(self, selector: str, text: str, submit: bool = False):
        raise NotImplementedError

    async def verify(self, selector: str | None = None, text: str | None = None):
        raise NotImplementedError
