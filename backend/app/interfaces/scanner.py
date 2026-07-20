from abc import ABC
from abc import abstractmethod

from app.contracts.context import Context


class Scanner(ABC):

    @abstractmethod
    async def scan(
        self,
    ) -> Context:
        ...
