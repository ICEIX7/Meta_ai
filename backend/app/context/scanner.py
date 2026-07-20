from abc import ABC
from abc import abstractmethod

from app.context.models import ContextState


class ContextScanner(ABC):

    @abstractmethod
    async def scan(self) -> ContextState:
        ...